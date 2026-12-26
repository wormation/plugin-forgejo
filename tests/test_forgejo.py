"""Offline gates for the real-service evidence. No network or Docker needed."""

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bench"))
import forgejo
from forgejo_checks import error_message, finalize
from forgejo_forms import combinations


class Coverage(unittest.TestCase):
    def setUp(self):
        self.routes = {
            "issues": {"kind": "forgejo.repository", "id": "issueListIssues"}
        }
        self.row = {
            "kind": "forgejo.repository",
            "selector": "issues",
            "id": "issueListIssues",
            "service": "17.0.4",
            "fixture": "two issues",
            "expected": "two rows",
            "observed": "HTTP 200, two rows",
            "verdict": "pass",
            "digest": "tested",
        }

    def test_requires_exact_set(self):
        forgejo.verify([self.row], self.routes, "tested")
        for rows in (
            [],
            [self.row, self.row],
            [dict(self.row, selector="issueListIssues")],
            [dict(self.row, kind="forgejo.issues")],
            [dict(self.row, id="issues")],
        ):
            with self.assertRaises(ValueError):
                forgejo.verify(rows, self.routes, "tested")

    def test_requires_passing_evidence_for_the_same_artifact(self):
        for field in (
            "fixture",
            "expected",
            "observed",
            "service",
            "digest",
            "verdict",
        ):
            with self.assertRaises(ValueError):
                forgejo.verify([{**self.row, field: ""}], self.routes, "tested")
        for verdict in ("fail", "skip", "missing"):
            with self.assertRaises(ValueError):
                forgejo.verify([dict(self.row, verdict=verdict)], self.routes, "tested")
        with self.assertRaises(ValueError):
            forgejo.verify([self.row], self.routes, "other")

    def test_review_comment_requires_the_reviewers_exact_choice(self):
        kind = "forgejo.reviews"
        route = {
            "path": "/repos/{owner}/{repository}/pulls/{pathIndex}/reviews/{pathId}/comments"
        }
        suite = SimpleNamespace(
            forms={kind: {"lookups": {"pathComment": route}}},
            kinds={kind: "installed"},
            creds={"reviewer": "reviewer-id"},
            choices=[],
            digest="tested",
        )
        choice = {"label": "src/guide.md", "value": "73", "detail": "73"}
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(forgejo.bench, "STATE", Path(directory)),
            patch.object(forgejo.bench, "choices") as lookup,
            patch("builtins.print") as report,
        ):
            for change in (
                {},
                {"value": "42"},
                {"label": "wrong"},
                {"body": "private"},
            ):
                lookup.return_value = {"choices": [{**choice, **change}]}
                forgejo.Suite.pick(
                    suite, "reviews", "pathComment", "73", pathIndex="3", pathId="42"
                )
                lookup.assert_called_with(
                    "installed",
                    "pathComment",
                    "reviewer-id",
                    {
                        "owner": "team",
                        "repository": "tools",
                        "pathIndex": "3",
                        "pathId": "42",
                    },
                )
                self.assertEqual(
                    suite.choices[-1]["status"], "failed" if change else "pass"
                )
            self.assertEqual(report.call_count, 3)

    def test_stopwatch_time_can_advance_between_direct_reads(self):
        before = {"issue_index": 1, "created": "start", "seconds": 0, "duration": ""}
        after = dict(before, seconds=5, duration="5 seconds")
        middle = dict(before, seconds=3, duration="3 seconds")
        for actual in before, middle, after:
            forgejo.check_stopwatch(before, actual, after)
        for actual in (
            dict(middle, issue_index=2),
            dict(middle, created="another start"),
            dict(middle, seconds=6),
            dict(middle, seconds=True),
            dict(middle, duration=""),
            dict(after, duration="4 seconds"),
        ):
            with self.assertRaises(ValueError):
                forgejo.check_stopwatch(before, actual, after)
        with self.assertRaises(ValueError):
            forgejo.check_stopwatch(middle, before, after)
        with self.assertRaises(ValueError):
            forgejo.check_stopwatch(before, middle, dict(after, issue_index=2))

    def test_inventory(self):
        methods = [
            method for method, count in forgejo.METHODS.items() for _ in range(count)
        ]
        routes = {
            str(i): {"kind": str(i % 35), "id": f"op{i}", "method": m}
            for i, m in enumerate(methods)
        }
        forms = {
            str(i): {
                "fields": [
                    {
                        "name": "operation",
                        "options": [
                            {"value": s}
                            for s, route in routes.items()
                            if route["kind"] == str(i)
                        ],
                    }
                ]
            }
            for i in range(35)
        }
        forgejo.index(routes, forms)
        self.assertEqual(len(routes), 454)
        post = next(k for k, route in routes.items() if route["method"] == "POST")
        for change in ({"id": "userCurrentPostKey"}, {"path": "/user/keys"}):
            with self.assertRaisesRegex(ValueError, "retired"):
                forgejo.index({**routes, post: {**routes[post], **change}}, forms)
        forms["0"]["fields"][0]["options"].pop()
        with self.assertRaises(ValueError):
            forgejo.index(routes, forms)
        routes["0"]["id"] = routes["1"]["id"]
        with self.assertRaisesRegex(ValueError, "duplicate"):
            forgejo.index(routes, forms)

    def test_errors_do_not_record_access_tokens(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            (path / "fj-work").write_text("private-test-value\n")
            with patch.object(forgejo.bench, "STATE", path):
                with self.assertRaisesRegex(ValueError, "^credential leaked in error$"):
                    forgejo.safe_error("bad token: private-test-value")
                self.assertEqual(forgejo.safe_error("HTTP 403"), "HTTP 403")
                message = "Forgejo HTTP 401. Reconnect the Forgejo account."
                self.assertEqual(error_message(401, "run detail: " + message), message)
                with self.assertRaisesRegex(ValueError, "missing recovery guidance"):
                    error_message(401, "HTTP 401")
                with self.assertRaisesRegex(ValueError, "credential leaked"):
                    error_message(401, message + " private-test-value")

    def test_final_scan_binds_browser_and_matrix_to_one_bundle(self):
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(forgejo.bench, "STATE", Path(directory)),
            patch("forgejo_checks.scan") as scan,
        ):
            root = Path(directory)
            bundle = root / "bundle"
            bundle.write_bytes(b"fixture")
            receipt = {"digest": hashlib.sha256(bundle.read_bytes()).hexdigest()}
            images = {}
            for name in ("forgejo-picker.png", "forgejo-run.png"):
                (root / name).write_bytes(name.encode())
                images[name] = hashlib.sha256(name.encode()).hexdigest()

            def save(name, value):
                (root / f"forgejo-{name}.json").write_text(json.dumps(value))

            ui = dict(receipt, wormation=forgejo.bench.VERSION)
            save("forms", ui)
            save(
                "ui",
                dict(
                    ui,
                    screenshots=images,
                    review_comment_lookups=2,
                    palette_read="pass",
                ),
            )
            save("checks", dict(receipt, checks={}))
            save("lookups", receipt)
            save("limits", [receipt])
            save("results", [receipt, {"digest": "different"}])
            with self.assertRaisesRegex(ValueError, "stale results"):
                finalize(bundle)
            save("results", [receipt])
            (root / "fj-work").write_text("private-test-value")
            save("forms", dict(ui, extra="private-test-value"))
            with self.assertRaisesRegex(ValueError, "credential leaked"):
                finalize(bundle)
            save("forms", ui)
            scan.assert_not_called()
            finalize(bundle)
            scan.assert_called_once()
            report = json.loads((root / "forgejo-checks.json").read_bytes())
            self.assertEqual(report["ui"]["screenshots"], images)
            (root / "forgejo-picker.png").write_bytes(b"other")
            with self.assertRaisesRegex(ValueError, "screenshot changed"):
                finalize(bundle)

    def test_form_modes_only_apply_to_their_operations(self):
        fields = [{"name": "operation"}]
        for mode, values in (
            ("address", ["combined", "separate"]),
            ("payloadMode", ["fields", "json"]),
            ("uploadMode", ["raw", "form", "url"]),
        ):
            fields.append(
                {
                    "name": mode,
                    "options": [{"value": v} for v in values],
                    "showIf": {"operation": ["upload"]},
                }
            )
        fields.append(
            {
                "name": "externalUrl",
                "description": "External attachment",
                "showIf": {"operation": ["upload"], "uploadMode": ["url"]},
            }
        )
        suite = SimpleNamespace(
            routes={op: {"kind": "test"} for op in ("read", "upload")},
            forms={"test": {"fields": fields}},
            creds={"work": "fixture"},
        )
        read, *uploads = combinations(suite)
        self.assertEqual(read[2], {"operation": ""})
        self.assertEqual(len(uploads), 12)
        self.assertEqual(sum("externalUrl" in f for _, _, f in uploads), 4)
        for _, config, visible in uploads:
            self.assertEqual(config["uploadMode"] == "url", "externalUrl" in visible)

    def test_exact_grants_before_activation(self):
        manifest = {
            "execution": {
                "repo": {"requires": ["http", "choices:number", "binary-download"]}
            }
        }
        kinds = {"repo": "pinned"}
        operations = [
            {"kind": "pinned", "operation": op}
            for op in ("choices:number", "binary-download")
        ]
        forgejo.check_grants(manifest, kinds, operations)
        for invalid in (
            operations[1:],
            operations * 2,
            [*operations, {"kind": "pinned", "operation": "choices:other"}],
            [dict(item, kind="different") for item in operations],
        ):
            with self.assertRaisesRegex(ValueError, "installed grants"):
                forgejo.check_grants(manifest, kinds, invalid)

    def test_compare_read_checks_identity_and_order(self):
        class Fake:
            def __init__(self):
                self.routes = {
                    "issues": {"codec": "json", "status": [200], "collection": "[]"}
                }

            def run(self, *args, **kwargs):
                return [{"id": 8, "number": 2}, {"id": 7, "number": 1}]

        payload = b'[{"id":7,"number":1},{"id":8,"number":2}]'
        with (
            patch.object(forgejo, "request", return_value=(200, payload)),
            self.assertRaisesRegex(ValueError, "order differs"),
        ):
            forgejo.compare_read(Fake(), "issues", "work", "/issues", {})

    def test_paginated_output_respects_requested_limit(self):
        requests = []

        def fake_call(method, **args):
            if method == "RunService/StartRun":
                return {"runId": "run"}
            if method == "RunService/WatchRun":
                return {}
            if method == "RunService/GetRun":
                return {"state": {"run": {"status": "succeeded"}}}
            self.assertEqual(method, "RunService/GetNodeData")
            requests.append((args["offset"], args["limit"]))
            return {
                "itemsJson": "[1,2]" if args["offset"] == 0 else "[3]",
                "total": "4",
            }

        with patch.object(forgejo.bench, "call", side_effect=fake_call):
            status, rows, _ = forgejo.bench.execute({"id": "flow"}, limit=3)
        self.assertEqual((status, rows), ("succeeded", [1, 2, 3]))
        self.assertEqual(requests, [(0, 3), (2, 1)])


if __name__ == "__main__":
    unittest.main()
