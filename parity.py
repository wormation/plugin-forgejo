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
BODY = {"id": 123, "title": "Example", "number": 7, "body": "note"}
ISSUES = [BODY, {"number": 8, "status": "open", "headers": [], "body": "next"}]
RAW = bytes(range(256))


def save_and_reopen(call, flow):
    saved = call(
        "FlowService/SaveFlow", flow=flow, expectedDraftVersion=flow["draftVersion"]
    )["flow"]
    reopened = call("FlowService/GetFlow", id=flow["id"])["flow"]
    assert saved["nodes"] == reopened["nodes"]
    return reopened


def run_draft(call, flow, items, node="out"):
    run = call(
        "RunService/StartRun",
        flowId=flow["id"],
        draft=flow,
        inputJson=json.dumps(items),
    )["runId"]
    call("RunService/WatchRun", runId=run)
    state = call("RunService/GetRun", runId=run)["state"]["run"]
    assert state["status"] == "succeeded", state.get("error")
    result = call(
        "RunService/GetNodeData", runId=run, nodeId=node, side="DATA_SIDE_OUTPUT"
    )
    return json.loads(result.get("itemsJson") or "[]")


def downstream(call, node, credential, calls, candidate):
    flow = call("FlowService/CreateFlow", name="Forgejo downstream")["flow"]
    (start,) = flow["nodes"]
    config = dict(LIST, credential=credential, operation="issues")
    flow.update(
        nodes=[
            start,
            {"id": "read", "type": node, "configJson": json.dumps(config)},
            {"id": "out", "type": "core.set"},
        ],
        edges=[{"from": start["id"], "to": "read"}, {"from": "read", "to": "out"}],
    )
    if candidate:
        for raw in [False, True]:
            config["useRawData"] = raw
            read, out = flow["nodes"][1:]
            read["configJson"] = json.dumps(config)
            out["configJson"] = json.dumps(
                {
                    "keepOnlySet": True,
                    "assignments": [
                        {
                            "name": "issue",
                            "value": "{{ $json.body }}"
                            if raw
                            else "{{ $json.number }}",
                        },
                        {
                            "name": "source",
                            "value": "{{ $('" + start["id"] + "').linked().owner }}",
                        },
                    ],
                }
            )
            flow = save_and_reopen(call, flow)
            assert json.loads(flow["nodes"][1]["configJson"]) == config
            inputs = [dict(ITEM, owner=str(i)) for i in range(16)]
            calls.clear()
            rows = run_draft(call, flow, inputs)
            assert len(calls) == 16
            expected = []
            for i in range(16):
                issues = ISSUES[:i]
                for value in [issues] if raw else [issue["number"] for issue in issues]:
                    expected.append({"issue": value, "source": str(i)})
            assert rows == expected, rows
            if not raw:
                calls.clear()
                assert run_draft(call, flow, inputs[:1]) == [] and len(calls) == 1
                calls.clear()
                assert run_draft(call, flow, inputs[:2]) == [
                    {"issue": 7, "source": "1"}
                ]
                assert len(calls) == 2
            print("reopened draft", raw, len(rows), "linked rows from 16 requests")

    read, out = flow["nodes"][1:]
    config.update(FILE)  # Keep the checked full-response setting.
    read["configJson"] = json.dumps(config)
    out.update(
        type="core.fileConvert", configJson=json.dumps({"operation": "encodeBase64"})
    )
    flow = save_and_reopen(call, flow)
    assert json.loads(flow["nodes"][1]["configJson"]) == config
    calls.clear()
    assert run_draft(call, flow, [ITEM]) == [{"base64": base64.b64encode(RAW).decode()}]
    assert len(calls) == 1 and "/raw/" in calls[0][1]


def upgrade(api, call, previous, activation, credential, calls):
    """Review a pinned 0.1.0 draft and restore it without executing any writes."""
    old = api.install(call, previous)
    assert old["version"] == "0.1.0"
    (source,) = old["kinds"]
    target = activation["operations"][0]["kind"]
    call(
        "PluginService/SetPluginActivation",
        **dict(
            activation,
            version=old["version"],
            installation=old["installation"],
            operations=[dict(grant, kind=source) for grant in activation["operations"]],
        ),
    )
    flow = call("FlowService/CreateFlow", name="Forgejo upgrade")["flow"]
    (start,) = flow["nodes"]
    config = dict(LIST, credential=credential)
    flow["nodes"].append(
        {"id": "read", "type": source, "configJson": json.dumps(config)}
    )
    flow["edges"] = [{"from": start["id"], "to": "read"}]
    original = save_and_reopen(call, flow)
    calls.clear()
    (legacy,) = run_draft(call, original, [ITEM], "read")
    assert legacy["body"] == ISSUES and legacy["status"] == 200 and legacy["headers"]
    assert len(calls) == 1
    calls.clear()
    published = call(
        "VersionService/PublishFlow",
        flowId=flow["id"],
        expectedDraftVersion=original["draftVersion"],
        expectedPublishedVersion=original.get("publishedVersion", "0"),
    )["flow"]
    review = call(
        "FlowService/ReviewPluginUpgrade",
        flow=published,
        selection=[{"nodeId": "read", "source": source, "target": target}],
    )
    assert (
        review.get("review")
        and "Added: useRawData" in review["diagnostics"][0]["changes"]
    ), review
    (patch,) = review["patch"]
    assert patch["target"] == target and json.loads(patch["configJson"]) == config
    published["nodes"][1].update(type=target, configJson=patch["configJson"])
    updated = save_and_reopen(call, published)
    assert updated["publishedVersion"] == original["draftVersion"] and not calls
    assert run_draft(call, updated, [ITEM], "read") == ISSUES and len(calls) == 1
    calls.clear()
    restored = call(
        "VersionService/RestoreVersion",
        flowId=flow["id"],
        version=original["draftVersion"],
        expectedDraftVersion=updated["draftVersion"],
    )["flow"]
    assert restored["nodes"] == original["nodes"] and not calls
    print("0.1.0 review, draft upgrade and rollback passed")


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
        if mode == "missing-issue" or (mode == "partial" and len(calls) == 2):
            return 404, {"message": TOKEN}
        if mode == "lost":
            return None, None
        if mode == "mixed":
            return 200, [{"id": 1}, 2, None, [3], 2]
        if mode == "overflow":
            return 200, [0] * 100001
        if mode == "bytes":
            return 200, [{"id": "a" * 1_900_000}]
        if mode == "draft" and "/raw/" not in path:
            owner = path.split("/repos/")[1].split("/")[0]
            return 200, ISSUES[: int(owner)]
        if mode == "empty-list":
            return 200, []
        if mode in ("issues", "pulls", "multiple", "upgrade"):
            return 200, ISSUES, {"X-Request-Id": "fixture"}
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
        candidate = not args.migration
        version = "0.2.0" if candidate else "0.1.0"
        component = base64.b64decode(json.loads(args.bundle.read_bytes())["component"])
        digest = hashlib.sha256(component).hexdigest()
        assert kind == f"tenantpkg.forgejo.forgejo.repository@{version}:{digest}"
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
        if candidate and not args.export_smoke:
            fixture = json.loads(Path("smoke.json").read_text())
            assert fixture == smoke, "Re-pin smoke.json using --export-smoke"
            smoke = fixture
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
        if candidate:
            mode = "smoke"
            imported = call("FlowService/GetFlow", id=flow_id)["flow"]
            read = next(n for n in imported["nodes"] if n["id"] == "read")
            assert read["type"] == kind
            read["configJson"] = json.dumps(
                dict(json.loads(read["configJson"]), credential=credential)
            )
            imported = save_and_reopen(call, imported)
            assert run_draft(
                call, imported, [{"owner": "team", "repository": "tools"}], "read"
            ) == [BODY]
            assert len(calls) == 1 and calls[0][1] == "/forge/api/v1/repos/team/tools"
            mode = "draft"
            downstream(call, kind, credential, calls, True)
            if args.previous_bundle:
                mode = "upgrade"
                upgrade(api, call, args.previous_bundle, activation, credential, calls)

            for mode, config, expected in [
                ("issues", LIST, ISSUES),
                (
                    "pulls",
                    dict(LIST, operation="pullRequests", useRawData=False),
                    ISSUES,
                ),
                ("empty-list", LIST, []),
                ("echo", LIST, [{"token": "[redacted]"}]),
                (
                    "mixed",
                    LIST,
                    [
                        {"id": 1},
                        {"value": 2},
                        {"value": None},
                        {"value": [3]},
                        {"value": 2},
                    ],
                ),
                ("create", CREATE, [BODY]),
                ("repo", dict(LIST, operation="repository"), [BODY]),
                ("pull", dict(LIST, operation="pullRequest", number="42"), [BODY]),
            ]:
                calls.clear()
                result = api.run(
                    call, kind, dict(config, credential=credential), [ITEM]
                )
                assert (
                    result["status"] == "succeeded"
                    and json.loads(result["itemsJson"]) == expected
                ), mode
                assert len(calls) == 1
                if mode == "create":
                    assert json.loads(calls[0][3]) == ITEM["data"]
                    assert (
                        calls[0][1]
                        == "/forge/api/v1/repos/Team%20A/tools/issues?labels=Team+A&labels=b%2Bc"
                    )
            for mode, config, count, reason in [
                ("bad-flag", dict(CREATE, useRawData="false"), 0, "useRawData"),
                ("missing-issue", LIST, 1, "404"),
                ("invalid", LIST, 1, "not valid JSON"),
                ("overflow", LIST, 1, "100,000"),
                ("bytes", LIST, 9, "16 MiB"),
                ("lost", CREATE, 1, ""),
                ("partial", CREATE, 2, "404"),
            ]:
                calls.clear()
                result = api.run(
                    call,
                    kind,
                    dict(config, credential=credential),
                    [ITEM] * (count + 1),
                )
                assert TOKEN not in json.dumps(result)
                assert (
                    result["status"] == "failed"
                    and len(calls) == count
                    and reason in result["error"]
                ), (mode, len(calls), result.get("error"))
            mode = "partial"
            calls.clear()
            inputs = [dict(ITEM, number=i) for i in range(3)]
            result = api.run(
                call, kind, dict(CREATE, credential=credential), inputs, collect=True
            )
            assert TOKEN not in json.dumps(result)
            assert len(calls) == 3 and json.loads(result["itemsJson"]) == [BODY, BODY]
            (failure,) = result["failures"]
            assert failure["item"] == inputs[1] and "404" in failure["error"], failure
            print("direct responses, limits, stop and collect passed")

        for mode, config, count, ok in [
            ("issues", LIST, 1, True),
            ("empty-list", LIST, 1, True),
            ("missing-issue", LIST, 1, False),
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
                settings = dict(config, credential=selected)
                if candidate and node == kind:
                    settings["useRawData"] = True
                result = api.run(
                    call,
                    node,
                    settings,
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
        mode = "file"
        downstream(call, NATIVE, credential, calls, False)
        if not candidate:
            downstream(call, kind, credential, calls, False)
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
    parser.add_argument("--expanded-only", action="store_true")
    parser.add_argument("--migration", action="store_true")
    parser.add_argument("--previous-bundle", type=Path)
    parser.add_argument("--marketplace", action="store_true")
    args = parser.parse_args()
    if args.migration and (args.previous_bundle or args.export_smoke):
        parser.error("--migration is reserved for the approved native replacement pin")
    sys.path.insert(0, str(args.wormation.resolve() / "crates/plugin-host/fixtures"))
    sys.dont_write_bytecode = True
    import integration

    version = json.loads(args.bundle.read_bytes())["manifest"]["version"]
    if version == "1.0.0":
        if args.migration or args.marketplace:
            parser.error(
                "Use a published package for migration or Marketplace verification"
            )
        import guided_cases
        import installed_cases

        if not args.expanded_only:
            guided_cases.check(integration, args, save_and_reopen, run_draft)
        installed_cases.check(integration, args, run_draft)
    else:
        check(integration, args)
