"""Generate guided forms, request contracts and the operation index offline."""

import argparse
import json

import controls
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
    fields.append(operation)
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
                    description="Leave blank for the default file branch or all workflow refs.",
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
                    placeholder="bug,urgent",
                    showIf={"operation": ["issues"]},
                ),
                text(
                    "labelId",
                    "Label ID",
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
    schema = {"fields": fields}
    if not comments:
        schema["downloadEnvelope"] = True
    return schema


def add_lookups(schema):
    fields = {f["name"]: f for f in schema["fields"]}
    if "repo" not in fields:
        return

    def route(path, label, value=None, items="", **options):
        return {
            "path": "/api/v1" + path,
            "items": items,
            "page": {"param": "page", "size": "limit"},
            "label": [label],
            "value": value or label,
            **options,
        }

    # A path placeholder is one URL segment. Never substitute "owner/repo".
    project = "/repos/{owner}/{repository}/"
    lookups = {
        "repo": route("/repos/search", "/full_name", items="/data", search="q"),
        "owner": route("/users/search", "/login", items="/data", search="q"),
        "repository": route("/users/{owner}/repos", "/name"),
    }
    children = {
        "ref": route(project + "branches", "/name"),
        "pathBranch": route(project + "branches", "/name"),
        "labels": route(project + "labels", "/name"),
        "labelId": route(project + "labels", "/name", "/id"),
        "releaseId": route(project + "releases", "/tag_name", "/id", search="q"),
    }
    for key, declaration in children.items():
        if key in fields:
            lookups[key] = declaration
            field = fields[key]
            field["description"] = (
                "Look up with separate Owner and Repository fields. "
                + field.get("description", "")
            ).strip()
    schema["lookups"] = lookups


def generated():
    spec = load()
    rows = inventory(spec)
    routes = {
        r["choice"]: controls.route(spec, r) for r in rows.values() if "kind" in r
    }
    kinds = [
        "forgejo.repository",
        "forgejo.comments",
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
        'version = "2.0.0"',
        f"kinds = {json.dumps(kinds)}",
        "hosts = []",
        "hosts_from_credentials = true",
        'icon = "brand:forgejo"',
        'protocol = "0.3.0"',
    ]
    for kind in kinds:
        group = kind.split(".")[1]
        comments = group == "comments"
        if group in ("repository", "comments"):
            actions = [rows[name] for name in GUIDED if rows[name]["kind"] == kind]
            schema = form(actions, comments)
            title = "Forgejo · Comments" if comments else "Forgejo"
        else:
            actions = [row for row in rows.values() if row.get("kind") == kind]
            schema = controls.form(actions, routes)
            title = "Forgejo · " + actions[0]["group"]
        add_lookups(schema)
        encoded = json.dumps(schema, separators=(",", ":"), ensure_ascii=False)
        if len(encoded.encode()) > 32768:
            raise ValueError(f"Oversize form: {kind}")
        yield f"src/{group}.json", encoded + "\n"
        requirements = ["expressions", "http"]
        mode = "ordinary"
        if "downloadEnvelope" in schema:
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
        requirements.extend("choices:" + key for key in schema.get("lookups", {}))
        registry.append(
            f'    ("{kind}", "{title}", "{mode}", include_str!("{group}.json")),'
        )
        manifest += [
            "",
            f'[execution."{kind}"]',
            "automatic_retry = false",
            f"requires = {json.dumps(requirements)}",
        ]
    manifest += [
        "",
        "[[credential_types]]",
        'id = "connection"',
        'label = "Forgejo connection"',
        "expose = true",
        'service_url = { label = "Forgejo base URL", path = true, placeholder = "https://git.example.org/forge", description = "Include any installation subpath. Omit /api/v1." }',
        'fields = [{ name = "token", label = "Access token", secret = true }]',
        'auth = { kind = "header", name = "Authorization", value = "token", prefix = "token " }',
        'test_path = "/api/v1/user"',
        "",
        "[[credential_bindings]]",
        'type = "connection"',
        f"kinds = {json.dumps(kinds)}",
        "required = true",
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
        "Choose a saved Forgejo connection with the listed token permissions. Instance and repository policies can require additional permissions. Unavailable operations have no node or request mapping.",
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
                "predicate": "one boolean value",
                "logs": "text or one item per NDJSON record",
            }.get(r["codec"], "one result")
        )
        if op == "repoGetContents":
            result = "one file or one item per directory entry"
        selector = (
            r.get("resourceLabel", r["resource"].capitalize()) + " → "
            if len({a["resource"] for a in rows.values() if a.get("kind") == r["kind"]})
            > 1
            else ""
        )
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
