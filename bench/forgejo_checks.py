"""Supplementary checks on the same disposable installation, after the matrix."""

import argparse
import hashlib
import json
import re
import secrets
import time
from pathlib import Path

from forgejo import PROJECT, Suite, api, binary_digest, request, require, safe_error

import bench

BASELINE = "0829b22765abef94463e2a6a23b47e6a2d3d023239ff39c8614bfbc6dd0916a1"
REMEDIES = {
    401: "Reconnect the Forgejo account",
    403: "Check the account scopes and repository permissions",
    404: "Check the identifier, access and enabled features",
    422: "Check the fields and their formats",
    429: "Wait for the rate limit to reset",
    503: "Check Forgejo and verify any write before retrying",
}


def baseline(previous):
    data = previous.read_bytes()
    require(hashlib.sha256(data).hexdigest() == BASELINE, "wrong baseline")
    package = json.loads(data)
    require(
        not any(
            p["package"] == "forgejo"
            for p in bench.call("PluginService/ListPlugins").get("plugins", [])
        ),
        "baseline requires a fresh installation",
    )
    old = bench.call(
        "PluginService/UploadPlugin",
        manifestJson=json.dumps(package["manifest"]),
        component=package["component"],
    )["plugin"]
    old = bench.activate(old)
    prior = bench.credential(
        old,
        "Forgejo",
        "Original account",
        origin="https://forgejo.bench.test",
        token=(bench.STATE / "fj-work").read_text().strip(),
    )
    kept = []
    status, rows, _ = bench.run(
        bench.node(old, "repository"),
        {
            "credential": prior,
            "resource": "repositories",
            "operation": "repository",
            "owner": "team",
            "repository": "tools",
        },
        name="Upgrade check",
        keep=kept,
    )
    require(
        status == "succeeded" and rows[0]["full_name"] == "team/tools",
        "v2 baseline read failed",
    )
    (bench.STATE / "v2-flow").write_text(kept[0])
    print("Saved and ran a v2.0.0 draft before installing the candidate")


def upgrade(s):
    flow = (bench.STATE / "v2-flow").read_text()
    _, *runs = bench.upgrade(flow, s.kinds["forgejo.repository"], s.creds["work"])
    require(
        all(
            run and run[0] == "succeeded" and run[1][0]["full_name"] == "team/tools"
            for run in runs
        ),
        "upgrade or restore failed",
    )
    print("v2.0.0 draft ran before upgrade, after review and after restore")


def error_message(code, err):
    """Keep the exact public message, excluding run details and response bodies."""
    message = f"Forgejo HTTP {code}. {REMEDIES[code]}."
    require(message in safe_error(err), f"missing recovery guidance for HTTP {code}")
    return message


def errors(s):
    require(
        bench.test_credential(s.creds["work"])["job"]["status"] == "succeeded",
        "connection test",
    )
    for code, host in ((401, "forgejo"), (429, "limit"), (503, "down")):
        key = str(code)
        token = secrets.token_hex(20)
        (bench.STATE / ("fj-invalid-" + key)).write_text(token)
        s.creds[key] = bench.credential(
            s.plugin,
            "Forgejo",
            "Check " + key,
            origin="https://" + host + ".bench.test",
            token=token,
        )
    messages = {}
    for code, key, op, options in (
        (401, "401", "userGetCurrent", {}),
        (403, "read", "createIssue", {"title": "Denied"}),
        (404, "work", "repository", {"repository": "absent"}),
        (429, "429", "userGetCurrent", {}),
        (503, "503", "userGetCurrent", {}),
    ):
        status, rows, err = bench.run(*s.config(op, key, **options))
        require(status == "failed" and not rows, f"expected HTTP {code}")
        messages[code] = error_message(code, err)
    # Default issue attachment policy rejects generic binary data. Use the
    # bounded file already checked by the transfer suite as the source.
    flow = bench.call("FlowService/CreateFlow", name="Rejected attachment")["flow"]
    previous = flow["nodes"][0]["id"]
    for step, (kind, config) in [
        (
            "source",
            s.config("file", "work", repository="limits", filePath="5000000.bin"),
        ),
        (
            "upload",
            s.config(
                "issueCreateIssueAttachment",
                "work",
                pathIndex="1",
                uploadMode="form",
                filename="rejected.bin",
            ),
        ),
    ]:
        flow["nodes"].append(
            {"id": step, "type": kind, "configJson": json.dumps(config)}
        )
        flow.setdefault("edges", []).append({"from": previous, "to": step})
        previous = step
    status, rows, err = bench.execute(flow, step="upload")
    require(
        status == "failed"
        and not rows
        and all(a["name"] != "rejected.bin" for a in api(PROJECT + "/issues/1/assets")),
        "expected rejected attachment without a stored asset",
    )
    messages[422] = error_message(422, err)
    require(messages.keys() == REMEDIES.keys(), "missing error case")
    print("Connection, 401, 403, 404, 422, 429 and 503 passed")
    return messages


def scan():
    # Keep run contents local. Never put secrets in SQL, argv or diagnostics.
    for table in ("runs", "node_runs", "node_run_outputs"):
        data = bench.compose(
            "exec",
            "-T",
            "postgres",
            "psql",
            "-U",
            "wormation",
            "-Atc",
            f"SELECT row_to_json(t) FROM {table} AS t",
        )
        require(data, "empty run evidence: " + table)
        safe_error(data)
    for service in ("server", "worker", "forgejo", "legacy", "peer", "proxy"):
        safe_error(bench.compose("logs", "--no-color", service))
    print("No fixture tokens or secrets found in service logs, run data or evidence")


def finalize(bundle):
    """Bind all receipts and both screenshots to this run before exporting."""
    digest = hashlib.sha256(bundle.read_bytes()).hexdigest()

    def read(name):
        data = (bench.STATE / f"forgejo-{name}.json").read_text()
        safe_error(data)
        report = json.loads(data)
        rows = report if isinstance(report, list) else [report]
        require(
            rows and all(row["digest"] == digest for row in rows),
            f"missing or stale {name} evidence",
        )
        return report

    for name in ("results", "limits", "lookups"):
        read(name)
    checks = read("checks")
    ui = read("ui")
    require(
        read("forms")["wormation"] == ui["wormation"] == bench.VERSION
        and ui["review_comment_lookups"] == 2
        and ui["palette_read"] == "pass",
        "incomplete inspector evidence",
    )
    for name in ("forgejo-picker.png", "forgejo-run.png"):
        actual = hashlib.sha256((bench.STATE / name).read_bytes()).hexdigest()
        require(ui["screenshots"][name] == actual, "screenshot changed")
    scan()
    checks["checks"].update(inspectors="pass", access_token_scan="pass")
    checks["ui"] = ui
    (bench.STATE / "forgejo-checks.json").write_text(
        json.dumps(checks, indent=2) + "\n"
    )


def lookups(s):
    release = api(PROJECT + "/releases/latest")
    comment = api(
        PROJECT + "/issues/1/comments", "work", "POST", {"body": "Lookup parent"}
    )
    parents = {
        "owner": "team",
        "repository": "tools",
        "pathIndex": "1",
        "pathUsername": "ada",
        "pathOrg": "team",
        "bodyOwnerRequired": "team",
        "bodyRepoRequired": "tools",
    }
    early = json.loads((bench.STATE / "forgejo-fixture-choices.json").read_bytes())
    require(early["digest"] == s.digest, "wrong picker evidence")
    result = early["checks"]
    done = {(i["kind"], i["field"]) for i in result}
    require(("forgejo.reviews", "pathComment") in done, "missing review comment check")
    for group, form in s.forms.items():
        for field, route in form.get("lookups", {}).items():
            if (group, field) in done:
                continue
            path = route["path"]
            values = {
                **parents,
                "pathId": str((release if "/releases/" in path else comment)["id"]),
            }
            if "/pulls/" in path:
                values["pathIndex"] = "3"
            args = {name: values[name] for name in re.findall(r"\{(\w+)\}", path)}
            target = route.get("target", field)
            if "when" in route:
                args["operation"] = route["when"]["operation"][0]
            key = "manage" if "/admin/" in path else "account"
            item = {"kind": group, "field": field}
            try:
                try:
                    reply = bench.choices(s.kinds[group], target, s.creds[key], args)
                except RuntimeError as err:
                    if "Lookup rate limit reached" not in str(err):
                        raise
                    # The stock host explicitly asks clients to retry in a minute.
                    time.sleep(61)
                    reply = bench.choices(s.kinds[group], target, s.creds[key], args)
                choices = reply.get("choices", [])
                require(
                    choices and not reply.get("skipped"), "empty or invalid projection"
                )
                if field in ("number", "pathIndex"):
                    require(
                        any(
                            c["value"] == "3" and c["label"] == "Add guide"
                            for c in choices
                        ),
                        "incorrect local number",
                    )
                if field == "bodyIndexRequired":
                    require(
                        any(c["value"] == "1" for c in choices)
                        and all(c["value"] != "3" for c in choices),
                        "expected issue numbers without pull requests",
                    )
                item.update(status="pass", count=len(choices))
            except (RuntimeError, ValueError) as e:
                item.update(status="failed")
                print("Lookup failed:", group, field, type(e).__name__)
            result.append(item)
    (bench.STATE / "forgejo-lookups.json").write_text(
        json.dumps({"digest": s.digest, "checks": result}, indent=2) + "\n"
    )
    expected = {
        (kind, field)
        for kind, form in s.forms.items()
        for field in form.get("lookups", {})
    }
    require(
        len(result) == len(expected) == 135
        and {(i["kind"], i["field"]) for i in result} == expected
        and all(i["status"] == "pass" and i["count"] > 0 for i in result),
        "incomplete lookups",
    )
    print(len(result), "lookups returned choices")
    kind = s.kinds["forgejo.repository"]
    grants = bench.activate(s.plugin, lookups=False)
    try:
        try:
            bench.choices(
                kind,
                "number",
                s.creds["work"],
                {"owner": "team", "repository": "tools"},
            )
        except RuntimeError as err:
            require(
                any(
                    k in str(err).lower()
                    for k in (
                        "denied",
                        "approval",
                        "approved",
                        "grant",
                        "disabled",
                        "permission",
                    )
                ),
                "unexpected lookup failure",
            )
        else:
            raise ValueError("lookup still allowed")
        (row,) = s.run(
            "pullRequest", "work", address="combined", repo="team/tools", number="3"
        )
        require(row["number"] == 3 and row["id"] != 3, "manual selection failed")
    finally:
        bench.activate(grants)
    print("Revocation and manual combined repository passed")


def examples(s, source):
    # Find my work lists pulls for every repository. The uninitialized
    # adoption and the converted mirror have no pull request API.
    for name in ("adopt", "mirror"):
        path = "/repos/ada/" + name
        if request("/api/v1" + path)[0] == 200:
            api(path, "account", "DELETE")
    # Create one failed run for the issue example without evaluating any shell step.
    runner = api(PROJECT + "/actions/runners", "account", "POST", {"name": "examples"})
    (bench.STATE / "fj-runner-examples").write_text(runner["token"])
    auth = {
        "X-Runner-UUID": runner["uuid"],
        "X-Runner-Token": runner["token"],
        "Connect-Protocol-Version": "1",
    }

    def rpc(action, body):
        code, data = request(
            "/api/actions/runner.v1.RunnerService/" + action,
            method="POST",
            body=body,
            headers=auth,
        )
        require(code == 200, "example runner " + action)
        return json.loads(data)

    rpc("Declare", {"version": "bench", "labels": ["local-repo"]})
    api(
        PROJECT + "/actions/workflows/test.yml/dispatches",
        "account",
        "POST",
        {"ref": "main"},
    )
    task = bench.wait(lambda: rpc("FetchTask", {}).get("task"), seconds=15)
    (bench.STATE / "fj-job-examples").write_text(task["context"]["token"])
    rpc("UpdateTask", {"state": {"id": task["id"], "result": "RESULT_FAILURE"}})
    bench.wait(
        lambda: api(PROJECT + "/actions/runs?status=failure")["workflow_runs"],
        seconds=15,
    )
    release = api(PROJECT + "/releases/latest")
    assets = PROJECT + f"/releases/{release['id']}/assets"
    code, _ = request(
        "/api/v1" + assets + "?name=example.txt",
        "work",
        "POST",
        "Guide",
        media="application/octet-stream",
    )
    require(code == 201, "example attachment")
    fixtures = json.loads((source / "smoke.json").read_bytes())
    ids = bench.call("VersionService/ImportBundle", bundleJson=json.dumps(fixtures))[
        "flowIds"
    ]
    require(len(ids) == 5, "missing examples")
    for identifier in ids:
        flow = bench.call("FlowService/GetFlow", id=identifier)["flow"]
        for node in flow["nodes"]:
            if node["type"] in ("trigger.start", "core.filter"):
                continue
            require(node["type"] in s.kinds.values(), "wrong example pin")
            config = json.loads(node["configJson"])
            if s.routes[config["operation"]]["method"] != "GET":
                require(
                    node.get("disabled")
                    and config["operation"] in ("createIssue", "issueCreateComment"),
                    "unexpected example write",
                )
                node["disabled"] = False
            config["credential"] = s.creds["work"]
            node["configJson"] = json.dumps(config)
        step = max(n["id"] for n in flow["nodes"] if n["id"].startswith("step"))
        status, rows, error = bench.execute(flow, step=step)
        require(status == "succeeded" and rows, safe_error(error))
        name = flow["name"]
        if "Triage" in name:
            comments = api(PROJECT + "/issues/comments")
            require(
                all(
                    any(
                        c["id"] == r["id"] and c["body"].startswith("Review: ")
                        for c in comments
                    )
                    for r in rows
                ),
                "triage writes",
            )
        elif "Find" in name:
            require(
                any(x["title"] == "Add guide" for x in rows), "pull request missing"
            )
        elif "failed" in name:
            require(
                all(
                    api(PROJECT + "/issues/" + str(r["number"]))["title"].startswith(
                        "Failed build: "
                    )
                    for r in rows
                ),
                "issue writes",
            )
        elif "release" in name:
            require(any(r["name"] == "example.txt" for r in rows), "wrong attachment")
        elif "file" in name:
            require(
                binary_digest(rows[0]["binary"]["id"])
                == hashlib.sha256(b"# Getting started\n").hexdigest(),
                "wrong file",
            )
        else:
            raise ValueError("unknown example")
        print(name, len(rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("previous", type=Path)
    parser.add_argument("--finalize", action="store_true")
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    if args.baseline:
        baseline(args.previous)
        return
    if args.finalize:
        finalize(args.bundle)
        return
    suite = Suite(args.source, args.bundle)
    checks = {}
    messages = {}
    for name, run, params in (
        ("upgrade", upgrade, (suite,)),
        ("errors", errors, (suite,)),
        ("examples", examples, (suite, args.source)),
        ("lookups", lookups, (suite,)),
    ):
        try:
            result = run(*params)
            if name == "errors":
                messages = result
            checks[name] = "pass"
        except (
            ValueError,
            KeyError,
            IndexError,
            RuntimeError,
            TimeoutError,
            OSError,
        ) as exc:
            # Never include API payloads or command output in exported evidence.
            checks[name] = "fail"
            print(
                name,
                "failed:",
                safe_error(str(exc)) if type(exc) is ValueError else type(exc).__name__,
            )
    (bench.STATE / "forgejo-checks.json").write_text(
        json.dumps(
            {
                "digest": suite.digest,
                "service": suite.service,
                "checks": checks,
                "messages": messages,
            },
            indent=2,
        )
        + "\n"
    )
    require(all(v == "pass" for v in checks.values()), "supplementary checks failed")


if __name__ == "__main__":
    main()
