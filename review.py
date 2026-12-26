"""Launch the guided tasks on a disposable tenant with synthetic Forgejo data."""

import argparse
import hashlib
import json
import os
import socket
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from examples import BASE, connection_type, pins
from guided_cases import PROJECT, ROOT, TOKEN


class Fixture:
    def __init__(self):
        self.comments = 0
        self.created = 0

    def respond(self, method, url, headers, raw):
        if (
            headers["x-fixture-origin"] != "https://git.example.org"
            or headers["authorization"] != "token " + TOKEN
        ):
            return 401, {}
        parts = urlsplit(url)
        path = parts.path
        params = parse_qs(parts.query)
        if method == "POST":
            body = json.loads(raw)
            if path in {PROJECT + f"/issues/{i}/comments" for i in [3, 7, 8]}:
                self.comments += 1
                print("Simulated comments:", self.comments, flush=True)
                return 201, {"id": self.comments, "body": body["body"]}
            if path == PROJECT + "/issues":
                self.created += 1
                print("Simulated new issues:", self.created, flush=True)
                return 201, {
                    "number": 10 + self.created,
                    "title": body["title"],
                    "body": body.get("body", ""),
                    "html_url": f"{BASE}/team/tools/issues/{10 + self.created}",
                }
            return 404, {}
        if method != "GET":
            return 405, {}
        repo = {"owner": {"login": "team"}, "name": "tools", "full_name": "team/tools"}
        issues = [
            {
                "id": 100 + i,
                "number": i,
                "title": title,
                "state": "open",
                "labels": [{"name": label}],
            }
            for i, title, label in [
                (3, "Check the installation instructions", "Review"),
                (7, "Review the release notes", "Review"),
                (8, "Update the quick start", "Docs"),
            ]
            if not params.get("labels") or params["labels"] == [label]
        ]
        if params.get("state") == ["closed"] or params.get("type") == ["pulls"]:
            issues = []
        if path == PROJECT + "/raw/src/guide.md" and params.get("ref") != ["feature/a"]:
            return 404, {}
        if params.get("page", ["1"]) != ["1"]:
            if path == ROOT + "/repos/search":
                return 200, {"ok": True, "data": []}
            if path == PROJECT + "/actions/runs":
                return 200, {"workflow_runs": []}
            return 200, []
        routes = {
            ROOT + "/user": {"login": "reviewer"},
            ROOT + "/user/repos": [repo],
            ROOT + "/users/search": {"ok": True, "data": [repo["owner"]]},
            ROOT + "/users/team/repos": [repo],
            ROOT + "/repos/search": {"ok": True, "data": [repo]},
            PROJECT: repo,
            PROJECT + "/issues": issues,
            PROJECT + "/pulls": [{"number": 9, "title": "Fix the guide"}],
            PROJECT + "/pulls/9": {"number": 9, "title": "Fix the guide"},
            PROJECT + "/labels": [
                {"name": "Review", "id": 42},
                {"name": "Docs", "id": 43},
            ],
            PROJECT + "/releases": [{"id": 55, "tag_name": "v3.0"}],
            PROJECT + "/branches": [{"name": "feature/a"}, {"name": "main"}],
            PROJECT + "/actions/runs": {
                "workflow_runs": [
                    {
                        "title": title,
                        "status": status,
                        "html_url": f"{BASE}/team/tools/actions/runs/{run}",
                    }
                    for run, title, status in [
                        (12, "Build Linux", "failure"),
                        (11, "Run tests", "success"),
                    ]
                    if not params.get("status") or params["status"] == [status]
                ]
            },
            PROJECT + "/releases/latest": {
                "id": 55,
                "tag_name": "v3.0",
                "name": "Spring",
            },
            PROJECT + "/releases/55/assets": [
                {"id": 88, "name": "linux.zip"},
                {"id": 89, "name": "macos.zip"},
            ],
            PROJECT + "/raw/src/guide.md": b"Fixture guide\n",
        }
        return (200, routes[path]) if path in routes else (404, {})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--wormation", type=Path, default=Path("../../wormation"))
    parser.add_argument(
        "--check", action="store_true", help="Verify the review environment and exit"
    )
    args = parser.parse_args()
    if not args.check and not (sys.stdin.isatty() and sys.stdout.isatty()):
        parser.error("Use a private interactive terminal for the participant session.")
    root = args.wormation.resolve()
    sys.path.insert(0, str(root / "crates/plugin-host/fixtures"))
    import integration as api

    kinds = pins(args.bundle)
    fixture = Fixture()
    with api.tenant(fixture.respond) as call, tempfile.TemporaryDirectory() as cache:
        plugin = api.install(call, args.bundle)
        assert set(kinds.values()) == set(plugin["kinds"])
        print("Bundle SHA-256:", hashlib.sha256(args.bundle.read_bytes()).hexdigest())
        print("Component SHA-256:", plugin["digest"])
        connection = connection_type(plugin)
        call(
            "PluginService/SetPluginActivation",
            package=plugin["package"],
            version=plugin["version"],
            installation=plugin["installation"],
            enabled=True,
            approvedTypes=[connection],
            acknowledgeUnsigned=True,
            operations=[dict(op, approved=True) for op in plugin["operations"]],
        )
        account = call(
            "CredentialService/CreateCredential",
            name="Forgejo review",
            type=connection,
            fields={"origin": BASE, "token": TOKEN},
        )["credential"]["id"]
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        url = f"http://127.0.0.1:{port}"
        with subprocess.Popen(
            [
                "node",
                "--input-type=module",
                "-e",
                """import {createServer} from 'vite';
                const server = await createServer({
                    cacheDir: process.env.REVIEW_CACHE,
                    server: {host:'127.0.0.1', strictPort:true, port:Number(process.env.REVIEW_PORT)}
                });
                await server.listen();""",
            ],
            cwd=root / "admin-ui",
            env=dict(
                os.environ,
                WORMATION_API=call.url,
                REVIEW_CACHE=cache,
                REVIEW_PORT=str(port),
            ),
        ) as editor:
            try:

                def ready():
                    with urllib.request.urlopen(url, timeout=2) as page:
                        return b'id="app"' in page.read()

                api.cutover.ready(ready, editor)
                if args.check:
                    config = {
                        "credential": account,
                        "resource": "issues",
                        "operation": "issues",
                        "address": "combined",
                        "repo": "team/tools",
                    }

                    def read(**options):
                        result = api.run(
                            call,
                            kinds["forgejo.repository"],
                            {**config, **options},
                            [{}],
                        )
                        assert result["status"] == "succeeded"
                        return json.loads(result.get("itemsJson") or "[]")

                    assert [row["number"] for row in read()] == [3, 7, 8]
                    review = read(labels="Review")
                    assert [row["number"] for row in review] == [3, 7]
                    assert not read(state="closed", labels="Review")
                    runs = {"resource": "actions", "operation": "ListActionRuns"}
                    assert len(read(**runs)) == 2
                    assert [r["title"] for r in read(**runs, status="failure")] == [
                        "Build Linux"
                    ]
                    config.update(
                        operation="issueCreateComment",
                        number="{{ $json.number }}",
                        message="{{ $json.title }}",
                    )
                    del config["resource"]
                    result = api.run(
                        call,
                        kinds["forgejo.comments"],
                        config,
                        review,
                    )
                    assert result["status"] == "succeeded" and fixture.comments == 2
                    print("Review environment ready; closing test session")
                else:
                    print(
                        "Temporary editor:",
                        url,
                        "\nLocal sign-in:",
                        api.cutover.EMAIL,
                        api.cutover.PASSWORD,
                    )
                    print(
                        "Use the Forgejo review account at",
                        BASE,
                        "and repository team/tools.",
                    )
                    input(
                        "Press Enter after the review to delete the tenant and stop the editor. "
                    )
            finally:
                editor.terminate()


if __name__ == "__main__":
    main()
