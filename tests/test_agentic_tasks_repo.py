"""Repository-scale agentic tier: structure, wiring and oracle proofs."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from benchkit.agentic.env import Workspace
from benchkit.agentic.tasks_repo import TASKS, _billflow_repo
from benchkit.suites import KINDS, SUITES


class TestRepositoryScaleTier(unittest.TestCase):
    def test_registered_as_agentic_suite_and_included_in_all(self):
        self.assertIn("agentic-repo", SUITES)
        self.assertEqual(KINDS["agentic-repo"], "agentic")
        self.assertEqual(len(SUITES["agentic-repo"]), 3)
        ids = {t["id"] for t in SUITES["agentic-all"]}
        for task in TASKS:
            self.assertIn(task["id"], ids)

    def test_every_task_is_repository_scale_with_a_real_dependency(self):
        for task in TASKS:
            with self.subTest(task=task["id"]):
                files = task["files"]
                self.assertGreaterEqual(len(files), 20)
                self.assertIn("aiohttp>=3.13.5", files["pyproject.toml"])
                self.assertIn("from aiohttp import web", files["billflow/app.py"])
                self.assertGreaterEqual(sum(len(body.splitlines()) for body in files.values()), 300)
                self.assertGreaterEqual(len({p.split("/", 1)[0] for p in files}), 5)
                self.assertTrue(any(p.startswith("docs/") for p in files))
                self.assertTrue(any(p.startswith("fixtures/") for p in files))
                self.assertTrue(any(p.startswith("tests/") for p in files))

    def test_oracle_solves_every_task(self):
        for task in TASKS:
            with self.subTest(task=task["id"]):
                ws = Workspace(task["files"])
                task["oracle"](ws)
                solved, detail = task["check"](ws)
                self.assertTrue(solved, detail)

    def test_initial_workspaces_do_not_pass(self):
        for task in TASKS:
            with self.subTest(task=task["id"]):
                ws = Workspace(task["files"])
                solved, _detail = task["check"](ws)
                self.assertFalse(solved)

    def test_oracles_restore_the_clean_repository_without_extra_files(self):
        clean = _billflow_repo()
        for task in TASKS:
            with self.subTest(task=task["id"]):
                ws = Workspace(task["files"])
                task["oracle"](ws)
                self.assertEqual(ws.files, clean)

    def test_repository_tests_are_scoring_inputs_not_editable_shortcuts(self):
        for task in TASKS:
            with self.subTest(task=task["id"]):
                ws = Workspace(task["files"])
                task["oracle"](ws)
                ws.files["tests/test_api.py"] = "# rewritten by the agent\n"
                solved, detail = task["check"](ws)
                self.assertFalse(solved)
                self.assertIn("fix the implementation", detail)

    def test_scoring_still_runs_the_shipped_regression_suite(self):
        task = next(t for t in TASKS if t["id"] == "repo_webhook_signature_cascade")
        ws = Workspace(task["files"])
        task["oracle"](ws)
        ws.files["billflow/config.py"] = ws.files["billflow/config.py"].replace(
            "values.update(env or {})", "None  # environment overrides ignored"
        )
        solved, detail = task["check"](ws)
        self.assertFalse(solved)
        self.assertIn("repository test suite fails", detail)

    def test_webhook_oracle_reproduces_the_failure_repeatedly(self):
        task = next(t for t in TASKS if t["id"] == "repo_webhook_signature_cascade")
        ws = Workspace(task["files"])
        task["oracle"](ws)
        runs = [c for c in ws.calls if c["tool"] == "run_python"]
        edits = {c["args"]["path"] for c in ws.calls if c["tool"] == "edit_file"}
        self.assertGreaterEqual(len(runs), 4)
        self.assertGreaterEqual(len(edits), 2)
        self.assertIn("billflow/http/routes.py", edits)
        self.assertIn("billflow/services/webhooks.py", edits)
        self.assertIn("billflow/services/billing.py", edits)


if __name__ == "__main__":
    unittest.main()
