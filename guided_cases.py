"""Installed prototype acceptance. Use only a disposable tenant with loopback transport."""

import hashlib
import json
import urllib.request
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from examples import BASE, REPO, connection_type, examples, pins

TOKEN = "fixture-forgejo-guided-sentinel"
OTHER_TOKEN = "fixture-forgejo-second-instance"
ROOT = "/forge/api/v1"
PROJECT = ROOT + "/repos/team/tools"


def describe(call, kinds, connection):
    token = call(
        "AuthService/IssueApiToken",
        name="Guided discovery",
        scopes=["flows:read", "credentials:read"],
    )["token"]
    routes = json.loads(Path("src/routes.json").read_text())
    for group, resource in sorted(
        {(r["kind"], r["resource"]) for r in routes.values()}
    ):
        subset = {
            key: row
            for key, row in routes.items()
            if row["resource"] == resource and row["kind"] == group
        }
        kind = kinds[next(iter(subset.values()))["kind"]]
        args = {"type": kind, "config": {"resource": resource}}
        body = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "describe_node_type", "arguments": args},
        }
        req = urllib.request.Request(
            call.url + "/mcp",
            json.dumps(body).encode(),
            {
                "Authorization": "Bearer " + token,
                "Content-Type": "application/json",
                "Accept": "application/json, text/event-stream",
                "MCP-Protocol-Version": "2025-06-18",
            },
        )
        with urllib.request.urlopen(req, timeout=10) as response:
            data = response.read().decode()
        if not data.startswith("{"):
            data = next(
                line[5:]
                for line in data.splitlines()
                if line.startswith("data:") and "result" in line
            )
        info = json.loads(data)["result"]["structuredContent"]
        fields = {f["name"]: f for f in info["configSchema"]["fields"]}
        assert {o["value"] for o in fields["operation"]["options"]} == subset.keys()
        assert all("lookup" not in f for f in fields.values())
        assert "baseUrl" not in fields
        assert info["credentials"][0]["types"] == [connection]
    print("MCP filtered every resource to its declared operations")


def upgrade(api, call, previous, activation, target, credential, save, run, calls):
    old = api.install(call, previous)
    assert old["version"] in ("0.1.0", "0.2.0", "1.0.0")
    source = next(k for k in old["kinds"] if ".forgejo.repository@" in k)
    call(
        "PluginService/SetPluginActivation",
        **dict(
            activation,
            version=old["version"],
            installation=old["installation"],
            approvedTypes=[],
            hosts=["git.example.org"],
            allowCredential=True,
            operations=[dict(op, approved=True) for op in old["operations"]],
        ),
    )
    flow = call("FlowService/CreateFlow", name="Forgejo review")["flow"]
    (start,) = flow["nodes"]
    legacy = call(
        "CredentialService/CreateCredential",
        name="Legacy Forgejo",
        type="forgejoApi",
        fields={"baseUrl": BASE, "token": TOKEN},
    )["credential"]["id"]
    config = {
        "baseUrl": BASE,
        "owner": "team",
        "repository": "tools",
        "credential": legacy,
        "operation": "repository",
    }
    if old["version"] == "1.0.0":
        config["resource"] = "repositories"
    flow["nodes"].append(
        {"id": "read", "type": source, "configJson": json.dumps(config)}
    )
    flow["edges"] = [{"from": start["id"], "to": "read"}]
    original = save(call, flow)
    published = call(
        "VersionService/PublishFlow",
        flowId=flow["id"],
        expectedDraftVersion=original["draftVersion"],
        expectedPublishedVersion=original.get("publishedVersion", "0"),
    )["flow"]
    calls.clear()
    selection = {"nodeId": "read", "source": source, "target": target}
    blocked = call(
        "FlowService/ReviewPluginUpgrade",
        flow=published,
        selection=[selection],
    )
    assert not blocked.get("review") and not calls
    replacement = dict(config, credential=credential, resource="repositories")
    del replacement["baseUrl"]
    if old["version"] == "0.1.0":
        replacement["useRawData"] = True
    review = call(
        "FlowService/ReviewPluginUpgrade",
        flow=published,
        selection=[dict(selection, configJson=json.dumps(replacement))],
    )
    assert review.get("review") and not calls, review.get("diagnostics")
    (patch,) = review["patch"]
    converted = json.loads(patch["configJson"])
    assert "baseUrl" not in converted and converted["credential"] == credential
    assert (
        converted["resource"] == "repositories"
        and converted["operation"] == "repository"
    )
    envelope = old["version"] == "0.1.0"
    assert converted.get("useRawData", False) == envelope
    published["nodes"][1].update(type=target, configJson=patch["configJson"])
    updated = save(call, published)
    assert updated["publishedVersion"] == original["draftVersion"] and not calls
    (row,) = run(call, updated, [{}], "read")
    assert (row["body"] if envelope else row) == {"name": "tools"} and len(calls) == 1
    restored = call(
        "VersionService/RestoreVersion",
        flowId=flow["id"],
        version=original["draftVersion"],
        expectedDraftVersion=updated["draftVersion"],
    )["flow"]
    assert restored["nodes"] == original["nodes"] and len(calls) == 1
    print(old["version"], "manual draft upgrade and restore passed")


def check(api, args, save, run):
    kinds = pins(args.bundle)
    calls = []
    count = 2
    mode = ""
    observed = set()

    def respond(method, url, headers, raw):
        if headers["x-fixture-origin"] == "https://other.example.org":
            assert headers["authorization"] == "token " + OTHER_TOKEN
            assert method == "GET" and url == "/second/site/api/v1/user" and not raw
            calls.append((method, url, [], None))
            return 200, {"login": "other"}
        assert headers["x-fixture-origin"] == "https://git.example.org"
        assert headers["authorization"] == "token " + TOKEN
        parts = urlsplit(url)
        path = parts.path
        query = parse_qsl(parts.query, keep_blank_values=True)
        body = json.loads(raw) if raw else None
        calls.append((method, path, query, body))
        if mode == "lost":
            return None, None
        observed.add((method, path))
        if method == "POST":
            if path == PROJECT + "/issues":
                assert body == {
                    "title": "Failed build: CI",
                    "body": "Inspect https://git.example.org/run/7",
                }
                return 201, {
                    "number": 12,
                    "html_url": "https://git.example.org/issues/12",
                    "body": body["body"],
                }
            assert path == PROJECT + f"/issues/{len(calls) - 1}/comments"
            assert body == {"body": f"Review: task {len(calls) - 1}"}
            return 201, body
        assert method == "GET" and not raw
        if path == PROJECT + "/issues":
            assert query == [("type", "issues"), ("state", "open")]
            return 200, [
                {"number": i, "title": f"task {i}", "state": "open"}
                for i in range(1, count + 1)
            ]
        if path == ROOT + "/user/repos":
            return 200, [{"owner": {"login": "team"}, "name": "tools"}]
        if path == PROJECT + "/pulls":
            return 200, [{"number": 5}, {"number": 8}]
        if path == PROJECT + "/actions/runs":
            assert query == [("status", "failure")]
            return 200, {
                "workflow_runs": [
                    {"title": "CI", "html_url": "https://git.example.org/run/7"}
                ]
            }
        if path == PROJECT + "/releases/latest":
            return 200, {"id": 55, "tag_name": "v3", "assets": [{"id": 123}]}
        if path == PROJECT + "/releases/55/assets":
            return 200, [{"id": 123}, {"id": 124}]
        if path == PROJECT + "/raw/src/guide.md":
            assert query == [("ref", "feature/a")]
            return 200, b"fixture file"
        if path == ROOT + "/user":
            return 200, {"login": "tester"}
        if path == PROJECT + "/pulls/7":
            return 200, {"number": 7}
        if path == PROJECT:
            return 200, {"name": "tools"}
        assert path == ROOT + "/repos/search"
        assert query[0] == ("q", "team & tools")
        if len(query) == 1:
            return (
                200,
                {"ok": True, "data": [{"id": 7}, {"id": 9}]},
                {"Link": '<https://foreign.invalid/wrong?page=2>; rel="next"'},
            )
        assert query[1:] == [("page", "2")]
        if mode == "failure":
            return 429, {"message": TOKEN}
        return 200, {"ok": True, "data": []}

    with api.tenant(respond) as call:
        plugin = api.install(
            call, args.bundle, "wormation/plugin-forgejo" if args.marketplace else None
        )
        assert set(kinds.values()) == set(plugin["kinds"])
        connection = connection_type(plugin)
        assert not plugin.get("requestsCredential")
        fixture = examples(args.bundle, connection)
        if not args.export_smoke:
            assert json.loads(Path("smoke.json").read_text()) == fixture
        print("Installed bundle", hashlib.sha256(args.bundle.read_bytes()).hexdigest())
        grants = [dict(op, approved=True) for op in plugin["operations"]]
        activation = {
            "package": "forgejo",
            "version": plugin["version"],
            "installation": plugin["installation"],
            "enabled": True,
            "approvedTypes": [connection],
            "acknowledgeUnsigned": True,
            "operations": grants,
        }
        call("PluginService/SetPluginActivation", **activation)
        describe(call, kinds, connection)
        ids = call("VersionService/ImportBundle", bundleJson=json.dumps(fixture))[
            "flowIds"
        ]
        assert len(ids) == 5
        credential = call(
            "CredentialService/CreateCredential",
            name="Forgejo guided test",
            type=connection,
            fields={"origin": BASE, "token": TOKEN},
        )["credential"]["id"]
        job = call("CredentialService/TestCredential", id=credential)
        events = call("CredentialService/WatchCredentialJob", jobId=job["jobId"])
        assert events[-1]["job"]["status"] == "succeeded"
        assert TOKEN not in json.dumps(events)
        assert calls == [("GET", ROOT + "/user", [], None)]
        calls.clear()
        observed.clear()
        incompatible = []
        for kind, fields in [
            ("httpBearer", {"origin": "https://git.example.org", "token": TOKEN}),
            ("forgejoApi", {"baseUrl": BASE, "token": TOKEN}),
            (
                "httpBasic",
                {
                    "origin": "https://git.example.org",
                    "username": "fixture",
                    "password": TOKEN,
                },
            ),
        ]:
            wrong = call(
                "CredentialService/CreateCredential",
                name="Incompatible " + kind,
                type=kind,
                fields=fields,
            )["credential"]["id"]
            incompatible.append(wrong)
        for wrong in ["", *incompatible]:
            try:
                result = api.run(
                    call,
                    kinds["forgejo.repository"],
                    {
                        "credential": wrong,
                        "resource": "account",
                        "operation": "userGetCurrent",
                    },
                    [{}],
                )
            except RuntimeError as err:
                assert "credential" in str(err).lower() and TOKEN not in str(err)
            else:
                assert result["status"] == "failed"
            assert not calls
        other = call(
            "CredentialService/CreateCredential",
            name="Second Forgejo instance",
            type=connection,
            fields={
                "origin": "https://other.example.org/second/site",
                "token": OTHER_TOKEN,
            },
        )["credential"]["id"]
        result = api.run(
            call,
            kinds["forgejo.repository"],
            {
                "credential": other,
                "baseUrl": BASE,
                "resource": "account",
                "operation": "userGetCurrent",
            },
            [{}],
        )
        assert result["status"] == "succeeded" and OTHER_TOKEN not in json.dumps(result)
        assert json.loads(result["itemsJson"]) == [{"login": "other"}]
        assert calls == [("GET", "/second/site/api/v1/user", [], None)]
        calls.clear()
        flows = {}
        for flow_id in ids:
            flow = call("FlowService/GetFlow", id=flow_id)["flow"]
            for node in flow["nodes"]:
                if node["type"] not in kinds.values():
                    continue
                config = json.loads(node["configJson"])
                if config["operation"] in ("createIssue", "issueCreateComment"):
                    assert node["disabled"]
                    node["disabled"] = False  # Only in the isolated tenant.
                node["configJson"] = json.dumps(dict(config, credential=credential))
            flows[flow["name"]] = save(call, flow)
        assert not calls
        for sample in fixture["flows"]:
            flow = flows[sample["name"]]
            last = sample["definition"]["nodes"][-1]["id"]
            calls.clear()
            result = run(call, flow, [{}], last)
            if last == "step3":
                for count in (2, 0, 17):
                    if count != 2:
                        calls.clear()
                        result = run(call, flow, [{}], last)
                    assert len(calls) == count + 1 and len(result) == count, (
                        len(calls),
                        result,
                    )
                    assert result == [
                        {"body": f"Review: task {i}"} for i in range(1, count + 1)
                    ]
            elif last == "step1":
                assert (
                    len(calls) == 1
                    and result[0]["binary"]["id"]
                    and result[0]["binary"]["size"] == 12
                )
            elif "work" in flow["name"]:
                assert len(calls) == 2 and result == [{"number": 5}, {"number": 8}]
            elif "build" in flow["name"]:
                assert (
                    len(calls) == 2
                    and result[0]["number"] == 12
                    and result[0]["body"].startswith("Inspect ")
                )
            else:
                assert len(calls) == 2 and result == [{"id": 123}, {"id": 124}]
            print("Passed:", flow["name"], flush=True)

        def invoke(resource, operation, **fields):
            calls.clear()
            settings = dict(
                credential=credential,
                resource=resource,
                operation=operation,
                **fields,
            )
            result = api.run(call, kinds["forgejo.repository"], settings, [{}])
            assert TOKEN not in json.dumps(result)
            return result

        for resource, operation, config, expected in [
            (
                "account",
                "userGetCurrent",
                {"baseUrl": "https://stale.invalid"},
                [{"login": "tester"}],
            ),
            ("repositories", "repository", REPO, [{"name": "tools"}]),
            ("pulls", "pullRequest", dict(REPO, number="7"), [{"number": 7}]),
        ]:
            data = invoke(resource, operation, **config)
            assert len(calls) == 1 and json.loads(data["itemsJson"]) == expected
        search = {"q": "team & tools", "allPages": True}
        data = invoke("repositories", "repoSearch", **search)
        assert len(calls) == 2 and json.loads(data["itemsJson"]) == [
            {"id": 7},
            {"id": 9},
        ]
        data = invoke("repositories", "repoSearch", **search, useRawData=True)
        assert (
            len(calls) == 1
            and len(json.loads(data["itemsJson"])[0]["body"]["data"]) == 2
        )
        routes = json.loads(Path("src/routes.json").read_text())
        routes = {k: v for k, v in routes.items() if not v.get("group")}
        expected = {
            (
                r["method"],
                ROOT
                + r["path"].format(
                    owner="team",
                    repo="tools",
                    id="55",
                    filepath="src/guide.md",
                    index="7" if r["id"] == "repoGetPullRequest" else "1",
                ),
            )
            for r in routes.values()
        }
        comments = {("POST", PROJECT + f"/issues/{i}/comments") for i in range(2, 18)}
        assert len(expected) == len(routes) == 13 and observed == expected | comments, (
            observed ^ expected
        )
        mode = "failure"
        data = invoke("repositories", "repoSearch", **search)
        assert len(calls) == 2 and data["status"] == "failed" and "429" in data["error"]
        mode = "lost"
        data = invoke("issues", "createIssue", **REPO, title="Test")
        assert (
            len(calls) == 1
            and data["status"] == "failed"
            and "unknown" in data["error"]
        )
        print(
            "All 13 guided actions exercised; raw, paging, failure and single-send checks passed"
        )
        mode = ""
        if args.previous_bundle:
            upgrade(
                api,
                call,
                args.previous_bundle,
                activation,
                kinds["forgejo.repository"],
                credential,
                save,
                run,
                calls,
            )
        calls.clear()
        call("PluginService/SetPluginActivation", **dict(activation, approvedTypes=[]))
        try:
            result = invoke("account", "userGetCurrent")
        except RuntimeError as err:
            assert TOKEN not in str(err)
        else:
            assert result["status"] == "failed"
        assert not calls
        if args.export_smoke:
            args.export_smoke.write_text(
                json.dumps(fixture, ensure_ascii=False, indent=2) + "\n"
            )
