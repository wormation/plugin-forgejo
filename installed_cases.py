"""Verify the expanded catalog through an isolated installed worker and HTTP recorder."""

import base64
import hashlib
import json
from pathlib import Path
from urllib.parse import parse_qsl, quote, urlsplit

import protected_cases
from examples import BASE, pins
from protected_cases import ISSUED, SECRET, TOKEN, UUID

FILE = b"abc\x00\xff"
ROOT = "/forge/api/v1"
REPO = ROOT + "/repos/team/tools"
WRAPPERS = {
    "userSearch": "data",
    "teamSearch": "data",
    "ListActionTasks": "workflow_runs",
    "topicSearch": "topics",
    "repoListTopics": "topics",
    "GetTree": "tree",
    "repoGetWikiPageRevisions": "commits",
}


def sample(shape, spec=None):
    if "$ref" in shape:
        shape = resolve(spec, shape)
    if not shape:
        return 7
    if "enum" in shape:
        return shape["enum"][0]
    if shape["type"] == "array":
        return [sample(shape["items"], spec)]
    if shape["type"] == "object":
        return {
            key: sample(shape["properties"][key], spec)
            for key in shape.get("required", [])
        }
    return {"integer": 7, "string": "review", "boolean": False}[shape["type"]]


def resolve(spec, shape):
    for key in shape.get("$ref", "").split("/")[1:]:
        spec = spec[key]
    return spec if "$ref" in shape else shape


def fixture(spec, op, source, route, auth):
    method, path, operation = source
    fields = {"baseUrl": BASE, "credential": auth, "operation": op}
    schema = json.loads(
        Path("src/" + route["kind"].split(".")[1] + ".json").read_bytes()
    )
    if any(f["name"] == "resource" for f in schema["fields"]):
        fields["resource"] = route["resource"]
    if (
        method != "GET"
        or operation.get("deprecated")
        or operation["tags"][0] == "admin"
    ):
        fields["confirm_" + op] = op
    values = {}
    query = []
    body = None
    media = None
    for p in operation.get("parameters", []):
        name = p["name"]
        if p["in"] == "path":
            if "{repo}" in path and name in ("owner", "org", "repo"):
                fields.update(address="combined", repo="team/tools")
                values[name] = "tools" if name == "repo" else "team"
            else:
                value = {
                    "filepath": "guide/a b.md",
                    "archive": "main.zip",
                    "branch": "feature/a",
                    "ref": "feature/a",
                    "basehead": "main...feature/a",
                    "token": "7",
                }.get(name, str(sample(p)))
                fields[route["pathFields"][name]] = value
                values[name] = quote(value, safe="/" if name == "filepath" else "")
        elif p["in"] == "query":
            if name == "name" and route["codec"] == "upload":
                query.append((name, "guide.txt"))
                fields.update(filename="guide.txt", mediaType="text/plain")
                continue
            value = sample(p)
            if p.get("format") == "date-time":
                value = "2026-01-15T12:00:00Z"
            if isinstance(value, list):
                value = value * 2
            values_for_key = (
                [str(v) for v in value]
                if isinstance(value, list)
                else [str(value).lower() if isinstance(value, bool) else str(value)]
            )
            field = route["queryFields"].get(name, name)
            fields[field] = ",".join(values_for_key)
            if p.get("collectionFormat") == "multi":
                query.extend((name, v) for v in values_for_key)
            else:
                query.append((name, fields[field]))
        elif p["in"] == "body":
            shape = resolve(spec, p["schema"])
            if op == "renderMarkdownRaw":
                media = "text/plain"
                fields["markdown"] = "# Review"
                body = b"# Review"
            else:
                media = "application/json"
                body = sample(shape, spec)
                if not body and shape.get("properties"):
                    key = next(iter(shape["properties"]))
                    body[key] = sample(shape["properties"][key], spec)
                fields.update(payloadMode="json")
                fields[route["jsonField"]] = json.dumps(body)
    return fields, (method, ROOT + path.format(**values), sorted(query), body, media)


def response(spec, op, source):
    _, _, operation = source
    status = next(code for code in operation["responses"] if code.startswith("2"))
    shape = resolve(
        spec, resolve(spec, operation["responses"][status]).get("schema", {})
    )
    row = {"id": 7, "record": op}
    mime = "application/json"
    if op in WRAPPERS:
        reply = {"ok": True, WRAPPERS[op]: [row, row]}
        expected = [row, row]
    elif op in (
        "DownloadActionArtifact",
        "repoGetActionRunLogs",
        "repoGetArchive",
        "repoGetRawFileOrLFS",
    ):
        reply, mime, expected = FILE, "application/octet-stream", None
    elif op == "repoGetActionJobLogs":
        status = "206"
        reply, mime, expected = (
            b'{"n":1}\n{"n":2}\n',
            "application/x-ndjson",
            [{"n": 1}, {"n": 2}],
        )
    elif operation.get("produces") == ["application/ld+json"]:
        reply, mime, expected = row, "application/ld+json", [row]
    elif operation.get("produces") in (["text/html"], ["text/plain"]):
        reply, mime, expected = (
            b"<b>Review</b>",
            operation["produces"][0],
            [{"value": "<b>Review</b>"}],
        )
    elif shape.get("type") == "array":
        reply = expected = [row, row]
    elif shape.get("type") == "boolean":
        reply, expected = False, [{"value": False}]
    elif not shape and op != "userGetOAuth2Application":
        reply = b""
        expected = [{"value": True}] if source[0] == "GET" and status == "204" else [{}]
    else:
        reply, expected = row, [row]
    return (int(status), reply, {"Content-Type": mime}), expected


def check(api, args, run):
    kinds = pins(args.bundle)
    spec = json.loads(Path("swagger.v1.json").read_bytes())
    routes = json.loads(Path("src/routes.json").read_bytes())
    sources = {
        o["operationId"]: (m.upper(), p, o)
        for p, methods in spec["paths"].items()
        for m, o in methods.items()
    }
    completed = []
    sent = []
    extra_headers = {}
    repeated = False
    actor = protected_cases.Actor()

    def respond(method, url, headers, raw):
        if url == "/source" and method == "GET":
            return 200, FILE
        assert headers["x-fixture-origin"] == "https://git.example.org"
        assert headers.get("authorization") == expected_auth
        assert all(headers.get(k) == v for k, v in extra_headers.items())
        parts = urlsplit(url)
        query = sorted(parse_qsl(parts.query, keep_blank_values=True))
        sent.append((method, parts.path, query))
        assert sent == [request[:3]] * len(sent) and len(sent) <= (
            2 if repeated else 1
        ), (op, sent, request[:3])
        body, mime = request[3:]
        if (
            parts.path.startswith("/forge/api/v1/activitypub/")
            and op != "activitypubInstanceActor"
        ):
            actor.verify(method, parts.path, headers, raw, body)
            return reply
        if mime == "multipart":
            boundary = (
                headers["Content-Type"]
                .removeprefix("multipart/form-data; boundary=")
                .encode()
            )
            part = (
                b'Content-Disposition: form-data; name="attachment"; filename="guide.txt"\r\nContent-Type: text/plain\r\n\r\n'
                + FILE
                if variant == "form"
                else b'Content-Disposition: form-data; name="external_url"\r\n\r\nhttps://example.org/guide.txt'
            )
            assert (
                raw
                == b"--" + boundary + b"\r\n" + part + b"\r\n--" + boundary + b"--\r\n"
            ), op
        else:
            assert headers.get("Content-Type") == mime, (
                op,
                headers.get("Content-Type"),
                mime,
            )
            assert (json.loads(raw) if mime == "application/json" else raw) == (
                body if body is not None else b""
            ), op
        return (200, []) if repeated and len(sent) == 1 else reply

    with api.tenant(respond) as call:
        plugin = api.install(
            call, args.bundle, "wormation/plugin-forgejo" if args.marketplace else None
        )
        assert set(kinds.values()) == set(plugin["kinds"])

        def activate():
            return call(
                "PluginService/SetPluginActivation",
                package="forgejo",
                version="1.0.0",
                installation=plugin["installation"],
                enabled=True,
                allowCredential=True,
                hosts=["git.example.org", "sender.example.org"],
                operations=[
                    dict(o, approved=True)
                    for o in plugin["operations"]
                    if not o["operation"].startswith("lookup:")
                ],
            )

        protected_cases.mixed_workers(call, activate)
        protected_cases.mixed_workers(call, activate, "host:forgejo-signing-v1")
        activate()

        def credential(kind, label="Review ", **fields):
            return call(
                "CredentialService/CreateCredential",
                name=label + kind,
                type=kind,
                fields=fields,
            )["credential"]["id"]

        account = credential("forgejoApi", baseUrl=BASE, token=TOKEN)
        revocation = credential(
            "httpBasic",
            "Revoke ",
            origin="https://git.example.org",
            username="fixture",
            password=TOKEN,
        )
        dedicated = credential("forgejoApi", "Protected ", baseUrl=BASE, token=TOKEN)
        basic = credential(
            "httpBasic",
            origin="https://git.example.org",
            username="fixture",
            password=TOKEN,
        )
        secret = credential("protectedValue", value=SECRET)

        def binding(kind, action, key, source="", **target):
            data = call(
                "PluginService/ApproveProtectedBinding",
                installation=plugin["installation"],
                kind=kind,
                action=action,
                credential=key,
                source=source,
                target=dict(baseUrl=BASE, **target),
            )
            return {"credential": key, "binding": data["id"], "confirm": data["id"]}

        def dispatch(
            kind, fields, method, path, body, status, payload, auth, headers, repeat
        ):
            nonlocal request, reply, expected_auth, extra_headers, repeated
            sent.clear()
            parts = urlsplit(path)
            request = (
                method,
                parts.path,
                sorted(parse_qsl(parts.query)),
                body,
                "application/x-www-form-urlencoded"
                if isinstance(body, bytes)
                else "application/json"
                if body is not None
                else None,
            )
            reply = (status, payload)
            if path.endswith("/gpg_key_token"):
                reply = (status, payload, {"Content-Type": "text/plain; charset=utf-8"})
            if "/activitypub/" in path:
                reply = (status, payload, {"Content-Type": "application/ld+json"})
            expected_auth = auth
            extra_headers = headers
            repeated = repeat
            data = api.run(call, kind, fields, [{}, {}] if repeat else [{}])
            assert len(sent) == (2 if repeat else 1), (op, data.get("error"))
            return data

        exercise = protected_cases.check(
            api,
            call,
            plugin,
            kinds,
            binding,
            dedicated,
            basic,
            secret,
            dispatch,
            credential,
            sent,
            actor,
        )
        cases = [(op, r) for op, r in routes.items() if r.get("group")]
        cases.sort(
            key=lambda pair: (
                pair[1]["codec"] != "protected",
                pair[1]["codec"] == "json",
            )
        )
        for op, route in cases:
            repeated = False
            extra_headers = {}
            kind = kinds[route["kind"]]
            expected_auth = "token " + TOKEN
            if op == "updateRepoSecret":
                fields = binding(
                    kind,
                    op,
                    dedicated,
                    secret,
                    owner="team",
                    repo="tools",
                    name="CI_KEY",
                )
                request = (
                    "PUT",
                    REPO + "/actions/secrets/CI_KEY",
                    [],
                    {"data": SECRET},
                    "application/json",
                )
                reply, expected = (204, b""), [{"status": 204, "target": "CI_KEY"}]
            elif op == "userCreateToken":
                expected_auth = (
                    "Basic " + base64.b64encode(("fixture:" + TOKEN).encode()).decode()
                )
                fields = binding(
                    kind,
                    op,
                    basic,
                    account="fixture",
                    name="review",
                    scopes=["read:user"],
                )
                request = (
                    "POST",
                    ROOT + "/users/fixture/tokens",
                    [],
                    {"name": "review", "scopes": ["read:user"]},
                    "application/json",
                )
                reply, expected = (
                    (201, {"id": 7, "sha1": ISSUED}),
                    [{"id": 7, "captured": True}],
                )
            elif op == "registerRepoRunner":
                fields = binding(
                    kind, op, dedicated, owner="team", repo="tools", name="build"
                )
                request = (
                    "POST",
                    REPO + "/actions/runners",
                    [],
                    {"name": "build"},
                    "application/json",
                )
                reply, expected = (
                    (201, {"id": 7, "token": ISSUED, "uuid": UUID}),
                    [{"id": 7, "captured": True}],
                )
            elif route["codec"] == "protected":
                exercise(op)
                completed.append(op)
                continue
            else:
                fields, request = fixture(spec, op, sources[op], route, account)
                reply, expected = response(spec, op, sources[op])
                if op == "userDeleteAccessToken":
                    fields.update(credential=revocation, pathUsername="fixture")
                    expected_auth = (
                        "Basic "
                        + base64.b64encode(("fixture:" + TOKEN).encode()).decode()
                    )
                    request = (
                        "DELETE",
                        ROOT + "/users/fixture/tokens/7",
                        [],
                        None,
                        None,
                    )
            variants = (
                ["form", "raw", "url"]
                if op == "repoCreateReleaseAttachment"
                else ["form"]
                if route["codec"] == "upload"
                else [""]
            )
            for variant in variants:
                sent.clear()
                if variant:
                    request = (
                        (*request[:3], FILE, "application/octet-stream")
                        if variant == "raw"
                        else (*request[:3], None, "multipart")
                    )
                    if op == "repoCreateReleaseAttachment":
                        fields["uploadMode"] = variant
                    if variant == "url":
                        fields["externalUrl"] = "https://example.org/guide.txt"
                if variant in ("form", "raw"):
                    flow = call("FlowService/CreateFlow", name="Upload review")["flow"]
                    (start,) = flow["nodes"]
                    flow.update(
                        nodes=[
                            start,
                            {
                                "id": "file",
                                "type": "core.http",
                                "configJson": json.dumps(
                                    {
                                        "url": "https://example.com/source",
                                        "responseFormat": "binary",
                                    }
                                ),
                            },
                            {
                                "id": "upload",
                                "type": kind,
                                "configJson": json.dumps(fields),
                            },
                        ],
                        edges=[
                            {"from": start["id"], "to": "file"},
                            {"from": "file", "to": "upload"},
                        ],
                    )
                    result = run(call, flow, [{}], "upload")
                else:
                    data = api.run(call, kind, fields, [{}])
                    assert not any(
                        v in json.dumps(data) for v in (SECRET, ISSUED, TOKEN, UUID)
                    ), op
                    assert data["status"] == "succeeded", (op, data.get("error"))
                    result = json.loads(data["itemsJson"])
                assert sent == [request[:3]], op
                if expected is None:
                    (item,) = result
                    assert (
                        item["binary"]["size"] == len(FILE)
                        and item["binary"]["id"]
                        and item["status"] == 200
                    )
                else:
                    assert result == expected, (op, result, expected)
            completed.append(op)
            if len(completed) % 50 == 0:
                print("Verified", len(completed), "additional operations", flush=True)
    assert set(completed) == {r["id"] for r in routes.values() if r.get("group")}
    digest = hashlib.sha256(args.bundle.read_bytes()).hexdigest()
    Path("target/expanded-results.json").write_text(
        json.dumps({"bundle": digest, "installedLoopback": sorted(completed)}, indent=2)
        + "\n"
    )
    print("Verified", len(completed), "additional operations on", digest)
