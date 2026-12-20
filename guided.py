"""Generate guided forms, request contracts and the operation index offline."""

import argparse
import json

import controls
import policy
from catalog import GUIDED, ROOT, inventory, load

RESOURCES = {
    "issues": "Issues",
    "pulls": "Pull requests",
    "repositories": "Repositories",
    "code": "Code",
    "actions": "Actions",
    "releases": "Releases",
    "account": "Account",
}


def select(name, label, options, **kwargs):
    return dict(
        name=name,
        label=label,
        type="select",
        runtimeExpression=False,
        options=[{"value": k, "label": v} for k, v in options.items()],
        **kwargs,
    )


def text(name, label, kind="string", **kwargs):
    return dict(name=name, label=label, type=kind, expression=True, **kwargs)


def form(actions, comments):
    operations = [
        dict(
            value=r["choice"],
            label=r["label"],
            **({} if comments else {"parents": [r["resource"]]}),
        )
        for r in actions
    ]
    for choice in operations:
        if choice["value"] in ("pullRequests", "pullRequest"):
            choice["aliases"] = ["PR"]
    fields = []
    if not comments:
        fields.append(
            select("resource", "Resource", RESOURCES, default="issues", searchable=True)
        )
    operation = {
        "name": "operation",
        "type": "select",
        "label": "Operation",
        "options": operations,
        "runtimeExpression": False,
        "searchable": True,
        "required": True,
    }
    if not comments:
        operation.update(default="issues", dependsOn="resource")
    fields.extend(
        [
            operation,
            {
                "name": "baseUrl",
                "type": "string",
                "label": "Forgejo instance URL",
                "runtimeExpression": False,
                "required": True,
                "placeholder": "https://git.example.org/forge",
                "description": "Use the connection root, without /api/v1.",
            },
        ]
    )
    repos = [r["choice"] for r in actions if "{owner}" in r["path"]]
    fields.extend(
        [
            select(
                "address",
                "Repository input",
                {"separate": "Owner and repository", "combined": "Owner/Repository"},
                default="separate",
                showIf={"operation": repos},
            ),
            text(
                "repo",
                "Owner/Repository",
                required=True,
                placeholder="team/tools",
                lookup="repositories",
                showIf={"operation": repos, "address": ["combined"]},
            ),
            text(
                "owner",
                "Owner",
                required=True,
                description="User or organization, for example team.",
                showIf={"operation": repos, "address": ["separate"]},
            ),
            text(
                "repository",
                "Repository",
                required=True,
                description="Project name only, for example tools.",
                showIf={"operation": repos, "address": ["separate"]},
            ),
            text(
                "number",
                "Issue or pull request number",
                required=True,
                description="Use 42 for #42, or map {{ $json.number }}. The internal ID is different.",
                showIf={
                    "operation": ["issueCreateComment" if comments else "pullRequest"]
                },
            ),
        ]
    )
    if comments:
        fields.append(
            text(
                "message",
                "Comment",
                "text",
                required=True,
                placeholder="Review {{ $json.title }}",
            )
        )
    else:
        paging = [r["choice"] for r in actions if r["paging"]]
        fields.extend(
            [
                text(
                    "releaseId",
                    "Release ID",
                    required=True,
                    description="Map the numeric {{ $json.id }} from Get latest release. Tags such as v1.2 are separate.",
                    showIf={"operation": ["repoListReleaseAttachments"]},
                ),
                text(
                    "filePath",
                    "File path",
                    required=True,
                    placeholder="src/logo.png",
                    description="A relative path. The file is returned as binary.id.",
                    showIf={"operation": ["file"]},
                ),
                text(
                    "ref",
                    "Branch, tag or commit",
                    lookup="branches",
                    lookupParent="repo",
                    description="Lookup uses Owner/Repository. Leave blank for the default file branch or all workflow refs.",
                    showIf={"operation": ["file", "ListActionRuns"]},
                ),
                select(
                    "payloadMode",
                    "Issue input",
                    {"fields": "Fields", "json": "JSON"},
                    default="fields",
                    showIf={"operation": ["createIssue"]},
                ),
                text(
                    "title",
                    "Title",
                    required=True,
                    description="For a failed run, try Failed build: {{ $json.title }}. Each input creates an issue.",
                    showIf={"operation": ["createIssue"], "payloadMode": ["fields"]},
                ),
                text(
                    "description",
                    "Description",
                    "text",
                    description="Link to the run with {{ $json.html_url }}.",
                    showIf={"operation": ["createIssue"], "payloadMode": ["fields"]},
                ),
                text(
                    "body",
                    "Issue JSON",
                    "code",
                    jsonTemplate=True,
                    required=True,
                    placeholder='{"title":"Build failed"}',
                    showIf={"operation": ["createIssue"], "payloadMode": ["json"]},
                ),
                text(
                    "q", "Search terms", showIf={"operation": ["repoSearch", "issues"]}
                ),
                select(
                    "issueType",
                    "Type",
                    {"": "Any", "issues": "Issues", "pulls": "Pull requests"},
                    default="",
                    showIf={"operation": ["issues"]},
                ),
                select(
                    "state",
                    "State",
                    {
                        "": "Service default",
                        "open": "Open",
                        "closed": "Closed",
                        "all": "All",
                    },
                    default="",
                    showIf={"operation": ["issues", "pullRequests"]},
                ),
                text(
                    "labels",
                    "Label names",
                    lookup="labels",
                    lookupParent="repo",
                    placeholder="bug,urgent",
                    showIf={"operation": ["issues"]},
                ),
                text(
                    "labelId",
                    "Label ID",
                    lookup="labelIds",
                    lookupParent="repo",
                    showIf={"operation": ["pullRequests"]},
                ),
                select(
                    "status",
                    "Status",
                    {
                        "": "Any",
                        **{
                            s: s.capitalize()
                            for s in [
                                "unknown",
                                "waiting",
                                "running",
                                "success",
                                "failure",
                                "cancelled",
                                "skipped",
                                "blocked",
                            ]
                        },
                    },
                    default="",
                    showIf={"operation": ["ListActionRuns"]},
                ),
                text(
                    "query",
                    "Additional options",
                    "keyValue",
                    templateKeyValues=True,
                    description="For issues try sort = latest or created_by = login. For pull requests try base = main. For repository search try archived = false. For your repositories try order_by = name. For runs try workflow_id = ci.yml. Use each filter in one place.",
                    showIf={"operation": paging},
                ),
                text("page", "Page", placeholder="1", showIf={"operation": paging}),
                text(
                    "limit",
                    "Page size",
                    description="Leave blank for the server default.",
                    showIf={"operation": paging},
                ),
                {
                    "name": "allPages",
                    "type": "boolean",
                    "widget": "checkbox",
                    "label": "Return all pages",
                    "default": False,
                    "runtimeExpression": False,
                    "description": "Direct results only. Up to 16 requests across inputs. Use a Loop for larger lists.",
                    "showIf": {"operation": paging},
                },
            ]
        )
    fields.append(
        {
            "name": "useRawData",
            "label": "Raw data (full response)",
            "type": "boolean",
            "widget": "checkbox",
            "default": False,
            "runtimeExpression": False,
            "description": "Return one page with status, headers and body. By default each list entry is an item and empty lists stop this branch.",
            "showIf": {
                "operation": [r["choice"] for r in actions if r["choice"] != "file"]
            },
        }
    )
    schema = {
        "fields": fields,
        "requiredHttpCredential": True,
        "forgeCredential": "forgejoApi",
    }
    if not comments:
        schema["downloadEnvelope"] = True
    return schema


def generated():
    spec = load()
    rows = inventory(spec)
    routes = {
        r["choice"]: controls.route(spec, r) for r in rows.values() if "kind" in r
    }
    kinds = [
        "forgejo.repository",
        "forgejo.comments",
        *["forgejo." + name for name in policy.CONSUMERS],
        *sorted({r["kind"] for r in rows.values() if "group" in r}),
    ]
    if len(routes) != sum("kind" in r for r in rows.values()) or len(kinds) > 64:
        raise ValueError("Duplicate operation or too many kinds")
    registry = [
        "// Generated offline by guided.py.",
        "#[rustfmt::skip]",
        "pub const FORMS: &[(&str, &str, &str, &str)] = &[",
    ]
    manifest = [
        'id = "forgejo"',
        'version = "1.0.0"',
        f"kinds = {json.dumps(kinds)}",
        "hosts = []",
        "tenant_hosts = true",
        "http_credential = true",
        'icon = "brand:forgejo"',
        'protocol = "0.3.0"',
    ]
    for kind in kinds:
        group = kind.split(".")[1]
        comments = group == "comments"
        if group in policy.CONSUMERS:
            label, profile = policy.CONSUMERS[group]
            schema = {
                "fields": [],
                "protectedHttp": profile,
                "requiredHttpCredential": True,
            }
            title = "Forgejo · " + label
        elif group in ("repository", "comments"):
            actions = [rows[name] for name in GUIDED if rows[name]["kind"] == kind]
            schema = form(actions, comments)
            title = "Forgejo · Comments" if comments else "Forgejo"
        else:
            actions = [row for row in rows.values() if row.get("kind") == kind]
            schema = controls.form(actions, routes)
            title = "Forgejo · " + actions[0]["group"]
        encoded = json.dumps(schema, separators=(",", ":"), ensure_ascii=False)
        if len(encoded.encode()) > 32768:
            raise ValueError(f"Oversize form: {kind}")
        yield f"src/{group}.json", encoded + "\n"
        requirements = [
            "expressions",
            "http",
            "required-http-credential",
            "forgejo-api",
        ]
        mode = "ordinary"
        if "protectedHttp" in schema:
            profile = schema["protectedHttp"]
            mode = "scoped" if isinstance(profile, list) else profile
            requirements = [
                "http",
                "required-http-credential",
                "protected-consume"
                if group in policy.CONSUMERS
                else policy.PROTECTED[actions[0]["id"]][2],
            ]
            if mode == "scoped":
                requirements.append("protected-forgejo-v2")
            if group == "enroll":
                requirements.append("protected-capture")
            if group == "proof":
                requirements.append("protected-consume")
            if group == "actorreads":
                requirements.append("protected-forgejo-sign")
        elif "downloadEnvelope" in schema:
            mode = "download"
            requirements.extend(["binary-download", "download-envelope"])
        elif "uploadFormats" in schema:
            mode = "upload"
            requirements.extend(
                ["binary-upload", "binary-upload-form-data", "binary-upload-raw"]
            )
        elif not any(r["paging"] for r in actions):
            mode = "batch"
            requirements.append("batch")
        if any("dependsOn" in f for f in schema["fields"]):
            requirements.append("dependent-choices")
        registry.append(
            f'    ("{kind}", "{title}", "{mode}", include_str!("{group}.json")),'
        )
        for field in schema["fields"]:
            if "lookup" in field:
                requirements.append(
                    ":".join(
                        ["lookup", field["lookup"], field["name"]]
                        + ([field["lookupParent"]] if "lookupParent" in field else [])
                    )
                )
        manifest += [
            "",
            f'[execution."{kind}"]',
            "automatic_retry = false",
            f"requires = {json.dumps(requirements)}",
        ]
    yield "manifest.toml", "\n".join(manifest) + "\n"
    # Keep only the selected request contract in guest memory per invocation.
    registry.extend(
        [
            "];",
            "",
            "#[rustfmt::skip]",
            "pub fn route(choice: &str) -> Option<&'static str> {",
            "    let range = match choice {",
        ]
    )
    data = "{\n"
    for choice, r in sorted(routes.items()):
        data += f'  "{choice}": '
        start = len(data)
        data += json.dumps(r, separators=(",", ":"))
        registry.append(f'        "{choice}" => {start}..{len(data)},')
        data += ",\n"
    registry.extend(
        [
            "        _ => return None,",
            "    };",
            '    include_str!("routes.json").get(range)',
            "}",
        ]
    )
    yield "src/registry.rs", "\n".join(registry) + "\n"
    yield "src/routes.json", data[:-2] + "\n}\n"
    docs = [
        "# Forgejo operation index",
        "",
        f"{len(routes)} of {len(rows)} operations have request mappings. See PROVENANCE.md for verification limits.",
        "",
        "Lists emit one item per entry. Check the count before connecting writes. Use `{{ $json.id }}` for an ID, `{{ $json.number }}` for an issue number, and `{{ $json.binary.id }}` for a download. Raw mode returns one page.",
        "",
        "Choose a saved connection with the listed permissions. Instance and repository policies can require additional permissions. Each protected action requires its own approved binding.",
        "",
    ]
    for op, r in sorted(rows.items()):
        docs.extend(
            [f"## {op}", "", f"`{r['method']} {r['path']}` · {r['permission']}", ""]
        )
        if r["deprecated"]:
            replacement = r["replacement"]
            if rows[replacement]["deprecated"]:
                raise ValueError(f"Deprecated replacement for {op}")
            docs.extend(
                [f"Deprecated. See [{replacement}](#{replacement.lower()}).", ""]
            )
        if "methodOverride" in r:
            docs.extend(
                [
                    "Forgejo 17.0.4 returns 405 for the documented POST. This action uses signed GET.",
                    "",
                ]
            )
        if "blocked" in r:
            docs.extend(["Unavailable: " + r["blocked"], ""])
            continue
        args = ", ".join(
            f"`{p['name']}` ({p.get('type', 'JSON')})"
            for p in r["parameters"]
            if p["in"] == "query"
        )
        result = (
            "one item per entry"
            if r["collection"]
            else {
                "download": "one binary reference",
                "protected": "one public receipt",
                "predicate": "one boolean value",
                "logs": "text or one item per NDJSON record",
            }.get(r["codec"], "one result")
        )
        if op == "repoGetContents":
            result = "one file or one item per directory entry"
        selector = (
            r.get("resourceLabel", r["resource"].capitalize()) + " → "
            if r["codec"] != "protected"
            and len(
                {a["resource"] for a in rows.values() if a.get("kind") == r["kind"]}
            )
            > 1
            else ""
        )
        if op in policy.SCOPED and policy.SCOPED[op][2] == "protected-read":
            result = "approved metadata only, one item per record"
        docs.extend([f"`{r['kind']}` → {selector}{r['label']}. Output: {result}.", ""])
        if args:
            docs.extend(["Filters: " + args + ".", ""])
    yield "OPERATIONS.md", "\n".join(docs).rstrip() + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    for file, data in generated():
        if parser.parse_args().check:
            if (ROOT / file).read_text() != data:
                raise SystemExit(f"Run python3 -B guided.py to regenerate {file}")
        else:
            (ROOT / file).write_text(data)
