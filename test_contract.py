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

    def test_reachable_choices(self):
        manifest = tomllib.loads((ROOT / "manifest.toml").read_text())
        self.assertCountEqual(manifest["kinds"], manifest["execution"].keys())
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
            if "protectedHttp" in schema:
                profile = schema["protectedHttp"]
                self.assertEqual(fields, {})
                scoped = isinstance(profile, list)
                self.assertEqual("protected-forgejo-v2" in policy["requires"], scoped)
                for action in profile if scoped else [profile]:
                    if action.startswith(("declare", "enroll")) or action in (
                        "verifyToken",
                        "verifyOAuthClient",
                    ):
                        self.assertIn("protected-consume", policy["requires"])
                        self.assertNotIn(action, self.routes)
                        continue
                    route = self.routes[action]
                    self.assertEqual(route["kind"], kind)
                    override = action in (
                        "activitypubInstanceActorOutbox",
                        "activitypubRepositoryOutbox",
                    )
                    if override:
                        self.assertEqual(route["method"], "GET")
                    if action.startswith("activitypub"):
                        self.assertIn("protected-forgejo-sign", policy["requires"])
                    self.assertEqual(
                        self.source[
                            "POST" if override else route["method"], route["path"]
                        ]["operationId"],
                        action,
                    )
                    expected = (
                        "protected-capture"
                        if (
                            "RegistrationToken" in action
                            or action == "getVerificationToken"
                            or action.endswith("OAuth2Application")
                            or action.startswith("register")
                            or action
                            in ("userCreateToken", "adminCreateUserAccessToken")
                        )
                        else "protected-read"
                        if route["method"] == "GET"
                        else "protected-forgejo-sign"
                        if action.startswith("activitypub")
                        else "protected-input"
                    )
                    self.assertIn(expected, policy["requires"])
                    if action == "userVerifyGPGKey":
                        self.assertIn("protected-consume", policy["requires"])
                    choices.append(action)
                continue
            self.assertEqual(schema["forgeCredential"], "forgejoApi")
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
            self.assertEqual(
                len(choices),
                len(self.source),
                "Incomplete Forgejo catalog: release blocked",
            )
            overrides = {
                "activitypubInstanceActorOutbox",
                "activitypubRepositoryOutbox",
            }
            self.assertEqual(
                {row["id"] for row in self.rows if row.get("methodOverride") == "GET"},
                overrides,
            )
            self.assertCountEqual(
                (
                    ("POST" if r["id"] in overrides else r["method"], r["path"])
                    for r in self.routes.values()
                ),
                self.source.keys(),
            )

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
            kind: f"tenantpkg.forgejo.{kind}@1.0.0:{digest}"
            for kind in ["forgejo.repository", "forgejo.comments"]
        }
        with patch("examples.pins", return_value=pins):
            self.assertEqual(fixture, examples(None))


if __name__ == "__main__":
    unittest.main()
