"""Compare checked-in artifacts with Swagger without importing either generator."""

import hashlib
import json
import os
import re
import tomllib
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).parent
SNAPSHOT = ROOT / "swagger.v1.json"
GUIDED = {
    "issues": "issueListIssues",
    "createIssue": "issueCreateIssue",
    "pullRequests": "repoListPullRequests",
    "pullRequest": "repoGetPullRequest",
    "repository": "repoGet",
    "file": "repoGetRawFile",
    **{
        key: key
        for key in (
            "issueCreateComment",
            "userCurrentListRepos",
            "repoSearch",
            "ListActionRuns",
            "repoGetLatestRelease",
            "repoListReleaseAttachments",
            "userGetCurrent",
        )
    },
}


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return obj


def read(name):
    return json.loads((ROOT / name).read_bytes(), object_pairs_hook=unique)


class Contract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = read("swagger.v1.json")
        cls.source = {
            (method.upper(), path): operation
            for path, methods in cls.spec["paths"].items()
            for method, operation in methods.items()
        }
        cls.rows = [
            json.loads(line, object_pairs_hook=unique)
            for line in (ROOT / "operations.jsonl").read_text().splitlines()
        ]
        cls.routes = read("src/routes.json")

    def test_inventory(self):
        self.assertEqual(
            hashlib.sha256(SNAPSHOT.read_bytes()).hexdigest(),
            "d8223d2e7ab7d69c7963139309e262d5d1ffbf00eeba45b426b410c14ab19c98",
        )
        self.assertEqual(len(self.source), 512)
        self.assertCountEqual(
            ((r["method"], r["path"]) for r in self.rows), self.source.keys()
        )
        self.assertEqual(len({r["id"] for r in self.rows}), 512)
        self.assertEqual(
            Counter(r["method"] for r in self.rows),
            {"GET": 263, "POST": 104, "PATCH": 29, "PUT": 30, "DELETE": 86},
        )
        self.assertEqual(
            Counter(p["in"] for r in self.rows for p in r["parameters"]),
            {"path": 960, "query": 386, "body": 126, "formData": 4},
        )
        self.assertEqual(sum(r["collection"] == "[]" for r in self.rows), 141)
        self.assertEqual(
            Counter(tuple(sorted(r["paging"])) for r in self.rows if r["paging"]),
            {("limit", "page"): 104, ("page", "per_page"): 1, ("page",): 1},
        )
        for row in self.rows:
            op = self.source[row["method"], row["path"]]
            self.assertEqual(row["tag"], op["tags"][0])
            self.assertEqual(row["deprecated"], op.get("deprecated", False))
            self.assertEqual(row["id"], op["operationId"])
            self.assertEqual(row["parameters"], op.get("parameters", []))
            self.assertCountEqual(
                row["success"].keys(),
                [code for code in op["responses"] if 200 <= int(code) < 300],
            )

    def test_declared_lookups(self):
        manifest = tomllib.loads((ROOT / "manifest.toml").read_text())
        for kind, policy in manifest["execution"].items():
            schema = read("src/" + kind.split(".")[1] + ".json")
            fields = {f["name"] for f in schema["fields"]}
            routes = schema.get("lookups", {})
            expected = fields & {
                "owner",
                "repository",
                "repo",
                "labels",
                "labelId",
                "releaseId",
                "ref",
                "pathBranch",
            }
            self.assertEqual(routes.keys(), expected)
            self.assertCountEqual(
                [r for r in policy["requires"] if r.startswith("choices:")],
                ["choices:" + key for key in expected],
            )
            for route in routes.values():
                self.assertTrue(route["path"].startswith("/api/v1/"))
                path = route["path"][7:].replace("{repository}", "{repo}")
                path = path.replace("/users/{owner}/", "/users/{username}/")
                params = self.source["GET", path]["parameters"]
                query = {p["name"] for p in params if p["in"] == "query"}
                self.assertEqual(route["page"], {"param": "page", "size": "limit"})
                self.assertTrue({"page", "limit"} <= query)
                if "search" in route:
                    self.assertIn(route["search"], query)

    def test_reachable_choices(self):
        manifest = tomllib.loads((ROOT / "manifest.toml").read_text())
        self.assertTrue(manifest["hosts_from_credentials"])
        self.assertFalse(manifest.get("tenant_hosts", False))
        self.assertEqual(manifest["hosts"], [])
        self.assertFalse(manifest.get("http_credential", False))
        (connection,) = manifest["credential_types"]
        self.assertEqual(connection["id"], "connection")
        self.assertTrue(connection["expose"])
        self.assertTrue(connection["service_url"]["path"])
        self.assertEqual(connection["test_path"], "/api/v1/user")
        self.assertEqual(
            connection["auth"],
            {
                "kind": "header",
                "name": "Authorization",
                "value": "token",
                "prefix": "token ",
            },
        )
        (token,) = connection["fields"]
        self.assertEqual(token["name"], "token")
        self.assertTrue(token["secret"])
        (binding,) = manifest["credential_bindings"]
        self.assertTrue(binding["required"])
        self.assertEqual(binding["type"], "connection")
        self.assertCountEqual(binding["kinds"], manifest["kinds"])
        self.assertCountEqual(manifest["kinds"], manifest["execution"].keys())
        self.assertEqual(
            {p.stem for p in (ROOT / "src").glob("*.json") if p.stem != "routes"},
            {k.removeprefix("forgejo.") for k in manifest["kinds"]},
        )
        choices = []
        self.assertLessEqual(len(manifest["kinds"]), 64)
        for kind in manifest["kinds"]:
            filename = "src/" + kind.removeprefix("forgejo.") + ".json"
            self.assertLessEqual((ROOT / filename).stat().st_size, 32768)
            schema = read(filename)
            fields = {f["name"]: f for f in schema["fields"]}
            self.assertEqual(len(fields), len(schema["fields"]))
            policy = manifest["execution"][kind]
            self.assertFalse(policy["automatic_retry"])
            self.assertNotIn("protectedHttp", schema)
            self.assertFalse(any("lookup" in field for field in fields.values()))
            self.assertFalse(
                any(
                    req.startswith(("lookup:", "protected-"))
                    for req in policy["requires"]
                )
            )
            self.assertNotIn("baseUrl", fields)
            self.assertNotIn("credential", fields)
            self.assertNotIn("forgeCredential", schema)
            self.assertNotIn("requiredHttpCredential", schema)
            self.assertFalse(
                {
                    "required-http-credential",
                    "forgejo-api",
                    "http-alternative",
                }.intersection(policy["requires"])
            )
            selector = fields["operation"]
            names = [
                (tuple(o.get("parents", [])), o["label"]) for o in selector["options"]
            ]
            self.assertEqual(len(names), len(set(names)), kind)
            self.assertTrue(selector["searchable"])
            self.assertFalse(selector["runtimeExpression"])
            if "resource" in fields:
                self.assertIn("dependent-choices", policy["requires"])
                self.assertEqual(selector["dependsOn"], "resource")
                self.assertCountEqual(
                    [o["value"] for o in fields["resource"]["options"]],
                    {self.routes[o["value"]]["resource"] for o in selector["options"]},
                )
            for option in selector["options"]:
                choice = option["value"]
                choices.append(choice)
                route = self.routes[choice]
                self.assertEqual(route["kind"], kind)
                if "resource" in fields:
                    self.assertEqual(option["parents"], [route["resource"]])
                if selector.get("default") == choice:
                    self.assertEqual(route["method"], "GET")
                op = self.source[route["method"], route["path"]]
                self.assertEqual(route["id"], op["operationId"])
                self.assertEqual(route["id"], GUIDED.get(choice, choice))
                if choice not in GUIDED:
                    for field in [
                        *route["pathFields"].values(),
                        *route.get("bodyFields", {}).values(),
                        *route["queryFields"].values(),
                    ]:
                        self.assertIn(choice, fields[field]["showIf"]["operation"])
                    if (
                        route["method"] != "GET"
                        or op.get("deprecated")
                        or op["tags"][0] == "admin"
                    ):
                        self.assertTrue(route["confirm"])
                        self.assertEqual(
                            fields["confirm_" + choice]["options"][0]["value"], choice
                        )
                self.assertCountEqual(
                    route["status"],
                    [int(k) for k in op["responses"] if k.startswith("2")],
                )
                self.assertEqual(
                    route["query"],
                    {
                        p["name"]: {
                            k: v
                            for k, v in p.items()
                            if k not in {"description", "name", "in"}
                        }
                        for p in op.get("parameters", [])
                        if p["in"] == "query"
                    },
                )
                self.assertEqual(
                    "useRawData" in fields
                    and choice
                    in fields["useRawData"]
                    .get("showIf", {})
                    .get("operation", [choice]),
                    route["codec"] != "download",
                )
        self.assertTrue(set(GUIDED) <= set(choices))
        self.assertCountEqual(
            [row["id"] for row in self.rows if "blocked" in row]
            + [r["id"] for r in self.routes.values()],
            [op["operationId"] for op in self.source.values()],
        )
        self.assertCountEqual(choices, self.routes.keys())
        self.assertCountEqual(choices, [r["choice"] for r in self.rows if "kind" in r])
        if os.environ.get("REQUIRE_FULL_CATALOG") == "1":
            self.assertEqual(len(choices), 455)
            self.assertCountEqual(
                [(r["method"], r["path"]) for r in self.routes.values()]
                + [(r["method"], r["path"]) for r in self.rows if "blocked" in r],
                self.source.keys(),
            )

    def test_token_only_catalog(self):
        blocked = {r["id"] for r in self.rows if "blocked" in r}
        self.assertEqual(len(blocked), 57)
        self.assertTrue(
            {
                "userCreateToken",
                "userDeleteAccessToken",
                "userGetTokens",
                "getActionsRun",
                "registerRepoRunner",
                "userCreateOAuth2Application",
                "updateRepoSecret",
                "activitypubPersonInbox",
            }
            <= blocked
        )
        self.assertIn("adminDeleteUserAccessToken", self.routes)
        self.assertTrue(blocked.isdisjoint(self.routes))

    def test_docs_and_unavailable_operations(self):
        index = (ROOT / "OPERATIONS.md").read_text()
        sections = re.split(r"^## (\w+)\n", index, flags=re.MULTILINE)
        self.assertCountEqual(sections[1::2], [r["id"] for r in self.rows])
        content = dict(zip(sections[1::2], sections[2::2], strict=True))
        for row in self.rows:
            doc = content[row["id"]]
            self.assertIn(f"`{row['method']} {row['path']}`", doc)
            self.assertIn(row["permission"], doc)
            if row["deprecated"]:
                self.assertIn(row["replacement"], doc)
            if "blocked" in row:
                self.assertNotIn("kind", row)
                self.assertIn("Unavailable: " + row["blocked"], doc)
            else:
                self.assertIn(row["kind"], doc)
                self.assertIn(row["label"], doc)

    def test_smoke_examples_differ_from_generator_only_by_the_local_digest(self):
        from unittest.mock import patch

        from examples import examples

        fixture = read("smoke.json")
        kinds = {
            node["type"]
            for flow in fixture["flows"]
            for node in flow["definition"]["nodes"]
            if node["type"].startswith("tenantpkg.")
        }
        digests = {kind.split(":")[-1] for kind in kinds}
        self.assertEqual(len(digests), 1)
        digest = digests.pop()
        self.assertRegex(digest, "^[0-9a-f]{64}$")
        pins = {
            kind: f"tenantpkg.forgejo.{kind}@2.0.0:{digest}"
            for kind in ["forgejo.repository", "forgejo.comments"]
        }
        connection = fixture["flows"][0]["credentials"][0]["type"]
        self.assertRegex(connection, "^plugin:[0-9a-f]{64}$")
        with patch("examples.pins", return_value=pins):
            self.assertEqual(fixture, examples(None, connection))


if __name__ == "__main__":
    unittest.main()
