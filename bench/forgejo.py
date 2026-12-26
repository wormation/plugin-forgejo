"""Exercise an installed Forgejo bundle on a fresh, disposable Forgejo bench."""

import argparse
import base64
import hashlib
import json
import subprocess
import tempfile
import time
from collections import Counter
from pathlib import Path
from urllib.parse import quote, urlencode
from uuid import UUID

import bench

PROJECT = "/repos/team/tools"
API = "/api/v1"
METHODS = {"GET": 237, "POST": 83, "PUT": 27, "PATCH": 22, "DELETE": 85}
SERVICES = {"legacy": "legacy", "peer": "peer"}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def request(
    path,
    key="account",
    method="GET",
    body=None,
    *,
    media="application/json",
    headers=None,
):
    """Only address the local TLS proxy. Never copy credentials into command arguments."""
    host = SERVICES.get(key, "forgejo") + ".bench.test"
    args = [
        "curl",
        "-sS",
        "--max-time",
        "35",
        "--cacert",
        str(bench.STATE / "tls/ca.crt"),
        "--resolve",
        f"{host}:{bench.TLS_PORT}:127.0.0.1",
        "-X",
        method,
        "-H",
        "@-",
        "-w",
        "\n%{http_code}",
        f"https://{host}:{bench.TLS_PORT}{path}",
    ]
    if headers is None:
        headers = {
            "Authorization": "token "
            + (bench.STATE / ("fj-" + key)).read_text().strip()
        }
    with tempfile.NamedTemporaryFile(dir=bench.STATE) as payload:
        if body is not None:
            payload.write(
                (json.dumps(body) if media == "application/json" else body).encode()
            )
            payload.flush()
            args += [
                "-H",
                "Content-Type: " + media,
                "--data-binary",
                "@" + payload.name,
            ]
        reply = subprocess.run(
            args,
            input="".join(f"{k}: {v}\n" for k, v in headers.items()).encode(),
            capture_output=True,
            check=True,
        ).stdout
    data, status = reply.rsplit(b"\n", 1)
    return int(status), data


def api(path, key="account", method="GET", body=None):
    status, data = request(API + path, key, method, body)
    require(200 <= status < 300, f"fixture {method} {path}: HTTP {status}")
    return json.loads(data) if data else None


def index(routes, installed):
    require(
        "userCurrentPostKey" not in routes
        and all(
            r["id"] != "userCurrentPostKey"
            and (r["method"], r.get("path")) != ("POST", "/user/keys")
            for r in routes.values()
        ),
        "retired personal SSH key creation is still mapped",
    )
    require(
        Counter(r["method"] for r in routes.values()) == METHODS,
        "unexpected operation inventory",
    )
    require(
        len({r["id"] for r in routes.values()}) == len(routes), "duplicate operation ID"
    )
    expected = Counter((r["kind"], selector) for selector, r in routes.items())
    actual = Counter(
        (kind, option["value"])
        for kind, form in installed.items()
        for field in form["fields"]
        if field["name"] == "operation"
        for option in field["options"]
    )
    require(
        len(installed) == 35 and actual == expected,
        "installed selectors differ from source",
    )


def verify(results, routes, digest):
    expected = {(r["kind"], selector, r["id"]) for selector, r in routes.items()}
    actual = [(r["kind"], r["selector"], r["id"]) for r in results]
    require(len(actual) == len(set(actual)), "duplicate result")
    require(set(actual) == expected, "missing or unexpected operation")
    require(
        all(
            r["digest"] == digest
            and r["verdict"] == "pass"
            and all(
                r[field] for field in ("fixture", "expected", "observed", "service")
            )
            for r in results
        ),
        "failed, incomplete or stale results",
    )


def binary_digest(identifier):
    return bench.compose(
        "exec",
        "-T",
        "postgres",
        "psql",
        "-U",
        "wormation",
        "-Atc",
        "select encode(sha256(string_agg(data, ''::bytea order by number)), 'hex') "
        f"from binary_chunks where object_id='{UUID(identifier)}'",
    )


def check_policy(manifest):
    """Reject changes to the reviewed token, host, retry and transfer policy."""
    require(
        manifest["id"] == "forgejo"
        and manifest["protocol"] == "0.3.0"
        and manifest["hosts_from_credentials"]
        and not manifest.get("hosts")
        and not manifest.get("http_credential")
        and not manifest.get("tenant_hosts"),
        "expected the reviewed Forgejo connection policy",
    )
    (connection,) = manifest["credential_types"]
    (binding,) = manifest["credential_bindings"]
    require(
        connection["fields"]
        == [{"name": "token", "label": "Access token", "secret": True}]
        and connection["auth"]
        == {
            "kind": "header",
            "name": "Authorization",
            "value": "token",
            "prefix": "token ",
        }
        and connection["test_path"] == "/api/v1/user"
        and binding["required"]
        and binding["type"] == connection["id"]
        and set(binding["kinds"]) == set(manifest["kinds"]),
        "unexpected credential type or binding",
    )
    transfers = {
        "forgejo.repository": {"binary-download", "download-envelope"},
        "forgejo.downloads": {"binary-download", "download-envelope"},
        "forgejo.uploads": {
            "binary-upload",
            "binary-upload-form-data",
            "binary-upload-raw",
        },
    }
    require(
        set(manifest["execution"]) == set(manifest["kinds"]),
        "incomplete execution policy",
    )
    for kind, rule in manifest["execution"].items():
        grants = {g for g in rule["requires"] if not g.startswith("choices:")}
        require(
            not rule["automatic_retry"]
            and grants - {"expressions", "http", "dependent-choices", "batch"}
            == transfers.get(kind, set()),
            "unreviewed execution policy: " + kind,
        )


def check_grants(manifest, kinds, operations):
    expected = Counter(
        (kinds[kind], grant)
        for kind, rule in manifest["execution"].items()
        for grant in rule["requires"]
        if grant.startswith(("choices:", "binary-"))
    )
    actual = Counter((item["kind"], item["operation"]) for item in operations)
    require(actual == expected, "installed grants differ from the bundle")


class Suite:
    def __init__(self, source, bundle):
        data = bundle.read_bytes()
        package = json.loads(data)
        manifest = package["manifest"]
        self.digest = hashlib.sha256(data).hexdigest()
        component = hashlib.sha256(
            base64.b64decode(package["component"], validate=True)
        ).hexdigest()
        check_policy(manifest)
        self.routes = json.loads((source / "src/routes.json").read_bytes())
        self.service = api("/version")["version"]
        require(
            self.service.startswith("17.0.4")
            and api("/version", "legacy")["version"].startswith("15.0.2"),
            "wrong bench versions",
        )
        plugins = bench.call("PluginService/ListPlugins").get("plugins", [])
        plugin = next(
            (
                p
                for p in plugins
                if p["package"] == "forgejo" and p["version"] == manifest["version"]
            ),
            None,
        )
        if not plugin:
            plugin = bench.call(
                "PluginService/UploadPlugin",
                manifestJson=json.dumps(manifest),
                component=package["component"],
            )["plugin"]
        require(
            plugin["digest"] == component, "installed digest differs; use a fresh bench"
        )
        prefix = "tenantpkg.forgejo."
        self.kinds = {k.removeprefix(prefix).split("@")[0]: k for k in plugin["kinds"]}
        check_grants(manifest, self.kinds, plugin["operations"])
        self.plugin = bench.activate(plugin)
        descriptors = {
            d["type"]: json.loads(d["configSchemaJson"])
            for d in bench.call("FlowService/ListNodeTypes")["types"]
            if d["type"] in plugin["kinds"]
        }
        self.forms = {k: descriptors[v] for k, v in self.kinds.items()}
        index(self.routes, self.forms)
        for kind, form in self.forms.items():
            approved = {
                grant.removeprefix("choices:")
                for grant in manifest["execution"][kind]["requires"]
                if grant.startswith("choices:")
            }
            require(
                approved == form.get("lookups", {}).keys(),
                "missing or extra field grant: " + kind,
            )
        self.creds = {}
        saved = bench.call("CredentialService/ListCredentials").get("credentials", [])
        for key in (
            "work",
            "extra",
            "account",
            "manage",
            "legacy",
            "read",
            "reviewer",
            "flags",
            "peer",
        ):
            name = "Forgejo " + key
            found = next(
                (
                    c
                    for c in saved
                    if c["name"] == name
                    and c["type"] == plugin["credentialRequests"][0]["id"]
                ),
                None,
            )
            self.creds[key] = (
                found["id"]
                if found
                else bench.credential(
                    plugin,
                    "Forgejo",
                    name,
                    origin=f"https://{SERVICES.get(key, 'forgejo')}.bench.test",
                    token=(bench.STATE / ("fj-" + key)).read_text().strip(),
                )
            )
        self.results = {}
        self.output = bench.STATE / "forgejo-results.json"
        self.choices = []

    def pick(self, group, field, expected, **parents):
        """Check short-lived choices before their destructive cases run."""
        kind = "forgejo." + group
        route = self.forms[kind]["lookups"][field]
        target = route.get("target", field)
        if "when" in route:
            parents["operation"] = route["when"]["operation"][0]
        if "{repository}" in route["path"]:
            parents.update(owner="team", repository="tools")
        key = "manage" if group == "admin" else "account"
        if field == "pathComment":
            key = "reviewer"
        item = {"kind": kind, "field": field, "status": "failed", "count": 0}
        try:
            page = bench.choices(self.kinds[kind], target, self.creds[key], parents)
            choices = page.get("choices", [])
            matched = any(c["value"] == str(expected) and c["label"] for c in choices)
            if field == "pathComment":
                matched = choices == [
                    {
                        "label": "src/guide.md",
                        "value": str(expected),
                        "detail": str(expected),
                    }
                ]
            if not page.get("skipped") and matched:
                item.update(status="pass", count=len(choices))
        except RuntimeError:
            pass
        if item["status"] != "pass":
            print("Lookup failed:", kind, field)
        self.choices.append(item)
        (bench.STATE / "forgejo-fixture-choices.json").write_text(
            json.dumps({"digest": self.digest, "checks": self.choices})
        )

    def config(self, op, key, **options):
        route = self.routes[op]
        kind = route["kind"]
        fields = {f["name"] for f in self.forms[kind]["fields"]}
        config = {"operation": op, "credential": self.creds[key]}
        if "resource" in fields:
            config["resource"] = route["resource"]
        if "{repo}" in route["path"]:
            config.update(owner="team", repository="tools")
        if route.get("confirm"):
            config["confirm_" + op] = op
        if "payload" in options:
            config.update(payloadMode="json")
            config[route["jsonField"]] = json.dumps(options.pop("payload"))
        config.update(options)
        require(
            not set(config).difference(fields | {"credential"}),
            f"unknown field for {op}",
        )
        return self.kinds[kind], config

    def run(self, op, key="account", **options):
        status, rows, error = bench.run(*self.config(op, key, **options), limit=2000)
        require(status == "succeeded", safe_error(error))
        return rows

    def read(self, op, path, key="account", **options):
        return self.case(
            op,
            path,
            "Match direct read, row count and order",
            lambda: compare_read(self, op, key, path, options),
        )

    def write(self, op, path, check, expected, **options):
        return write(self, op, path, check, expected, **options)

    def case(self, op, fixture, expected, execute):
        require(op not in self.results, "duplicate case: " + op)
        route = self.routes[op]
        result = {
            "kind": route["kind"],
            "selector": op,
            "id": route["id"],
            "digest": self.digest,
            "service": self.service,
            "fixture": fixture,
            "expected": expected,
        }
        try:
            observation = execute()
            require(bool(observation), "missing observation")
            result.update(verdict="pass", observed=observation)
        except (ValueError, KeyError, IndexError, RuntimeError, TimeoutError) as e:
            reason = (
                str(e)
                if isinstance(e, ValueError) and type(e) is ValueError
                else type(e).__name__
            )
            result.update(verdict="fail", observed=reason)
            print(op, "FAILED:", reason)
        self.results[op] = result
        self.save()
        return result["verdict"] == "pass"

    def save(self):
        rows = [
            self.results.get(
                op,
                {
                    "kind": r["kind"],
                    "selector": op,
                    "id": r["id"],
                    "service": self.service,
                    "digest": self.digest,
                    "verdict": "missing",
                },
            )
            for op, r in self.routes.items()
        ]
        self.output.write_text(json.dumps(rows, indent=2) + "\n")
        return rows


def safe_error(error):
    for path in bench.STATE.glob("fj-*"):
        value = path.read_text().strip()
        if value and value in error:
            raise ValueError("credential leaked in error")
    return error[:300] or "node failed"


def actor(suite):
    for key in ("legacy", "extra"):
        host = SERVICES.get(key, "forgejo")
        for raw in (False, True):
            (row,) = suite.run("activitypubInstanceActor", key, useRawData=raw)
            if raw:
                require(row["status"] == 200, "wrong actor status")
                row = row["body"]
            require(
                row["id"] == f"https://{host}.bench.test/api/v1/activitypub/actor"
                and row["type"] == "Application",
                "wrong actor",
            )
    return "Both instance IDs matched in direct and raw output"


def check_stopwatch(before, actual, after):
    """The one running watch can tick between the two direct reads."""
    for row in (before, actual, after):
        require(
            type(row.get("seconds")) is int
            and row["seconds"] >= 0
            and isinstance(row.get("duration"), str)
            and bool(row["duration"]) == bool(row["seconds"]),
            "invalid stopwatch time",
        )
    require(
        before["seconds"] <= actual["seconds"] <= after["seconds"],
        "stopwatch outside direct readings",
    )
    elapsed = {"seconds": actual["seconds"], "duration": actual["duration"]}
    for reference in (before, after):
        require(actual == {**reference, **elapsed}, "stopwatch identity differs")
        if actual["seconds"] == reference["seconds"]:
            require(actual["duration"] == reference["duration"], "wrong duration")


def compare_read(suite, op, key, path, config):
    route = suite.routes[op]
    status, body = request(API + path, key)
    predicate = route["codec"] == "predicate"
    if (
        predicate
        and status == 404
        and op in {"orgIsMember", "orgIsPublicMember", "repoPullRequestIsMerged"}
    ):
        value = False
    else:
        require(status in route["status"], f"direct HTTP {status}")
        if predicate and status == 204:
            value = True
        elif route["codec"] == "download":
            (row,) = suite.run(op, key, **config)
            require(
                row["binary"]["size"] == len(body)
                and binary_digest(row["binary"]["id"])
                == hashlib.sha256(body).hexdigest(),
                "download mismatch",
            )
            return f"{len(body)} bytes, SHA-256 matched"
        elif route["codec"] in ("text", "logs"):
            value = body.decode()
        else:
            value = json.loads(body) if body else None
            if route["collection"] not in ("", "[]"):
                value = value[route["collection"]]
    if value is None and route["collection"] == "[]":
        value = []
    expected = value if isinstance(value, list) else [value]
    expected = [
        v if isinstance(v, dict) else {} if v is None else {"value": v}
        for v in expected
    ]
    rows = suite.run(op, key, **config)
    require(len(rows) == len(expected), "row count differs")
    if op == "userGetStopWatches":
        after = api(path, key)
        require(len(rows) == 1 and len(after) == 1, "expected one running stopwatch")
        check_stopwatch(expected[0], rows[0], after[0])
        return "HTTP 200, same stopwatch and elapsed time within direct readings"
    for actual, wanted in zip(rows, expected, strict=True):
        # Timestamps and counters may advance between the two reads.
        identity = set(wanted) & {
            "id",
            "name",
            "number",
            "sha",
            "login",
            "title",
            "value",
            "full_name",
            "version",
        }
        require(
            actual.keys() == wanted.keys()
            and all(actual[k] == wanted[k] for k in identity or wanted.keys()),
            "row content or order differs",
        )
    return f"HTTP {status}, {len(rows)} matching rows"


def reads(suite, fixtures):
    # These reads need the records created during the final write checks.
    deferred = {
        "repoGetCommitPullRequest",
        "issueGetLabels",
        "issueGetIssueReactions",
        "issueGetCommentReactions",
    }
    for op, r in suite.routes.items():
        if r["method"] != "GET" or op in suite.results or op in deferred:
            continue
        group = r["kind"].split(".")[1]
        key = "manage" if r["path"].startswith("/admin/") else "account"
        params = {
            "owner": "team",
            "repo": "tools",
            "org": "team",
            "username": "ada",
            "user": "ada",
            "collaborator": "ada",
            "target": "bea",
            "branch": "main",
            "ref": "main",
            "archive": "main.zip",
            "tag": "v1.0",
            "index": "3" if "/pulls/" in r["path"] else "1",
            "filepath": "README.md",
            "base": "main",
            "head": "feature/a",
            "basehead": "main...feature/a",
            "diffType": "diff",
            "pageName": "Home",
            "variablename": "CHECK",
            "type": "generic",
            "version": "1.0.0",
        }
        params.update(fixtures.get(group, {}))
        params.update(fixtures.get(op, {}))
        if any(k not in params for k in r["pathArgs"]):
            continue
        path = r["path"].format(
            **{k: quote(str(v), safe="/") for k, v in params.items()}
        )
        config = {f: str(params[k]) for k, f in r["pathFields"].items()}
        if op == "file":
            config["filePath"] = params["filepath"]
        if op == "pullRequest":
            config["number"] = str(params["index"])
        if op == "repoListReleaseAttachments":
            config["releaseId"] = str(params["id"])
        query = {
            "topicSearch": ("q", "design"),
            "userCheckQuota": ("subject", "size:repos:all"),
            "orgCheckQuota": ("subject", "size:repos:all"),
            "GetBlobs": ("shas", params.get("sha")),
            "repoSearch": ("q", "tools"),
        }.get(op)
        if query:
            name, value = query
            if not value:
                continue
            path += "?" + urlencode({name: value})
            config[r.get("queryFields", {}).get(name, name)] = value
        suite.read(op, path, key, **config)


def fixtures():
    repo = api(PROJECT)
    branch = api(PROJECT + "/branches/main")
    blob = api(PROJECT + "/contents/README.md")
    release = api(PROJECT + "/releases/latest")
    team = api("/orgs/team/teams")[0]
    return {
        "projects": {"id": repo["id"]},
        "teams": {"id": team["id"]},
        "commits": {"sha": branch["commit"]["id"]},
        "GetBlob": {"sha": blob["sha"]},
        "GetBlobs": {"sha": blob["sha"]},
        "repoListGitRefs": {"ref": "heads/main"},
        "releases": {"id": release["id"]},
        "repoListReleaseAttachments": {"id": release["id"]},
        "issueGetLabel": {"id": api(PROJECT + "/labels")[0]["id"]},
        "getLicenseTemplateInfo": {"name": "MIT"},
        "getGitignoreTemplateInfo": {"name": "Python"},
        "getLabelTemplateInfo": {"name": api("/label/templates")[0]},
        "discussion": {"id": api(PROJECT + "/issues/1/comments")[0]["id"]},
        "issueGetMilestone": {"id": api(PROJECT + "/milestones")[0]["id"]},
        "orgGetLabel": {"id": api("/orgs/team/labels")[0]["id"]},
        "packages": {"owner": "ada", "name": "manual"},
        "access": {"collaborator": "bea"},
        "people": {"target": "bea"},
        "userCurrentCheckFollowing": {"username": "bea"},
    }


def write(
    suite,
    op,
    path,
    check,
    expected,
    *,
    key="account",
    verify_key=None,
    wait=0,
    **options,
):
    """Run once and confirm the effect through a separate API request."""
    if "/flags" in path:
        key = verify_key = "flags"

    def execute():
        (row,) = suite.run(op, key, useRawData=True, **options)
        require(row["status"] in suite.routes[op]["status"], "wrong write status")
        if row["status"] == 204:
            require(row.get("body") is None, "unexpected response body")
        deadline = time.monotonic() + wait
        while True:
            status, data = request(
                API + path,
                verify_key or ("manage" if path.startswith("/admin/") else "account"),
            )
            if check is None:
                matched = status == 404
            else:
                matched = 200 <= status < 300 and check(
                    json.loads(data) if data else None
                )
            if matched:
                return f"HTTP {row['status']}; GET {status} confirmed {expected}"
            require(
                time.monotonic() < deadline,
                f"verification HTTP {status}: effect did not match",
            )
            time.sleep(0.25)

    return suite.case(op, path, expected, execute)


def prepare_cases(suite, values):
    import forgejo_actions

    for scope, root in (("User", "/user"), ("Repo", PROJECT), ("Org", "/orgs/team")):
        params = {"pathOrg": "team"} if scope == "Org" else {}
        path = root + "/actions/variables/CHECK"
        for action, value in (("create", "one"), ("update", "two")):
            if not write(
                suite,
                action + scope + "Variable",
                path,
                lambda v, target=value: v["data"] == target,
                "variable value " + value,
                pathVariablename="CHECK",
                payload={"value": value},
                **params,
            ):
                break
    write(
        suite, "userCurrentPutStar", "/user/starred/team/tools", lambda _: True, "star"
    )
    write(
        suite,
        "userCurrentPutFollow",
        "/user/following/bea",
        lambda _: True,
        "follow",
        pathUsername="bea",
    )
    suite.read("userListFollowers", "/users/bea/followers", pathUsername="bea")
    suite.read("userCurrentListFollowers", "/user/followers", "reviewer")
    write(
        suite,
        "repoAddCollaborator",
        PROJECT + "/collaborators/bea",
        lambda _: True,
        "collaborator",
        pathCollaborator="bea",
        payload={"permission": "write"},
    )
    write(
        suite,
        "repoCreateBranchProtection",
        PROJECT + "/branch_protections/main",
        lambda x: x["protected_file_patterns"] == "docs/**;*.lock",
        "file patterns",
        payload={
            "rule_name": "main",
            "enable_push": True,
            "protected_file_patterns": "docs/**;*.lock",
        },
    )
    values["repoGetBranchProtection"] = {"name": "main"}
    if write(
        suite,
        "repoCreateTagProtection",
        PROJECT + "/tag_protections",
        lambda x: any(t["name_pattern"] == "prod-*" for t in x),
        "tag protection",
        payload={"name_pattern": "prod-*", "whitelist_usernames": ["ada"]},
    ):
        values["protection"] = {"id": api(PROJECT + "/tag_protections")[0]["id"]}
        suite.pick("protection", "pathId", values["protection"]["id"])
    sha = values["commits"]["sha"]
    write(
        suite,
        "repoSetNote",
        PROJECT + "/git/notes/" + sha,
        lambda v: "Verified" in str(v),
        "commit note",
        pathSha=sha,
        payload={"message": "Verified"},
    )
    write(
        suite,
        "repoCreateStatus",
        PROJECT + "/statuses/" + sha,
        lambda x: x[0]["status"] == "success",
        "commit status",
        pathSha=sha,
        payload={"context": "bench", "state": "success", "description": "Passed"},
    )
    suite.read(
        "repoListStatusesByRef", PROJECT + "/commits/main/statuses", pathRef="main"
    )
    write(
        suite,
        "repoAddTopic",
        PROJECT + "/topics",
        lambda x: "design" in x["topics"],
        "topic",
        pathTopic="design",
    )
    write(
        suite,
        "createIssue",
        PROJECT + "/issues/4",
        lambda x: x["title"] == "Bench issue",
        "created issue",
        title="Bench issue",
    )
    write(
        suite,
        "issueCreateComment",
        PROJECT + "/issues/1/comments",
        lambda x: x[-1]["body"] == "Checked",
        "comment",
        number="1",
        message="Checked",
    )
    write(
        suite,
        "adminCreateOrg",
        "/orgs/lab",
        lambda x: x["username"] == "lab",
        "organization",
        key="manage",
        pathUsername="bea",
        payload={"username": "lab"},
    )
    write(
        suite,
        "adminCreateRepo",
        "/repos/bea/demo",
        lambda x: x["name"] == "demo",
        "repository",
        key="manage",
        pathUsername="bea",
        payload={"name": "demo", "auto_init": True},
    )
    for scope, root in (
        ("Repo", PROJECT),
        ("Org", "/orgs/team"),
        ("User", "/user"),
        ("Admin", "/admin"),
    ):
        key = "manage" if scope == "Admin" else "account"
        runner = api(
            root + "/actions/runners", key, "POST", {"name": "local-" + scope.lower()}
        )
        (bench.STATE / ("fj-runner-" + scope)).write_text(runner["token"])
        headers = {
            "X-Runner-UUID": runner["uuid"],
            "X-Runner-Token": runner["token"],
            "Connect-Protocol-Version": "1",
        }
        status, _ = request(
            "/api/actions/runner.v1.RunnerService/Declare",
            method="POST",
            body={"version": "bench", "labels": ["local-" + scope.lower()]},
            headers=headers,
        )
        require(status == 200, "runner declaration failed")
        if scope == "Repo":
            runner_headers = headers
        values["get" + scope + "Runner"] = {"runner_id": runner["id"]}
        if scope == "Admin":
            suite.pick("admin", "pathRunnerId", runner["id"])
        else:
            args = {"pathOrg": "team"} if scope == "Org" else {}
            suite.pick("runners", "runner" + scope, runner["id"], **args)
    workflow = b"name: Check\non: [workflow_dispatch]\njobs:\n  check:\n    runs-on: local-repo\n    steps:\n      - run: echo ok\n"
    api(
        PROJECT + "/contents/.forgejo/workflows/test.yml",
        "seed",
        "POST",
        {
            "content": base64.b64encode(workflow).decode(),
            "message": "Add disposable workflow",
        },
    )
    runs = PROJECT + "/actions/runs"
    if write(
        suite,
        "DispatchWorkflow",
        runs,
        lambda x: bool(x["workflow_runs"]),
        "workflow run",
        wait=10,
        pathWorkflowfilename="test.yml",
        payload={"ref": "main"},
    ):
        run = api(runs)["workflow_runs"][0]
        values["actions"] = {"run_id": run["id"]}
        jobs = api(runs + f"/{run['id']}/jobs")
        if isinstance(jobs, dict):
            jobs = jobs.get("jobs", [])
        if jobs:
            values["actions"]["job_id"] = jobs[0]["id"]
            suite.pick("actions", "lookupRun", run["id"])
            suite.pick("actions", "pathJobId", jobs[0]["id"], lookupRun=str(run["id"]))
            forgejo_actions.fixture(suite, runner_headers, run["id"], jobs[0]["id"])


def finish_cases(suite, values):
    import forgejo_actions

    for scope, root in (
        ("User", "/user"),
        ("Repo", PROJECT),
        ("Org", "/orgs/team"),
        ("Admin", "/admin"),
    ):
        params = {"pathOrg": "team"} if scope == "Org" else {}
        key = "manage" if scope == "Admin" else "account"
        runner = str(values["get" + scope + "Runner"]["runner_id"])
        write(
            suite,
            "delete" + scope + "Runner",
            root + "/actions/runners/" + runner,
            None,
            "runner removed",
            key=key,
            pathRunnerId=runner,
            **params,
        )
        if scope != "Admin":
            write(
                suite,
                "delete" + scope + "Variable",
                root + "/actions/variables/CHECK",
                None,
                "variable removed",
                pathVariablename="CHECK",
                **params,
            )
    if "actions" in values:
        run = str(values["actions"]["run_id"])
        path = PROJECT + "/actions/runs/" + run
        write(
            suite,
            "CancelActionRun",
            path,
            lambda x: x["status"] in ("cancelled", "canceled"),
            "cancelled run",
            pathRunId=run,
            wait=8,
        )
        forgejo_actions.discard(suite, run)
    write(
        suite, "userCurrentDeleteStar", "/user/starred/team/tools", None, "star removed"
    )
    write(
        suite,
        "userCurrentDeleteFollow",
        "/user/following/bea",
        None,
        "follow removed",
        pathUsername="bea",
    )
    write(
        suite,
        "repoDeleteCollaborator",
        PROJECT + "/collaborators/bea",
        None,
        "collaborator removed",
        pathCollaborator="bea",
    )
    write(
        suite,
        "repoDeleteTopic",
        PROJECT + "/topics",
        lambda x: "design" not in x["topics"],
        "topic removed",
        pathTopic="design",
    )
    write(
        suite,
        "repoUpdateTopics",
        PROJECT + "/topics",
        lambda x: x["topics"] == ["testing"],
        "topics replaced",
        payload={"topics": ["testing"]},
    )
    write(
        suite,
        "repoRemoveNote",
        PROJECT + "/git/notes/" + values["commits"]["sha"],
        None,
        "note removed",
        pathSha=values["commits"]["sha"],
    )
    branch = PROJECT + "/branch_protections/main"
    write(
        suite,
        "repoEditBranchProtection",
        branch,
        lambda x: x["required_approvals"] == 1,
        "one approval",
        pathName="main",
        payload={"required_approvals": 1},
    )
    write(
        suite,
        "repoDeleteBranchProtection",
        branch,
        None,
        "rule removed",
        pathName="main",
    )
    if "protection" in values:
        identifier = str(values["protection"]["id"])
        path = PROJECT + "/tag_protections/" + identifier
        write(
            suite,
            "repoEditTagProtection",
            path,
            lambda x: x["name_pattern"] == "qa-*",
            "tag pattern",
            pathId=identifier,
            payload={"name_pattern": "qa-*", "whitelist_usernames": ["ada"]},
        )
        write(
            suite,
            "repoDeleteTagProtection",
            path,
            None,
            "tag rule removed",
            pathId=identifier,
        )
    for name, prefix, root, extra in [
        ("label", "issue", PROJECT + "/labels", {}),
        ("label", "org", "/orgs/team/labels", {"pathOrg": "team"}),
        ("milestone", "issue", PROJECT + "/milestones", {}),
        ("release", "repo", PROJECT + "/releases", {}),
    ]:
        attr = "title" if name == "milestone" else "name"
        body = {attr: "Bench"}
        if name == "label":
            body["color"] = "#119944"
        if name == "release":
            body.update(tag_name="bench", target_commitish="main")
        if not write(
            suite,
            prefix + "Create" + name.title(),
            root,
            lambda x, k=attr: any(i[k] == "Bench" for i in x),
            name + " created",
            payload=body,
            **extra,
        ):
            continue
        identifier = str(next(i["id"] for i in api(root) if i[attr] == "Bench"))
        path = root + "/" + identifier
        write(
            suite,
            prefix + "Edit" + name.title(),
            path,
            lambda x, k=attr: x[k] == "Edited",
            name + " edited",
            pathId=identifier,
            payload={attr: "Edited"},
            **extra,
        )
        write(
            suite,
            prefix + "Delete" + name.title(),
            path,
            None,
            name + " deleted",
            pathId=identifier,
            **extra,
        )
    path = PROJECT + "/issues/1"
    for op, payload, field, expected in (
        ("issueEditIssue", {"title": "Edited"}, "title", "Edited"),
        (
            "issueEditIssueDeadline",
            {"due_date": "2030-01-01T00:00:00Z"},
            "due_date",
            "2030-01-01T23:59:59Z",
        ),
        ("lockIssue", {"reason": "resolved"}, "is_locked", True),
        ("unlockIssue", None, "is_locked", False),
    ):
        args = {"payload": payload} if payload is not None else {}
        write(
            suite,
            op,
            path,
            lambda x, k=field, target=expected: x[k] == target,
            field + " updated",
            pathIndex="1",
            **args,
        )
    label = values["issueGetLabel"]["id"]
    for op, args, present in [
        ("issueAddLabel", {"payload": {"labels": [label]}}, True),
        ("issueRemoveLabel", {"pathIdentifier": str(label)}, False),
        ("issueReplaceLabels", {"payload": {"labels": [label]}}, True),
        ("issueClearLabels", {}, False),
    ]:
        write(
            suite,
            op,
            path + "/labels",
            lambda x, target=present: any(i["id"] == label for i in x) == target,
            "label " + ("present" if present else "absent"),
            pathIndex="1",
            **args,
        )
        if op == "issueAddLabel":
            suite.read("issueGetLabels", path + "/labels", pathIndex="1")
    for target, root, params in [
        ("Issue", path, {"pathIndex": "1"}),
        (
            "Comment",
            PROJECT + "/issues/comments/" + str(values["discussion"]["id"]),
            {"pathId": str(values["discussion"]["id"])},
        ),
    ]:
        for action in ("Post", "Delete"):
            write(
                suite,
                "issue" + action + target + "Reaction",
                root + "/reactions",
                lambda x, target=action == "Post": (
                    any(i["content"] == "+1" for i in x or []) == target
                ),
                action + " reaction",
                payload={"content": "+1"},
                **params,
            )
            if action == "Post":
                suite.read(
                    "issueGet" + target + "Reactions", root + "/reactions", **params
                )
    for suffix in ("", "Deprecated"):
        comment = str(api(path + "/comments")[0]["id"])
        params = {"pathId": comment}
        if suffix:
            params["pathIndex"] = "1"
        root = PROJECT + "/issues/comments/" + comment
        write(
            suite,
            "issueEditComment" + suffix,
            root,
            lambda x: x["body"] == "Edited",
            "edited comment",
            payload={"body": "Edited"},
            **params,
        )
        write(
            suite,
            "issueDeleteComment" + suffix,
            root,
            None,
            "comment deleted",
            **params,
        )
    write(
        suite,
        "issueDelete",
        PROJECT + "/issues/4",
        None,
        "test issue deleted",
        pathIndex="4",
    )
    write(
        suite,
        "repoCreateBranch",
        PROJECT + "/branches/test",
        lambda x: x["name"] == "test",
        "branch",
        payload={"new_branch_name": "test", "old_branch_name": "main"},
    )
    write(
        suite,
        "repoUpdateBranch",
        PROJECT + "/branches/next",
        lambda x: x["name"] == "next",
        "renamed branch",
        pathBranch="test",
        payload={"name": "next"},
    )
    write(
        suite,
        "repoDeleteBranch",
        PROJECT + "/branches/next",
        None,
        "branch removed",
        pathBranch="next",
    )
    write(
        suite,
        "repoCreateTag",
        PROJECT + "/tags/test",
        lambda x: x["name"] == "test",
        "tag",
        payload={"tag_name": "test", "target": "main"},
    )
    write(
        suite,
        "repoDeleteTag",
        PROJECT + "/tags/test",
        None,
        "tag removed",
        pathTag="test",
    )
    for action, content in (
        ("Create", "VGVzdA=="),
        ("Update", "RWRpdA=="),
        ("Delete", None),
    ):
        file = PROJECT + "/contents/check.txt"
        body = {"message": action}
        if content:
            body["content"] = content
        if action != "Create":
            body["sha"] = api(file)["sha"]
        if not write(
            suite,
            "repo" + action + "File",
            file,
            (lambda x, target=content: x["content"].strip() == target)
            if content
            else None,
            action + " file",
            pathFilepath="check.txt",
            payload=body,
        ):
            break
    write(
        suite,
        "adminRenameUser",
        "/users/renamed",
        lambda x: x["login"] == "renamed",
        "renamed user",
        key="manage",
        pathUsername="temporary",
        payload={"new_username": "renamed"},
    )
    write(
        suite,
        "adminDeleteUser",
        "/users/renamed",
        None,
        "deleted user",
        key="manage",
        pathUsername="renamed",
    )


def main():
    import forgejo_cases as cases
    import forgejo_limits

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("bundle", type=Path)
    args = parser.parse_args()
    suite = Suite(args.source, args.bundle)
    (bench.STATE / "forgejo-fixture-choices.json").unlink(missing_ok=True)
    suite.case(
        "activitypubInstanceActor",
        "15.0.2 and 17.0.4",
        "Application actor",
        lambda: actor(suite),
    )
    suite.read("getSSHSigningKey", "/signing-key.ssh", "peer")
    values = fixtures()
    prepare_cases(suite, values)
    for group in (
        cases.quotas,
        cases.organizations,
        cases.repositories,
        cases.identities,
        cases.accounts,
        cases.discussions,
        cases.cleanup_cases,
        cases.remotes,
        cases.administration,
        cases.forks,
        cases.transfers,
        cases.reviews,
        cases.notifications,
    ):
        try:
            group(suite)
        except (
            ValueError,
            KeyError,
            IndexError,
            TypeError,
            TimeoutError,
            subprocess.CalledProcessError,
        ) as error:
            print(
                group.__name__,
                "fixture failed:",
                str(error) if type(error) is ValueError else type(error).__name__,
            )
    cases.attachments(suite, values)
    reads(suite, values)
    cases.packages(suite)
    finish_cases(suite, values)
    cases.merge(suite)
    print(forgejo_limits.run(suite, api, request, require, safe_error, binary_digest))
    results = suite.save()
    print(suite.digest, Counter(r["verdict"] for r in results))
    try:
        verify(results, suite.routes, suite.digest)
    except ValueError as exc:
        raise SystemExit(f"Operation coverage rejected: {exc}") from exc


if __name__ == "__main__":
    main()
