"""Replay the native HTTP adapter and installed guest against isolated transport."""

import argparse
import base64
import hashlib
import json
import sys
from pathlib import Path

HOST = "git.example.org"
ORIGIN = "https://" + HOST
BASE = ORIGIN + "/forge"
TOKEN = "fixture-forgejo-sentinel"
NATIVE = "integration.forgejo"
ITEM = {
    "owner": "Team A",
    "number": 42,
    "data": {"title": "Café & Co"},
    "branch": "feature/a +#",
    "path": "src/a b/#1%.bin",
}
LIST = {
    "baseUrl": BASE,
    "owner": "{{ $json.owner }}",
    "repository": "tools",
    "query": [
        {"name": "labels", "value": "{{ $json.owner }}"},
        {"name": "labels", "value": "b+c"},
    ],
}
CREATE = dict(LIST, operation="createIssue", body="{{ $json.data }}")
FILE = dict(
    LIST, operation="file", filePath="{{ $json.path }}", ref="{{ $json.branch }}"
)
BODY = {"id": 123, "title": "Example"}
RAW = bytes(range(256))


def downstream(call, node, credential):
    flow = call("FlowService/CreateFlow", name="Forgejo downstream")["flow"]
    (start,) = flow["nodes"]
    flow.update(
        nodes=[
            start,
            {
                "id": "read",
                "type": node,
                "configJson": json.dumps(dict(FILE, credential=credential)),
            },
            {
                "id": "out",
                "type": "core.fileConvert",
                "configJson": json.dumps({"operation": "encodeBase64"}),
            },
        ],
        edges=[{"from": start["id"], "to": "read"}, {"from": "read", "to": "out"}],
    )
    run = call(
        "RunService/StartRun",
        flowId=flow["id"],
        draft=flow,
        inputJson=json.dumps([ITEM]),
    )["runId"]
    call("RunService/WatchRun", runId=run)
    result = call(
        "RunService/GetNodeData", runId=run, nodeId="out", side="DATA_SIDE_OUTPUT"
    )
    assert json.loads(result["itemsJson"]) == [
        {"base64": base64.b64encode(RAW).decode()}
    ], result.get("error")


def check(api, args):
    calls = []
    mode = "list"

    def respond(method, path, headers, raw):
        calls.append((method, path, headers.get("Content-Type"), raw))
        assert headers["x-fixture-origin"] == ORIGIN
        prefix = "Bearer " if mode in ("generic", "generic-file") else "token "
        assert headers["Authorization"] == prefix + TOKEN
        if mode in ("denied", "file-denied"):
            return 403, {"error": TOKEN}
        if mode == "invalid":
            return 200, b"not-json"
        if mode == "echo":
            return 200, {"token": TOKEN}, {"X-Echo": TOKEN}
        return 200, RAW if "/raw/" in path else BODY, {"X-Request-Id": "fixture"}

    def account(call, base=BASE):
        return call(
            "CredentialService/CreateCredential",
            name="Forgejo " + base,
            type="forgejoApi",
            fields={"baseUrl": base, "token": TOKEN},
        )["credential"]["id"]

    if args.migration:
        with api.tenant(respond) as call:
            rows = api.native_resume(
                call, NATIVE, dict(LIST, credential=account(call)), [ITEM]
            )
            assert rows[0]["body"] == BODY
    with api.tenant(respond) as call:
        plugin = api.install(
            call, args.bundle, "wormation/plugin-forgejo" if args.marketplace else None
        )
        (kind,) = plugin["kinds"]
        activation = {
            "package": "forgejo",
            "version": plugin["version"],
            "installation": plugin["installation"],
            "enabled": True,
            "hosts": [HOST],
            "allowCredential": True,
            "acknowledgeUnsigned": True,
            "operations": [
                {"kind": kind, "operation": op, "approved": True}
                for op in ["forgejo-api", "binary-download"]
            ],
        }
        call("PluginService/SetPluginActivation", **activation)
        smoke = {
            "format": 1,
            "variables": {},
            "flows": [
                {
                    "key": "b54a3d92-317b-4817-b8f8-d9f329d8f529",
                    "name": "Forgejo · get repository",
                    "credentials": [
                        {"type": "forgejoApi", "name": "Forgejo smoke account"}
                    ],
                    "settings": {"tags": ["node-smoke-test"]},
                    "definition": {
                        "edges": [{"from": "start", "to": "read"}],
                        "nodes": [
                            {
                                "id": "start",
                                "type": "trigger.start",
                                "position": {"x": 0, "y": 0},
                                "config": {},
                            },
                            {
                                "id": "read",
                                "type": kind,
                                "position": {"x": 270, "y": 0},
                                "config": {
                                    "operation": "repository",
                                    "credential": "rustmation:credential:0",
                                    "baseUrl": BASE,
                                    "owner": "{{ $json.owner }}",
                                    "repository": "{{ $json.repository }}",
                                },
                            },
                        ],
                    },
                }
            ],
        }
        if args.marketplace:
            assert json.loads(Path("smoke.json").read_text()) == smoke
        (flow_id,) = call("VersionService/ImportBundle", bundleJson=json.dumps(smoke))[
            "flowIds"
        ]
        credential = account(call)
        wrong = account(call, "https://other.invalid")
        generic = call(
            "CredentialService/CreateCredential",
            name="Bearer",
            type="httpBearer",
            fields={"origin": ORIGIN, "token": TOKEN},
        )["credential"]["id"]
        print(kind, hashlib.sha256(args.bundle.read_bytes()).hexdigest(), flush=True)
        for mode, config, count, ok in [
            ("issues", LIST, 1, True),
            ("generic", LIST, 1, True),
            ("create", CREATE, 1, True),
            ("default", dict(LIST, operation="createIssue"), 1, True),
            ("pulls", dict(LIST, operation="pullRequests"), 1, True),
            (
                "pull",
                dict(LIST, operation="pullRequest", number="{{ $json.number }}"),
                1,
                True,
            ),
            ("repo", dict(LIST, operation="repository"), 1, True),
            ("file", FILE, 1, True),
            ("generic-file", FILE, 1, True),
            ("default-ref", dict(FILE, ref=""), 1, True),
            ("traversal", dict(FILE, filePath="a/../b"), 0, False),
            ("empty", dict(FILE, filePath="/a"), 0, False),
            ("missing", dict(LIST, owner=""), 0, False),
            ("dot", dict(LIST, repository=".."), 0, False),
            ("malformed", dict(CREATE, body="{"), 0, False),
            ("invalid", LIST, 1, False),
            ("denied", LIST, 1, False),
            ("file-denied", FILE, 1, False),
            ("wrong", LIST, 0, False),
            ("wrong-file", FILE, 0, False),
            ("wrong-root", dict(FILE, baseUrl=ORIGIN + "/other"), 0, False),
            ("echo", LIST, 1, True),
            ("multiple", LIST, 2, True),
        ]:
            pair = []
            selected = (
                generic
                if mode.startswith("generic")
                else wrong
                if mode in ("wrong", "wrong-file")
                else credential
            )
            for node in [NATIVE, kind]:
                calls.clear()
                result = api.run(
                    call,
                    node,
                    dict(config, credential=selected),
                    [ITEM] * (2 if mode == "multiple" else 1),
                )
                assert TOKEN not in json.dumps(result)
                assert len(calls) == count and result["status"] == (
                    "succeeded" if ok else "failed"
                ), (mode, node, len(calls), result.get("error"))
                rows = json.loads(result.get("itemsJson") or "[]")
                for row in rows:
                    row["headers"].pop("date", None)
                    if config.get("operation") == "file":
                        assert row["binary"].pop("id") and row["binary"]["size"] == len(
                            RAW
                        )
                pair.append((calls.copy(), rows))
            assert pair[0] == pair[1], mode
            if mode == "create":
                assert json.loads(calls[0][3]) == ITEM["data"]
            if mode == "file":
                assert (
                    calls[0][1]
                    == "/forge/api/v1/repos/Team%20A/tools/raw/src/a%20b/%231%25.bin?ref=feature%2Fa+%2B%23"
                )
            if mode == "default-ref":
                assert "?" not in calls[0][1]
            print(mode, count, "requests per implementation", flush=True)
        for node in [NATIVE, kind]:
            downstream(call, node, credential)
        calls.clear()
        result = api.run(call, kind, dict(CREATE, credential=credential), [ITEM] * 17)
        assert result["status"] == "failed" and not calls
        for revoke in [
            {"allowCredential": False},
            {"operations": activation["operations"][:1]},
            {"operations": activation["operations"][1:]},
            {"hosts": []},
        ]:

            def withdraw(revoke=revoke):
                call("PluginService/SetPluginActivation", **dict(activation, **revoke))

            result = api.resume_snapshot(
                call,
                kind,
                dict(FILE, credential=credential),
                [ITEM],
                before_resume=withdraw,
            )
            assert (
                result["status"] == "failed"
                and not calls
                and TOKEN not in json.dumps(result)
            )
            call("PluginService/SetPluginActivation", **activation)
        if args.migration:
            for selected, base, replacement in [
                (credential, BASE, generic),
                (wrong, BASE, wrong),
                (credential, "https://other.invalid", credential),
            ]:
                flow = call("FlowService/CreateFlow", name="Forgejo blocker")["flow"]
                (start,) = flow["nodes"]
                flow.update(
                    nodes=[
                        start,
                        {
                            "id": "step",
                            "type": NATIVE,
                            "configJson": json.dumps(
                                dict(LIST, credential=selected, baseUrl=base)
                            ),
                        },
                    ],
                    edges=[{"from": start["id"], "to": "step"}],
                )
                saved = call(
                    "FlowService/SaveFlow",
                    flow=flow,
                    expectedDraftVersion=flow["draftVersion"],
                )["flow"]
                preview = call(
                    "FlowService/ReviewPluginReplacement",
                    flowId=saved["id"],
                    nodeId="step",
                    draftVersion=saved["draftVersion"],
                    credentialId=replacement,
                )
                assert preview["blockers"] and not preview.get("review")
            for config, selected in [
                (LIST, credential),
                (CREATE, generic),
                (FILE, credential),
            ]:
                api.migration(
                    call, [(NATIVE, selected), (kind, selected)], config, activation
                )
            assert not calls
            api.check_second_version(call, args.bundle, activation, flow_id)
        other = call("TeamService/CreateTenant", name="Second", slug="second")[
            "tenantId"
        ]
        call("TeamService/SwitchTenant", tenantId=other)
        assert not call("PluginService/ListPlugins").get("plugins")
        try:
            api.run(call, kind, dict(CREATE, credential=credential), [ITEM])
        except RuntimeError as err:
            assert TOKEN not in str(err)
        else:
            raise AssertionError("foreign Forgejo node unexpectedly admitted")
        assert not calls
        if args.export_smoke:
            args.export_smoke.write_text(
                json.dumps(smoke, ensure_ascii=False, indent=2) + "\n"
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wormation", type=Path, default=Path("../../wormation"))
    parser.add_argument(
        "--bundle", type=Path, default=Path("target/forgejo.wormation-plugin")
    )
    parser.add_argument("--export-smoke", type=Path)
    parser.add_argument("--migration", action="store_true")
    parser.add_argument("--marketplace", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0, str(args.wormation.resolve() / "crates/plugin-host/fixtures"))
    sys.dont_write_bytecode = True
    import integration

    check(integration, args)
