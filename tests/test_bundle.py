#!/usr/bin/env python3
"""Offline tests for the Go Package Watch n8n workflow, GitHub Action runner and bundle."""
from __future__ import annotations

import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORKFLOW_PATH = ROOT / "workflows" / "go-package-search-watch.json"
ACTOR_URL = "https://apify.com/benthepythondev/go-package-search-scraper"
RUNNER_PATH = ROOT / "scripts" / "run_go_package_search_watch.py"
REAL_ROWS = json.loads((ROOT / "examples" / "real-run.json").read_text(encoding="utf-8"))
DEFAULT_WATCH_KEY = "query:http|limit:25|kw:|ex:|lic:|minimp:0"
PROHIBITED = (
    "github.io",
    "stripe.com",
    "gumroad.com",
    "rapidapi.com",
    "api.market",
    "mcpize",
    "paypal.com",
    "lemonsqueezy",
    "apify_api_",
)


def load_runner():
    spec = importlib.util.spec_from_file_location("run_go_package_search_watch", RUNNER_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


def row_for(rows, import_path):
    for row in rows:
        if row.get("import_path") == import_path:
            return row
        package = str(row.get("package") or "")
        if "(" + import_path + ")" in package:
            return row
    raise AssertionError(f"missing row for {import_path}")


class WorkflowBundleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = json.loads(WORKFLOW_PATH.read_text(encoding="utf-8"))
        cls.nodes = {node["name"]: node for node in cls.workflow["nodes"]}
        cls.runner = load_runner()

    def test_workflow_shape(self):
        self.assertEqual(self.workflow["name"], "Watch Go packages with Slack and Google Sheets")
        self.assertFalse(self.workflow["active"])
        self.assertEqual(self.workflow["settings"]["executionOrder"], "v1")
        self.assertEqual(self.workflow["versionId"], "go-package-search-watch-v1")
        expected = {
            "Daily schedule",
            "Set watch settings",
            "Run Go Package Search Scraper",
            "Compare package snapshot",
            "Send Slack digest",
            "Split package rows",
            "Append to Google Sheets",
        }
        self.assertTrue(expected.issubset(self.nodes))
        self.assertEqual(self.workflow["connections"]["Daily schedule"]["main"][0][0]["node"], "Set watch settings")
        self.assertEqual(self.workflow["connections"]["Set watch settings"]["main"][0][0]["node"], "Run Go Package Search Scraper")
        self.assertEqual(self.workflow["connections"]["Run Go Package Search Scraper"]["main"][0][0]["node"], "Compare package snapshot")
        targets = [row["node"] for row in self.workflow["connections"]["Compare package snapshot"]["main"][0]]
        self.assertEqual(targets, ["Send Slack digest", "Split package rows"])
        self.assertEqual(self.workflow["connections"]["Split package rows"]["main"][0][0]["node"], "Append to Google Sheets")

    def test_notes_and_no_embedded_credentials(self):
        notes = [node for node in self.workflow["nodes"] if node["type"] == "n8n-nodes-base.stickyNote"]
        self.assertGreaterEqual(len(notes), 5)
        all_text = json.dumps(self.workflow)
        self.assertIn(ACTOR_URL, all_text)
        self.assertNotIn('"credentials"', all_text)
        self.assertNotIn("apify_api_", all_text)
        self.assertIn("Authorization: Bearer YOUR_APIFY_TOKEN", all_text)
        self.assertIn("goPackageSearchSeen", all_text)
        self.assertIn("pkg.go.dev", all_text)
        self.assertIn("minImports", all_text)
        self.assertIn("licenseFilter", all_text)
        self.assertIn("$0.00005", all_text)
        self.assertIn("$0.0015", all_text)
        self.assertIn("1 to 1000", all_text)
        for node in self.workflow["nodes"]:
            self.assertIn("position", node)
            self.assertIn("typeVersion", node)

    def test_set_node_matches_defaults(self):
        assignments = {
            row["name"]: row
            for row in self.nodes["Set watch settings"]["parameters"]["assignments"]["assignments"]
        }
        expected = {
            "query": "string",
            "maxResults": "number",
            "keywordFilter": "string",
            "excludeKeyword": "string",
            "licenseFilter": "string",
            "minImports": "number",
            "slackWebhookUrl": "string",
        }
        for name, value_type in expected.items():
            self.assertIn(name, assignments)
            self.assertEqual(assignments[name]["type"], value_type)
        self.assertEqual(assignments["query"]["value"], "http")
        self.assertEqual(assignments["maxResults"]["value"], 25)
        self.assertEqual(assignments["keywordFilter"]["value"], "")
        self.assertEqual(assignments["excludeKeyword"]["value"], "")
        self.assertEqual(assignments["licenseFilter"]["value"], "")
        self.assertEqual(assignments["minImports"]["value"], 0)
        self.assertIn("REPLACE/WITH/YOUR/WEBHOOK", assignments["slackWebhookUrl"]["value"])

    def test_http_node_maps_inputs_to_actor(self):
        params = self.nodes["Run Go Package Search Scraper"]["parameters"]
        self.assertEqual(
            params["url"],
            "https://api.apify.com/v2/acts/benthepythondev~go-package-search-scraper/run-sync-get-dataset-items",
        )
        self.assertEqual(params["method"], "POST")
        self.assertEqual(params["authentication"], "genericCredentialType")
        self.assertEqual(params["genericAuthType"], "httpHeaderAuth")
        self.assertEqual(params["options"]["timeout"], 300000)
        body = params["body"]
        self.assertTrue(body.startswith("={{ JSON.stringify({ query:"))
        self.assertIn("$json.query", body)
        self.assertIn("$json.maxResults", body)
        self.assertIn("1000", body)

    def test_http_body_expression(self):
        body = self.nodes["Run Go Package Search Scraper"]["parameters"]["body"]
        expression = body[3:-2]
        cases = [
            ({"query": "jwt", "maxResults": 10}, {"query": "jwt", "maxResults": 10}),
            ({"query": "", "maxResults": 25}, {"query": "http", "maxResults": 25}),
            ({"query": "  jwt  ", "maxResults": 0}, {"query": "jwt", "maxResults": 25}),
            ({"query": "  jwt  ", "maxResults": 5000}, {"query": "jwt", "maxResults": 1000}),
            ({"query": "bad", "maxResults": "bad"}, {"query": "bad", "maxResults": 25}),
            ({"maxResults": -3}, {"query": "http", "maxResults": 25}),
            ({"query": "http"}, {"query": "http", "maxResults": 25}),
            ({}, {"query": "http", "maxResults": 25}),
            ({"query": "github.com/golang-jwt/jwt/v5", "maxResults": "25"}, {"query": "github.com/golang-jwt/jwt/v5", "maxResults": 25}),
        ]
        script = (
            "const expr = process.argv[1];"
            "const cases = JSON.parse(process.argv[2]);"
            "const fn = new Function('$json', 'return (' + expr + ')');"
            "console.log(JSON.stringify(cases.map((c) => JSON.parse(fn(c[0])))));"
        )
        proc = subprocess.run(
            ["node", "-e", script, expression, json.dumps(cases)],
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        self.assertEqual(json.loads(proc.stdout), [case[1] for case in cases])

    def test_code_node_harness(self):
        proc = subprocess.run(
            ["node", str(ROOT / "tests" / "workflow_code_harness.mjs")],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        self.assertIn("all checks passed", proc.stdout)

    def test_runner_build_input(self):
        self.assertEqual(self.runner.build_input(), {"query": "http", "maxResults": 25})
        self.assertEqual(self.runner.build_input(query="jwt", max_results=5), {"query": "jwt", "maxResults": 5})
        self.assertEqual(self.runner.build_input(query="  jwt  ", max_results="1000"), {"query": "jwt", "maxResults": 1000})
        self.assertEqual(self.runner.build_input(query="", max_results=10), {"query": "http", "maxResults": 10})
        for value in (0, 1001, -1, True, "abc"):
            with self.assertRaises(ValueError, msg=str(value)):
                self.runner.build_input(max_results=value)
        with self.assertRaises(ValueError):
            self.runner.build_input(query="x" * 201)

    def test_runner_filters_and_watch_key(self):
        payload = self.runner.build_input(query="jwt", max_results=25)
        filters = self.runner.build_filters(
            keyword_filter="JWT, oauth, jwt",
            exclude_keyword="fiber, draft",
            license_filter="MIT, BSD",
            min_imports="200",
        )
        self.assertEqual(filters, {
            "keyword_filter": "JWT, oauth",
            "exclude_keyword": "fiber, draft",
            "license_filter": "MIT, BSD",
            "min_imports": 200,
        })
        key = self.runner.watch_key(payload, filters)
        self.assertEqual(key, "query:jwt|limit:25|kw:jwt,oauth|ex:draft,fiber|lic:bsd,mit|minimp:200")
        reordered = self.runner.build_filters(
            keyword_filter="oauth; JWT",
            exclude_keyword="draft\nfiber",
            license_filter="bsd; mit",
            min_imports=200,
        )
        self.assertEqual(self.runner.watch_key(payload, reordered), key)
        self.assertNotEqual(self.runner.watch_key(self.runner.build_input(query="jwt", max_results=10), filters), key)
        self.assertEqual(self.runner.build_filters()["min_imports"], 0)
        for kwargs in (
            {"keyword_filter": "x" * 81},
            {"keyword_filter": ",".join(f"kw{i}" for i in range(21))},
            {"license_filter": ",".join(f"lic{i}" for i in range(21))},
            {"min_imports": -1},
            {"min_imports": "1.5"},
            {"min_imports": True},
            {"exclude_keyword": "x" * 81},
        ):
            with self.assertRaises(ValueError, msg=str(kwargs)):
                self.runner.build_filters(**kwargs)

    def test_runner_parse_and_change_detection(self):
        payload = self.runner.build_input(query="jwt", max_results=25)
        filters = self.runner.build_filters()
        key = self.runner.watch_key(payload, filters)
        packages = self.runner.parse_packages(REAL_ROWS, key, "jwt", "2026-12-19T06:00:00Z")
        self.assertEqual(len(packages), 10)
        first = packages[0]
        self.assertEqual(first["package"], "jwt")
        self.assertEqual(first["import_path"], "github.com/golang-jwt/jwt/v5")
        self.assertEqual(first["version"], "v5.4.0")
        self.assertEqual(first["published"], "Nov 30, 2026")
        self.assertEqual(first["license"], "MIT")
        self.assertEqual(first["imported_by"], 18004)
        self.assertEqual(first["package_url"], "https://pkg.go.dev/github.com/golang-jwt/jwt/v5")
        self.assertEqual(first["source"], "pkg.go.dev")
        self.assertEqual(first["search_query"], "jwt")
        self.assertEqual(first["watch_key"], key)
        relative = next(row for row in packages if row["import_path"] == "github.com/auth0/go-jwt-middleware/v2")
        self.assertEqual(relative["version"], "v2.3.2")
        self.assertEqual(relative["published"], "3 days ago")
        self.assertEqual(relative["synopsis"], "")
        preview = next(row for row in packages if row["import_path"] == "github.com/dgrijalva/jwt-go/v4")
        self.assertEqual(preview["version"], "v4.0.0-preview1")

        state = {"scopes": {}}
        changes, state = self.runner.detect_changes(
            packages, state, watch=key, raw_count=10,
            raw_ids={self.runner.package_identity(row) for row in packages}, complete=True,
        )
        self.assertEqual(len(changes), 10)
        self.assertEqual(self.runner.change_counts(changes)["new"], 10)
        self.assertEqual(changes[0]["import_path"], "github.com/golang-jwt/jwt/v5")
        self.assertEqual([row["import_path"] for row in changes], [
            "github.com/golang-jwt/jwt/v5",
            "golang.org/x/oauth2/jwt",
            "github.com/appleboy/gin-jwt/v2",
            "github.com/dgrijalva/jwt-go/v4",
            "github.com/go-chi/jwtauth/v5",
            "github.com/labstack/echo-jwt/v4",
            "github.com/gofiber/contrib/jwt",
            "github.com/gofiber/jwt/v3",
            "github.com/auth0/go-jwt-middleware/v2",
            "github.com/lestrrat-go/jwx/v4/jwt",
        ])
        self.assertEqual(changes[0]["change_type"], "new")
        self.assertEqual(changes[0]["changed_fields"], "")
        self.assertEqual(changes[0]["previous"], {})
        digest = self.runner.format_digest(changes)
        self.assertIn("Go packages update: 10 new packages", digest)
        self.assertIn("version: v5.4.0 | license: MIT | imported by: 18,004 | published: Nov 30, 2026", digest)
        self.assertIn("Package: https://pkg.go.dev/github.com/golang-jwt/jwt/v5", digest)
        self.assertIn(f"Powered by {ACTOR_URL}", digest)

        changes, state = self.runner.detect_changes(
            packages, state, watch=key, raw_count=10,
            raw_ids={self.runner.package_identity(row) for row in packages}, complete=True,
        )
        self.assertEqual(changes, [])

        bumped_raw = json.loads(json.dumps(REAL_ROWS))
        row_for(bumped_raw, "github.com/golang-jwt/jwt/v5")["metadata"] = "Imported by 18,004 | v5.5.0 published on Dec 18, 2026 | MIT"
        bumped = self.runner.parse_packages(bumped_raw, key, "jwt", "2026-12-19T06:05:00Z")
        changes, state = self.runner.detect_changes(
            bumped, state, watch=key, raw_count=10,
            raw_ids={self.runner.package_identity(row) for row in bumped}, complete=True,
        )
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0]["change_type"], "version_changed")
        self.assertEqual(changes[0]["changed_fields"], "version")
        self.assertEqual(changes[0]["previous"]["version"], "v5.4.0")
        self.assertEqual(self.runner.format_subject(changes), "Go packages update: 1 version change")
        self.assertIn("version: v5.4.0 -> v5.5.0", self.runner.format_digest(changes))

        edit_state = {"scopes": {}}
        _, edit_state = self.runner.detect_changes(
            packages, edit_state, watch=key, raw_count=10,
            raw_ids={self.runner.package_identity(row) for row in packages}, complete=True,
        )
        edited_raw = json.loads(json.dumps(REAL_ROWS))
        row_for(edited_raw, "github.com/golang-jwt/jwt/v5")["metadata"] = "Imported by 18,004 | v5.4.0 published on Nov 30, 2026 | Apache-2.0"
        row_for(edited_raw, "github.com/golang-jwt/jwt/v5")["synopsis"] = "Package jwt implements JSON Web Tokens."
        edited = self.runner.parse_packages(edited_raw, key, "jwt", "2026-12-19T06:05:00Z")
        changes, _ = self.runner.detect_changes(
            edited, edit_state, watch=key, raw_count=10,
            raw_ids={self.runner.package_identity(row) for row in edited}, complete=True,
        )
        self.assertEqual(changes[0]["change_type"], "updated")
        self.assertEqual(changes[0]["changed_fields"], "synopsis, license")
        self.assertEqual(changes[0]["previous"]["license"], "MIT")
        self.assertIn("license: MIT -> Apache-2.0", self.runner.format_digest(changes))

        quiet_state = {"scopes": {}}
        _, quiet_state = self.runner.detect_changes(
            packages, quiet_state, watch=key, raw_count=10,
            raw_ids={self.runner.package_identity(row) for row in packages}, complete=True,
        )
        quiet_raw = json.loads(json.dumps(REAL_ROWS))
        row_for(quiet_raw, "github.com/golang-jwt/jwt/v5")["metadata"] = "Imported by 19,500 | v5.4.0 published on Nov 30, 2026 | MIT"
        row_for(quiet_raw, "github.com/auth0/go-jwt-middleware/v2")["metadata"] = "Imported by 130 | v2.3.2 published on 4 days ago | MIT"
        quiet = self.runner.parse_packages(quiet_raw, key, "jwt", "2026-12-19T06:05:00Z")
        changes, _ = self.runner.detect_changes(
            quiet, quiet_state, watch=key, raw_count=10,
            raw_ids={self.runner.package_identity(row) for row in quiet}, complete=True,
        )
        self.assertEqual(changes, [])

        remove_state = {"scopes": {}}
        _, remove_state = self.runner.detect_changes(
            packages, remove_state, watch=key, raw_count=10,
            raw_ids={self.runner.package_identity(row) for row in packages}, complete=True,
        )
        subset = [row for row in packages if row["import_path"] not in {"github.com/appleboy/gin-jwt/v2", "github.com/gofiber/jwt/v3"}]
        changes, remove_state = self.runner.detect_changes(
            subset, remove_state, watch=key, raw_count=8,
            raw_ids={self.runner.package_identity(row) for row in subset}, complete=True,
        )
        self.assertEqual([item["change_type"] for item in changes], ["removed", "removed"])
        self.assertEqual(changes[0]["import_path"], "github.com/appleboy/gin-jwt/v2")
        self.assertEqual(changes[0]["previous"]["version"], "v2.10.3")
        self.assertIn("removed", self.runner.format_digest(changes))
        self.assertNotIn("github.com/appleboy/gin-jwt/v2", remove_state["scopes"][key])
        changes, _ = self.runner.detect_changes(
            subset, {"scopes": {key: remove_state["scopes"][key]}}, watch=key, raw_count=8,
            raw_ids={self.runner.package_identity(row) for row in subset}, complete=False,
        )
        self.assertEqual(changes, [])

        filters_middleware = self.runner.build_filters(keyword_filter="middleware")
        self.assertEqual(
            [row["import_path"] for row in packages if self.runner.matches_filters(row, filters_middleware)],
            ["github.com/auth0/go-jwt-middleware/v2"],
        )
        filters_exclude = self.runner.build_filters(exclude_keyword="fiber")
        self.assertEqual(len([row for row in packages if self.runner.matches_filters(row, filters_exclude)]), 8)
        filters_bsd = self.runner.build_filters(license_filter="BSD")
        self.assertEqual(
            [row["license"] for row in packages if self.runner.matches_filters(row, filters_bsd)],
            ["BSD-3-Clause"],
        )
        filters_imports = self.runner.build_filters(min_imports=500)
        self.assertEqual(
            [row["import_path"] for row in packages if self.runner.matches_filters(row, filters_imports)],
            ["github.com/golang-jwt/jwt/v5", "golang.org/x/oauth2/jwt", "github.com/appleboy/gin-jwt/v2"],
        )

        stdlib = {
            "package": "http (net/http)",
            "module_path": "(net/http)",
            "synopsis": "Package http provides HTTP client and server implementations.",
            "metadata": "Imported by 1,776,917 | go1.27.5 published on Dec 8, 2026 | BSD-3-Clause",
            "package_url": "https://pkg.go.dev/net/http",
            "source": "pkg.go.dev",
            "scraped_at": "2026-12-19T07:00:00Z",
        }
        parsed = self.runner.parse_packages([stdlib], key, "http", "2026-12-19T07:00:00Z")
        self.assertEqual(parsed[0]["package"], "http")
        self.assertEqual(parsed[0]["import_path"], "net/http")
        self.assertEqual(parsed[0]["version"], "go1.27.5")
        self.assertEqual(parsed[0]["imported_by"], 1776917)
        self.assertEqual(parsed[0]["license"], "BSD-3-Clause")

    def test_is_complete(self):
        self.assertTrue(self.runner.is_complete(10, max_results=25))
        self.assertFalse(self.runner.is_complete(10, max_results=10))
        self.assertFalse(self.runner.is_complete(0, max_results=25))
        self.assertTrue(self.runner.is_complete(3, max_results=5))
        self.assertFalse(self.runner.is_complete(11, max_results=10))

    def test_cli_dry_run(self):
        proc = subprocess.run(
            [
                sys.executable, str(RUNNER_PATH), "--dry-run",
                "--query", "jwt",
                "--max-results", "10",
                "--keyword-filter", "jwt, oauth",
                "--exclude-keyword", "fiber",
                "--license-filter", "MIT, BSD",
                "--min-imports", "100",
                "--state-file", "packages-state.json",
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["input"], {"query": "jwt", "maxResults": 10})
        self.assertEqual(payload["watch_key"], "query:jwt|limit:10|kw:jwt,oauth|ex:fiber|lic:bsd,mit|minimp:100")
        self.assertEqual(payload["state_file"], "packages-state.json")
        self.assertEqual(payload["filters"], {
            "keyword_filter": "jwt, oauth",
            "exclude_keyword": "fiber",
            "license_filter": "MIT, BSD",
            "min_imports": 100,
        })

        proc = subprocess.run(
            [sys.executable, str(RUNNER_PATH), "--dry-run", "--max-results", "0"],
            cwd=ROOT, text=True, capture_output=True, timeout=60,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("Invalid input", proc.stderr)
        proc = subprocess.run(
            [sys.executable, str(RUNNER_PATH), "--dry-run", "--min-imports", "-1"],
            cwd=ROOT, text=True, capture_output=True, timeout=60,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("Invalid input", proc.stderr)

    def test_cli_against_mock_apify_endpoint(self):
        captured: list[dict] = []
        responses: list[tuple[int, object]] = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length).decode("utf-8")
                captured.append({
                    "path": self.path,
                    "authorization": self.headers.get("Authorization"),
                    "body": json.loads(raw) if raw else None,
                    "probe": self.headers.get("X-IE-Probe"),
                })
                status, payload = responses.pop(0) if responses else (200, [])
                body = json.dumps(payload).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                return

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        endpoint = f"http://127.0.0.1:{server.server_port}/run-sync"
        try:
            with tempfile.TemporaryDirectory() as tmp:
                tmp_path = pathlib.Path(tmp)
                state_file = tmp_path / "state.json"
                output_file = tmp_path / "out.json"
                digest_file = tmp_path / "digest.txt"
                github_file = tmp_path / "github.txt"
                base_args = [
                    sys.executable, str(RUNNER_PATH),
                    "--token", "test-token",
                    "--endpoint", endpoint,
                    "--query", "jwt",
                    "--max-results", "25",
                    "--state-file", str(state_file),
                    "--output", str(output_file),
                    "--digest-output", str(digest_file),
                    "--github-output", str(github_file),
                    "--now", "2026-12-19T06:00:00Z",
                ]

                responses.append((200, REAL_ROWS))
                proc = subprocess.run(base_args, cwd=ROOT, text=True, capture_output=True, timeout=60)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertEqual(captured[0]["authorization"], "Bearer test-token")
                self.assertIn("timeout=300&format=json&clean=true", captured[0]["path"])
                self.assertEqual(captured[0]["body"], {"query": "jwt", "maxResults": 25})
                self.assertIsNone(captured[0]["probe"])
                rows = json.loads(output_file.read_text(encoding="utf-8"))
                self.assertEqual(len(rows), 10)
                self.assertEqual(rows[0]["change_type"], "new")
                self.assertIn("Go packages update: 10 new packages", digest_file.read_text(encoding="utf-8"))
                gh = github_file.read_text(encoding="utf-8")
                self.assertIn("count=10", gh)
                self.assertIn("new_count=10", gh)
                self.assertIn("version_changed_count=0", gh)
                self.assertIn("digest<<GO_PKG_EOF", gh)
                self.assertIn("watch_key=query:jwt|limit:25|kw:|ex:|lic:|minimp:0", gh)
                self.assertEqual(len(json.loads(state_file.read_text(encoding="utf-8"))["scopes"]), 1)

                modified = json.loads(json.dumps(REAL_ROWS))
                row_for(modified, "github.com/golang-jwt/jwt/v5")["metadata"] = "Imported by 18,004 | v5.5.0 published on Dec 18, 2026 | MIT"
                modified.pop()
                responses.append((200, modified))
                proc = subprocess.run(base_args, cwd=ROOT, text=True, capture_output=True, timeout=60)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                rows = json.loads(output_file.read_text(encoding="utf-8"))
                self.assertEqual(sorted(row["change_type"] for row in rows), ["removed", "version_changed"])
                self.assertIn("1 version change, 1 removed", proc.stdout)
                self.assertIn("version: v5.4.0 -> v5.5.0", proc.stdout)

                responses.append((200, [{"status": "no_results"}]))
                proc = subprocess.run(base_args + ["--probe"], cwd=ROOT, text=True, capture_output=True, timeout=60)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertEqual(captured[2]["probe"], "1")
                self.assertEqual(json.loads(output_file.read_text(encoding="utf-8")), [])
                self.assertIn("Go packages: 0 changes", proc.stdout)

                responses.append((500, {"error": "boom"}))
                proc = subprocess.run(base_args, cwd=ROOT, text=True, capture_output=True, timeout=60)
                self.assertEqual(proc.returncode, 1)
                self.assertIn("HTTP 500", proc.stderr)
        finally:
            server.shutdown()
            server.server_close()

    def test_cli_requires_token(self):
        env = dict(os.environ)
        env.pop("APIFY_TOKEN", None)
        env.pop("GO_PKG_APIFY_TOKEN", None)
        proc = subprocess.run(
            [sys.executable, str(RUNNER_PATH), "--query", "jwt", "--max-results", "5"],
            cwd=ROOT, text=True, capture_output=True, timeout=60, env=env,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("APIFY_TOKEN", proc.stderr)

    def test_committed_real_run_and_snapshot(self):
        self.assertEqual(len(REAL_ROWS), 10)
        urls = {row["package_url"] for row in REAL_ROWS}
        self.assertIn("https://pkg.go.dev/github.com/golang-jwt/jwt/v5", urls)
        self.assertIn("https://pkg.go.dev/github.com/auth0/go-jwt-middleware/v2", urls)
        row = row_for(REAL_ROWS, "github.com/golang-jwt/jwt/v5")
        self.assertEqual(row["synopsis"], "Package jwt is a Go implementation of JSON Web Tokens: http://self-issued.info/docs/draft-jones-json-web-token.html")
        self.assertEqual(row["metadata"], "Imported by 18,004 | v5.4.0 published on Nov 30, 2026 | MIT")
        input_row = json.loads((ROOT / "examples" / "input-real-run.json").read_text(encoding="utf-8"))
        self.assertEqual(input_row, {"query": "jwt", "maxResults": 10})
        snapshot = json.loads((ROOT / "data" / "actor.json").read_text(encoding="utf-8"))
        self.assertEqual(snapshot["actor"], "benthepythondev/go-package-search-scraper")
        self.assertEqual(snapshot["actor_id"], "TRKbZbGeCakOKkzOE")
        self.assertEqual(snapshot["store_url"], ACTOR_URL)
        self.assertEqual(snapshot["mcp_url"], "https://mcp.apify.com/?tools=benthepythondev/go-package-search-scraper")
        prices = {event["event"]: event["price_usd"] for event in snapshot["pricing_events"]}
        self.assertEqual(prices["apify-actor-start"], 0.00005)
        self.assertEqual(prices["apify-default-dataset-item"], 0.0015)
        self.assertIsNone(snapshot["upcoming_pricing"])

    def test_docs_and_metadata(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for needle in (
            "Go Package Watch",
            ACTOR_URL,
            "Import from File",
            "Authorization: Bearer",
            "GitHub Action",
            "FAQ",
            "pkg.go.dev",
            "go.dev/tos",
            "Creative Commons Attribution 4.0",
            "go1.27.5",
            "Imported by",
            "version_changed",
            "robots.txt",
        ):
            self.assertIn(needle, readme)
        self.assertIn("$1.20", readme)
        self.assertIn("$0.0015", readme)
        self.assertIn("$0.00005", readme)
        self.assertIn("Powered by", readme)
        research = (ROOT / "docs" / "listing-research.md").read_text(encoding="utf-8")
        for needle in (
            "# Listing research:",
            "## Search terms",
            "## Rivals",
            "## Applied",
            "## Feature baseline",
            "## AI search (GEO/AEO)",
            "## Rank after live",
        ):
            self.assertIn(needle, research)
        for rival in (
            "parseforge/go-pkg-modules-scraper",
            "noniner/go-modules-intelligence",
            "gio21/gomodule-proxy-scraper",
            "leadharbor/package-registry-health",
            "morikuni/awgodoc",
            "n8n.io/workflows/18872",
        ):
            self.assertIn(rival, research)
        launch = (ROOT / "docs" / "launch-plan.md").read_text(encoding="utf-8")
        for needle in ("# Launch week:", "## Day 1", "## Day 2-3", "## Day 4-7", "## Measure"):
            self.assertIn(needle, launch)
        llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        self.assertIn("Go Package Watch", llms)
        self.assertIn(ACTOR_URL, llms)
        action = (ROOT / "action.yml").read_text(encoding="utf-8")
        for needle in (
            "using: composite", "apify_token", "github.action_path", "state_file", "digest_path",
            "max_results", "keyword_filter", "exclude_keyword", "license_filter", "min_imports",
            "version_changed_count", "watch_key",
        ):
            self.assertIn(needle, action)
        self.assertIn("MIT License", (ROOT / "LICENSE").read_text(encoding="utf-8"))

    def test_no_prohibited_links_or_credentials(self):
        for path in ROOT.rglob("*"):
            if not path.is_file() or ".git" in path.parts or "tests" in path.parts:
                continue
            if "__pycache__" in path.parts:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for bad in PROHIBITED:
                self.assertNotIn(bad, text.lower(), f"prohibited text {bad!r} in {path.relative_to(ROOT)}")

    def test_no_em_or_en_dashes_in_prose(self):
        for rel in (
            "README.md", "llms.txt", "docs/listing-research.md", "docs/launch-plan.md",
            "workflows/go-package-search-watch.json", "action.yml",
        ):
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertNotIn("\u2014", text, f"em dash in {rel}")
            self.assertNotIn("\u2013", text, f"en dash in {rel}")


if __name__ == "__main__":
    unittest.main()
