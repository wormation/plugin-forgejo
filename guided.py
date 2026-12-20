"""Generate the first guided forms and their matching request contracts."""

import argparse
import json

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
    rows = inventory(load())
    routes = {}
    manifest = [
        'id = "forgejo"',
        'version = "1.0.0"',
        'kinds = ["forgejo.repository", "forgejo.comments"]',
        "hosts = []",
        "tenant_hosts = true",
        "http_credential = true",
        'icon = "brand:forgejo"',
        'protocol = "0.3.0"',
    ]
    for group in ("repository", "comments"):
        kind = f"forgejo.{group}"
        comments = group == "comments"
        actions = [rows[name] for name in GUIDED if rows[name]["kind"] == kind]
        schema = form(actions, comments)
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
        requirements.extend(
            ["batch"]
            if comments
            else ["dependent-choices", "binary-download", "download-envelope"]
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
        for r in actions:
            route = {
                key: r[key]
                for key in ["id", "kind", "resource", "method", "path", "collection"]
            }
            route["status"] = [int(s) for s in r["success"]]
            route["query"] = {
                p["name"]: p for p in r["parameters"] if p["in"] == "query"
            }
            for param in route["query"].values():
                for key in ("in", "description", "name"):
                    param.pop(key, None)
            routes[r["choice"]] = route
    yield "manifest.toml", "\n".join(manifest) + "\n"
    yield "src/routes.json", json.dumps(routes, indent=2) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    for file, data in generated():
        if parser.parse_args().check:
            if (ROOT / file).read_text() != data:
                raise SystemExit(f"Run python3 -B guided.py to regenerate {file}")
        else:
            (ROOT / file).write_text(data)
