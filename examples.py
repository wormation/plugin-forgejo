"""Build importable drafts for the four guided tasks, pinned to a local bundle."""

import argparse
import base64
import hashlib
import json
import uuid
from pathlib import Path

BASE = "https://git.example.org/forge"
ACCOUNT = "rustmation:credential:0"
REPO = {"address": "combined", "repo": "team/tools"}


def pins(bundle):
    data = json.loads(bundle.read_bytes())
    manifest = data["manifest"]
    assert manifest["id"] == "forgejo" and manifest["version"] == "3.0.0"
    digest = hashlib.sha256(
        base64.b64decode(data["component"], validate=True)
    ).hexdigest()
    return {
        k: f"tenantpkg.forgejo.{k}@{manifest['version']}:{digest}"
        for k in manifest["kinds"]
    }


def connection_type(plugin):
    (request,) = plugin["credentialRequests"]
    assert request["label"] == "Forgejo connection"
    assert request["id"].startswith("plugin:")
    return request["id"]


def examples(bundle, connection):
    kinds = pins(bundle)

    def step(name, resource, operation, *, write=False, **config):
        comment = operation == "issueCreateComment"
        return {
            "type": kinds["forgejo.comments" if comment else "forgejo.repository"],
            "name": name,
            "disabled": write,
            "config": {
                "credential": ACCOUNT,
                **({} if comment else {"resource": resource}),
                "operation": operation,
                **config,
            },
        }

    def flow(name, *steps):
        nodes = [
            {
                "id": "start",
                "type": "trigger.start",
                "config": {},
                "position": {"x": 0, "y": 0},
            }
        ]
        edges = []
        for i, node in enumerate(steps, 1):
            key = f"step{i}"
            edges.append({"from": nodes[-1]["id"], "to": key})
            nodes.append({"id": key, "position": {"x": 270 * i, "y": 0}, **node})
        return {
            "key": str(uuid.uuid5(uuid.NAMESPACE_URL, f"wormation:forgejo:{name}")),
            "name": "Forgejo · " + name,
            "settings": {"tags": ["node-smoke-test"]},
            "credentials": [{"type": connection, "name": "Forgejo smoke account"}],
            "definition": {"nodes": nodes, "edges": edges},
        }

    return {
        "format": 1,
        "variables": {},
        "flows": [
            flow(
                "Triage open issues",
                step(
                    "List open issues",
                    "issues",
                    "issues",
                    **REPO,
                    issueType="issues",
                    state="open",
                ),
                {
                    "name": "Keep open issues",
                    "type": "core.filter",
                    "config": {
                        "conditions": {
                            "conditions": [
                                {
                                    "left": "{{ $json.state }}",
                                    "operator": "stringEquals",
                                    "right": "open",
                                }
                            ]
                        }
                    },
                },
                step(
                    "Add comment",
                    "comments",
                    "issueCreateComment",
                    write=True,
                    **REPO,
                    number="{{ $json.number }}",
                    message="Review: {{ $json.title }}",
                ),
            ),
            flow(
                "Find my work",
                step("List my repositories", "repositories", "userCurrentListRepos"),
                step(
                    "List pull requests",
                    "pulls",
                    "pullRequests",
                    address="separate",
                    owner="{{ $json.owner.login }}",
                    repository="{{ $json.name }}",
                ),
            ),
            flow(
                "Report a failed build",
                step(
                    "List failed runs",
                    "actions",
                    "ListActionRuns",
                    **REPO,
                    status="failure",
                ),
                step(
                    "Create issue",
                    "issues",
                    "createIssue",
                    write=True,
                    **REPO,
                    payloadMode="fields",
                    title="Failed build: {{ $json.title }}",
                    description="Inspect {{ $json.html_url }}",
                ),
            ),
            flow(
                "Use the latest release",
                step("Get latest release", "releases", "repoGetLatestRelease", **REPO),
                step(
                    "List attachments",
                    "releases",
                    "repoListReleaseAttachments",
                    **REPO,
                    releaseId="{{ $json.id }}",
                ),
            ),
            flow(
                "Read a file",
                step(
                    "Download repository file",
                    "code",
                    "file",
                    **REPO,
                    filePath="src/guide.md",
                    ref="feature/a",
                ),
            ),
        ],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle", type=Path)
    parser.add_argument("connection", help="Installed Forgejo connection type ID")
    args = parser.parse_args()
    Path("smoke.json").write_text(
        json.dumps(examples(args.bundle, args.connection), ensure_ascii=False, indent=2)
        + "\n"
    )
