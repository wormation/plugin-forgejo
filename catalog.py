"""Compile the vendored Forgejo contract offline. No schema is read by the guest."""

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

import policy

ROOT = Path(__file__).resolve().parent
SHA256 = "d8223d2e7ab7d69c7963139309e262d5d1ffbf00eeba45b426b410c14ab19c98"
VERSION = "17.0.4+gitea-1.22.0"
WRAPPERS = {
    "repoSearch": "data",
    "userSearch": "data",
    "teamSearch": "data",
    "ListActionRuns": "workflow_runs",
    "ListActionTasks": "workflow_runs",
    "repoListTopics": "topics",
    "topicSearch": "topics",
    "GetTree": "tree",
    "repoGetWikiPageRevisions": "commits",
}

# Stable keys for pre-1.0 flows. These choices must stay on forgejo.repository.
LEGACY = {
    "issueListIssues": "issues",
    "issueCreateIssue": "createIssue",
    "repoListPullRequests": "pullRequests",
    "repoGetPullRequest": "pullRequest",
    "repoGet": "repository",
    "repoGetRawFile": "file",
}

# The rows here are deliberately limited to the four guided tasks and the
# connection test. Review these in the editor before adding more forms.
GUIDED = {
    "issueListIssues": ("issues", "List issues"),
    "issueCreateIssue": ("issues", "Create issue"),
    "repoListPullRequests": ("pulls", "List pull requests"),
    "repoGetPullRequest": ("pulls", "Get pull request"),
    "repoGet": ("repositories", "Get repository"),
    "userCurrentListRepos": ("repositories", "List my repositories"),
    "repoSearch": ("repositories", "Search repositories"),
    "repoGetRawFile": ("code", "Download repository file"),
    "ListActionRuns": ("actions", "List workflow runs"),
    "repoGetLatestRelease": ("releases", "Get latest release"),
    "repoListReleaseAttachments": ("releases", "List release attachments"),
    "userGetCurrent": ("account", "Get current user"),
    "issueCreateComment": ("comments", "Add comment"),
}


def load():
    raw = (ROOT / "swagger.v1.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise ValueError(
            "Unexpected Swagger snapshot. Review the upstream changes first."
        )
    spec = json.loads(raw)
    if (spec["swagger"], spec["info"]["version"], spec["basePath"]) != (
        "2.0",
        VERSION,
        "/api/v1",
    ):
        raise ValueError("Incompatible Forgejo version or base path")
    return spec


def resolve(spec, obj):
    seen = set()
    while "$ref" in obj:
        ref = obj["$ref"]
        if ref in seen or not re.fullmatch(r"#/(responses|definitions)/[^/]+", ref):
            raise ValueError(f"Unsupported reference {ref}")
        seen.add(ref)
        _, group, name = ref.split("/")
        obj = spec[group][name]
    return obj


def response(spec, reply):
    obj = resolve(spec, reply)
    schema = resolve(spec, obj.get("schema", {}))
    result = {"type": schema.get("type", "unspecified")}
    if "schema" in obj:
        result["schema"] = obj["schema"]
    if "headers" in obj:
        result["headers"] = sorted(obj["headers"])
    return result


def inventory(spec):
    operations = {}
    for path, methods in spec["paths"].items():
        for verb, op in methods.items():
            name = op["operationId"]
            if name in operations or verb not in {
                "get",
                "post",
                "put",
                "patch",
                "delete",
            }:
                raise ValueError(f"Unexpected operation {name}")
            params = op.get("parameters", [])
            keys = {(p["in"], p["name"]) for p in params}
            if len(keys) != len(params) or {
                k for loc, k in keys if loc == "path"
            } != set(re.findall(r"{([^}]+)}", path)):
                raise ValueError(f"Invalid parameter set: {name}")
            for param in params:
                resolve(spec, param.get("schema", {}))
            successes = {
                code: response(spec, r)
                for code, r in op["responses"].items()
                if code.startswith("2")
            }
            if not successes:
                raise ValueError(f"Missing success status: {name}")
            arrays = any(r["type"] == "array" for r in successes.values())
            page = [
                p["name"]
                for p in params
                if p["in"] == "query" and p["name"] in ("page", "limit", "per_page")
            ]
            sensitive = bool(
                re.search(
                    r"token|runner|oauth|hook|secret|migrat|mirror|admin(Create|Edit)User",
                    name,
                    re.IGNORECASE,
                )
            )
            row = {
                "id": name,
                "method": verb.upper(),
                "path": path,
                "tag": op["tags"][0],
                "deprecated": op.get("deprecated", False),
                "summary": op.get("summary", ""),
                "parameters": params,
                "consumes": op.get("consumes", spec["consumes"]),
                "produces": op.get("produces", spec["produces"]),
                "success": successes,
                "collection": WRAPPERS.get(name, "[]" if arrays else ""),
                "paging": page if "page" in page else [],
                "review": "sensitive"
                if sensitive
                else "admin"
                if path.startswith("/admin/")
                else "read"
                if verb == "get"
                else "write",
            }
            if name in GUIDED:
                resource, label = GUIDED[name]
                row.update(
                    kind="forgejo.comments"
                    if resource == "comments"
                    else "forgejo.repository",
                    resource=resource,
                    choice=LEGACY.get(name, name),
                    label=label,
                )
            policy.classify(row)
            operations[name] = row
    unknown = (
        GUIDED.keys()
        | WRAPPERS.keys()
        | LEGACY.keys()
        | policy.LABELS.keys()
        | policy.BLOCKED.keys()
        | policy.PROTECTED.keys()
        | policy.DOWNLOADS
        | policy.UPLOADS
        | policy.PREDICATES
    ) - operations.keys()
    if unknown:
        raise ValueError(f"Unknown overrides: {unknown}")
    counts = Counter(p["in"] for row in operations.values() for p in row["parameters"])
    if counts != {"path": 960, "query": 386, "body": 126, "formData": 4}:
        raise ValueError(f"Unexpected parameter counts: {counts}")
    if (
        len(spec["paths"]),
        len(operations),
        sum(row["deprecated"] for row in operations.values()),
    ) != (331, 512, 10):
        raise ValueError("Unexpected inventory size")
    return operations


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--check", action="store_true", help="Reject stale generated files"
    )
    args = parser.parse_args()
    operations = inventory(load())
    content = "".join(
        json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n"
        for row in operations.values()
    )
    target = ROOT / "operations.jsonl"
    if args.check:
        if target.read_text() != content:
            raise SystemExit("Stale operations.jsonl; run python3 -B catalog.py")
    else:
        target.write_text(content)
    print(
        f"{len(operations)} Swagger operations; {len(GUIDED)} selected for the guided prototype"
    )


if __name__ == "__main__":
    main()
