"""Compile task-specific controls and closed request shapes from local definitions."""

import json
import re
from collections import defaultdict

from catalog import resolve
from policy import DOWNLOADS, PROTECTED, SCOPED, UPLOADS


def words(name):
    return (
        re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name.replace("_", " ").replace("-", " "))
        .capitalize()
        .replace(" id", " ID")
    )


def field(prefix, key):
    return prefix + "".join(
        part[:1].upper() + part[1:] for part in re.split("[-_]", key)
    )


def contract(spec, schema):
    source = resolve(spec, schema)
    result = {
        k: source[k]
        for k in ("type", "enum", "format", "minimum", "maximum", "required")
        if k in source
    }
    for k in ("items", "additionalProperties"):
        if isinstance(source.get(k), dict):
            result[k] = contract(spec, source[k])
    if "properties" in source:
        result["properties"] = {
            name: contract(spec, item) for name, item in source["properties"].items()
        }
    return result


def example(shape):
    if shape.get("enum"):
        return shape["enum"][0]
    return {
        "object": {},
        "boolean": False,
        "integer": 1,
        "array": [],
        "string": "example",
    }.get(shape.get("type"), {})


def control(name, label, shape, *, required=False, description=""):
    kind = shape.get("type")
    f = {"name": name, "label": label, "required": required}
    choices = shape.get("enum")
    if choices or kind == "boolean":
        f.update(
            type="select",
            runtimeExpression=False,
            options=([{"value": "", "label": "Omit"}] if not required else [])
            + [
                {"value": str(k), "label": str(k)} for k in choices or ["true", "false"]
            ],
        )
    elif kind in ("object", "array"):
        f.update(
            type="code",
            expression=True,
            jsonTemplate=True,
            placeholder=json.dumps(example(shape)),
        )
    else:
        f.update(
            type="text"
            if label in ("Body", "Description", "Message", "Text", "Content")
            else "string",
            expression=True,
        )
    if description:
        f["description"] = description
    elif kind == "integer":
        f["description"] = "Use decimal digits. Map large IDs as strings."
    elif shape.get("format") in ("date", "date-time"):
        f["placeholder"] = (
            "2026-01-15" if shape["format"] == "date" else "2026-01-15T12:00:00Z"
        )
    return f


def route(spec, row):
    r = {
        key: row[key]
        for key in ["id", "kind", "resource", "method", "path", "collection", "codec"]
    }
    r["method"] = row.get("methodOverride", row["method"])
    r["status"] = [int(s) for s in row["success"]]
    r["responses"] = {s: reply["type"] for s, reply in row["success"].items()}
    r["query"] = {}
    r["pathArgs"] = {}
    r["pathFields"] = {}
    r["media"] = row["produces"]
    for p in row["parameters"]:
        if p["in"] == "query":
            r["query"][p["name"]] = {
                k: v for k, v in p.items() if k not in ("in", "description", "name")
            }
        elif p["in"] == "path":
            r["pathArgs"][p["name"]] = contract(spec, p)
        elif p["in"] == "body":
            r["body"] = contract(spec, p["schema"])
            r["bodyRequired"] = p.get("required", False)
    if "group" in row:
        r["confirm"] = row["confirm"]
        r["group"] = True
    return r


def form(actions, routes):
    first = actions[0]
    if first["id"] in PROTECTED:
        return {
            "fields": [],
            "protectedHttp": [a["id"] for a in actions]
            if first["id"] in SCOPED
            else first["id"],
            "requiredHttpCredential": True,
        }
    ids = [a["choice"] for a in actions]
    resources = {a["resource"]: a["resourceLabel"] for a in actions}
    fields = []
    if len(resources) > 1:
        fields.append(
            {
                "name": "resource",
                "label": "Resource",
                "type": "select",
                "searchable": True,
                "runtimeExpression": False,
                "required": True,
                "options": [{"value": v, "label": l} for v, l in resources.items()],
            }
        )
    selector = {
        "name": "operation",
        "label": "Operation",
        "required": True,
        "type": "select",
        "runtimeExpression": False,
        "searchable": True,
        "options": [],
    }
    if fields:
        selector["dependsOn"] = "resource"
    for a in actions:
        option = {"value": a["choice"], "label": a["label"]}
        if "dependsOn" in selector:
            option["parents"] = [a["resource"]]
        if "/pulls" in a["path"]:
            option["aliases"] = ["PR"]
        selector["options"].append(option)
    fields.extend(
        [
            selector,
            {
                "name": "baseUrl",
                "type": "string",
                "label": "Forgejo instance URL",
                "required": True,
                "runtimeExpression": False,
                "placeholder": "https://git.example.org/forge",
                "description": "Match the saved connection, including its subpath. Omit /api/v1.",
            },
        ]
    )
    repos = [a["choice"] for a in actions if "{repo}" in a["path"]]
    if repos:
        fields.append(
            {
                "name": "address",
                "type": "select",
                "label": "Repository input",
                "runtimeExpression": False,
                "default": "separate",
                "options": [
                    {"value": "separate", "label": "Owner and repository"},
                    {"value": "combined", "label": "Owner/Repository"},
                ],
                "showIf": {"operation": repos},
            }
        )
        for key, label, mode, hint in [
            ("repo", "Owner/Repository", "combined", "Example: team/tools."),
            ("owner", "Owner", "separate", "User or organization, for example team."),
            (
                "repository",
                "Repository",
                "separate",
                "Project name only, for example tools.",
            ),
        ]:
            entry = control(
                key, label, {"type": "string"}, required=True, description=hint
            )
            entry["showIf"] = {"operation": repos, "address": [mode]}
            if key == "repo":
                entry["lookup"] = "repositories"
            fields.append(entry)

    pending = defaultdict(list)

    def add(entry, op, mode=None):
        condition = entry.setdefault("showIf", {"operation": []})
        if mode:
            condition["payloadMode"] = [mode]
        pending[json.dumps(entry)].append(op)

    def flush():
        names = set()
        for data, ops in pending.items():
            item = json.loads(data)
            if item["name"] in names:
                raise ValueError(
                    f"Conflicting controls: {first['kind']} {item['name']} {ops}"
                )
            names.add(item["name"])
            item["showIf"]["operation"] = ops
            fields.append(item)
        pending.clear()

    for op in ids:
        r = routes[op]
        for key, shape in r["pathArgs"].items():
            if op in repos and key in ("owner", "repo", "org"):
                continue
            name = field("path", key)
            r["pathFields"][key] = name
            hint = {
                "index": "Use the issue or pull request number, e.g. 42 from #42.",
                "id": "Use the numeric record ID from the previous result.",
                "archive": "Include the archive suffix, for example main.zip.",
                "basehead": "Use a comparison such as main...feature/a.",
                "filepath": "Relative path such as src/guide.md.",
                "ref": "Branch, tag or commit, for example feature/a.",
                "token": "Numeric access token ID only. Never enter a credential.",
                "branch": "Branch name such as feature/a.",
            }.get(key, "")
            label = {
                "index": "Issue or pull request number",
                "filepath": "File path",
                "basehead": "Base and head",
                "id": "Record ID",
                "token": "Access token ID",
                "secretname": "Secret name",
                "variablename": "Variable name",
                "workflowfilename": "Workflow file name",
            }.get(key, words(key))
            entry = control(name, label, shape, required=True, description=hint)
            if key == "branch" and op in repos:
                entry.update(lookup="branches", lookupParent="repo")
            add(entry, op)
    flush()
    if first["id"] in UPLOADS:
        fields.extend(
            [
                {
                    "name": "uploadMode",
                    "label": "Attachment source",
                    "type": "select",
                    "runtimeExpression": False,
                    "default": "form",
                    "showIf": {"operation": ["repoCreateReleaseAttachment"]},
                    "options": [
                        {"value": "form", "label": "File from input"},
                        {"value": "raw", "label": "Raw file bytes"},
                        {"value": "url", "label": "External link"},
                    ],
                },
                {
                    "name": "externalUrl",
                    "label": "Public HTTPS download link",
                    "type": "string",
                    "required": True,
                    "expression": True,
                    "showIf": {
                        "operation": ["repoCreateReleaseAttachment"],
                        "uploadMode": ["url"],
                    },
                },
                {
                    "name": "mediaType",
                    "label": "File media type",
                    "type": "string",
                    "expression": True,
                    "placeholder": "text/plain",
                    "description": "For form uploads. Defaults to application/octet-stream.",
                },
                {
                    "name": "filename",
                    "label": "Attachment name",
                    "type": "string",
                    "expression": True,
                    "required": True,
                    "description": "File modes read binary.id from this input. File limit: 5,000,000 bytes. Reply limit: 64 KiB.",
                },
            ]
        )
    bodies = [op for op in ids if routes[op].get("body", {}).get("type") == "object"]
    if bodies:
        fields.append(
            {
                "name": "payloadMode",
                "label": "Request input",
                "type": "select",
                "runtimeExpression": False,
                "options": [
                    {"value": "fields", "label": "Fields"},
                    {"value": "json", "label": "JSON"},
                ],
                "default": "fields",
                "showIf": {"operation": bodies},
            }
        )
    for op in ids:
        r = routes[op]
        if "body" not in r:
            continue
        if op == "renderMarkdownRaw":
            add(control("markdown", "Text", {"type": "string"}, required=True), op)
            continue
        shape = r["body"]
        required = shape.get("required", [])
        props = shape["properties"]
        r["bodyFields"] = {}
        for key, part in sorted(props.items(), key=lambda x: x[0] not in required):
            name = field("body", key) + ("Required" if key in required else "")
            entry = control(name, words(key), part, required=key in required)
            if any(
                json.loads(data)["name"] == name
                and json.loads(data).get("options") != entry.get("options")
                for data in pending
            ):
                name += op
                entry["name"] = name
            r["bodyFields"][key] = name
            add(entry, op, "fields")
        sample = {k: example(props[k]) for k in required or list(props)[:1]}
        r["jsonField"] = "payload_" + op
        add(
            {
                "name": r["jsonField"],
                "label": "JSON for "
                + next(a["label"] for a in actions if a["choice"] == op),
                "type": "code",
                "jsonTemplate": True,
                "expression": True,
                "required": True,
                "description": "Allowed keys: " + ", ".join(props) + ".",
                "placeholder": json.dumps(sample),
            },
            op,
            "json",
        )
    flush()
    for op in ids:
        r = routes[op]
        r["queryFields"] = {}
        for key, shape in r["query"].items():
            if key in ("page", "limit", "per_page") or (
                key == "name" and op in UPLOADS
            ):
                continue
            name = field("filter", key)
            hint = ""
            if shape["type"] == "array":
                hint = "Separate values with commas. Use Additional options for repeated keys."
                shape = {"type": "string"}
            entry = control(
                name,
                words(key),
                shape,
                required=shape.get("required", False),
                description=hint,
            )
            if any(
                json.loads(data)["name"] == name
                and json.loads(data) != {**entry, "showIf": {"operation": []}}
                for data in pending
            ):
                name += op
                entry["name"] = name
            r["queryFields"][key] = name
            add(entry, op)
    flush()
    queries = [op for op in ids if routes[op]["query"] and op not in UPLOADS]
    if queries:
        fields.append(
            {
                "name": "query",
                "label": "Additional options",
                "type": "keyValue",
                "templateKeyValues": True,
                "expression": True,
                "description": "Use a filter name from the operation index. Keep repeated values in order.",
                "showIf": {"operation": queries},
            }
        )
    for key, label in (
        ("page", "Page"),
        ("limit", "Page size"),
        ("per_page", "Entries per page"),
    ):
        ops = [op for op in ids if key in routes[op]["query"]]
        if ops:
            fields.append(
                {
                    "name": key,
                    "type": "string",
                    "label": label,
                    "expression": True,
                    "showIf": {"operation": ops},
                }
            )
    paged = [
        op
        for op in ids
        if "page" in routes[op]["query"]
        and routes[op]["collection"]
        and routes[op]["method"] == "GET"
    ]
    if paged:
        fields.append(
            {
                "name": "allPages",
                "type": "boolean",
                "widget": "checkbox",
                "label": "Return all pages",
                "runtimeExpression": False,
                "default": False,
                "showIf": {"operation": paged},
                "description": "Direct results only. Up to 16 calls across all inputs. Use a Loop for larger lists.",
            }
        )
    for a in actions:
        if a["confirm"]:
            op = a["choice"]
            fields.append(
                {
                    "name": "confirm_" + op,
                    "type": "select",
                    "label": "Confirm action",
                    "confirmationFor": "operation",
                    "runtimeExpression": False,
                    "required": True,
                    "options": [{"value": op, "label": a["label"]}],
                    "showIf": {"operation": [op]},
                    "description": a["permission"].rstrip(".")
                    + ". Verify the account and target before running."
                    + (" Prefer " + a["replacement"] + "." if a["deprecated"] else ""),
                }
            )
    schema = {
        "fields": fields,
        "requiredHttpCredential": True,
        "forgeCredential": "forgejoApi",
    }
    if first["id"] in DOWNLOADS:
        schema["downloadEnvelope"] = True
    else:
        fields.append(
            {
                "name": "useRawData",
                "label": "Raw data (full response)",
                "type": "boolean",
                "widget": "checkbox",
                "default": False,
                "runtimeExpression": False,
                "description": "One page with status, headers and body. Lists otherwise return one item per entry and no items when empty.",
            }
        )
    if first["id"] in UPLOADS:
        schema["uploadFormats"] = ["form-data", "raw"]
    return schema
