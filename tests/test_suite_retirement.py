"""Retirement of saturated agentic tasks from headline ranking suites (#91)."""

import json
import unittest
from pathlib import Path

from benchkit import fingerprint
from benchkit.agentic.retirement import RETIRED_HARD_TASK_IDS
from benchkit.agentic.tasks import TASKS as FOUNDATION_TASKS
from benchkit.agentic.tasks_repo import TASKS as REPO_TASKS
from benchkit.suites import (
    ACTIVE_SMALL_HARD_TASKS,
    DESCRIPTIONS,
    HEADLINE_AGENTIC_SUITES,
    KINDS,
    RETIRED_SMALL_HARD_TASKS,
    SUITES,
)

ROOT = Path(__file__).parents[1]


class TestSaturatedTaskRetirement(unittest.TestCase):
    def test_retirement_audit_covers_the_five_saturated_hard_tasks(self):
        self.assertEqual(
            RETIRED_HARD_TASK_IDS,
            {
                "api_migration",
                "cascading_failures",
                "conflicting_docs",
                "decoy_bug",
                "wrong_test_not_code",
            },
        )
        self.assertEqual(len(RETIRED_SMALL_HARD_TASKS), 5)
        self.assertEqual({t["id"] for t in RETIRED_SMALL_HARD_TASKS}, RETIRED_HARD_TASK_IDS)

    def test_agentic_hard_keeps_the_active_small_file_ranking_tasks(self):
        self.assertEqual([t["id"] for t in SUITES["agentic-hard"]],
                         [t["id"] for t in ACTIVE_SMALL_HARD_TASKS])
        self.assertEqual(
            [t["id"] for t in ACTIVE_SMALL_HARD_TASKS],
            ["hidden_spec_compliance", "perf_budget", "generalise_migration"],
        )
        self.assertEqual(len(SUITES["agentic-hard"]), 3)
        self.assertEqual(len(SUITES["agentic-repo"]), 3)

    def test_no_retired_or_foundation_task_appears_in_a_headline_suite(self):
        retired_or_floor = RETIRED_HARD_TASK_IDS | {t["id"] for t in FOUNDATION_TASKS}
        for suite in HEADLINE_AGENTIC_SUITES:
            with self.subTest(suite=suite):
                self.assertIn(suite, SUITES)
                self.assertEqual(KINDS[suite], "agentic")
                self.assertTrue(retired_or_floor.isdisjoint(t["id"] for t in SUITES[suite]))

    def test_complete_inventory_and_v1_archive_preserve_tasks_for_reproduction(self):
        self.assertEqual(len(SUITES["agentic-hard-v1"]), 8)
        self.assertTrue(RETIRED_HARD_TASK_IDS.issubset(t["id"] for t in SUITES["agentic-hard-v1"]))
        self.assertEqual(len(SUITES["agentic-all"]), 19)
        self.assertTrue({t["id"] for t in FOUNDATION_TASKS}.issubset(
            t["id"] for t in SUITES["agentic-all"]))
        self.assertTrue({t["id"] for t in REPO_TASKS}.issubset(
            t["id"] for t in SUITES["agentic-all"]))

    def test_retirement_changes_the_active_suite_hash(self):
        self.assertNotEqual(
            fingerprint.suite_hash(SUITES["agentic-hard"]),
            fingerprint.suite_hash(SUITES["agentic-hard-v1"]),
        )

    def test_public_leaderboard_does_not_rank_the_complete_inventory(self):
        index = (ROOT / "docs/index.html").read_text()
        site_js = (ROOT / "docs/assets/site.js").read_text()
        self.assertIn('data-suites="all,agentic-hard,agentic-all"', index)
        self.assertNotIn('data-lb-key="agentic-all"', index)
        self.assertIn('const LB_SUITES = ["all", "agentic-hard"];', site_js)

    def test_public_active_hard_hash_matches_the_suite_registry(self):
        data = json.loads((ROOT / "docs/data.json").read_text())
        published = next(row for row in data["suites"] if row["name"] == "agentic-hard")
        self.assertEqual(published["suiteHash"], fingerprint.suite_hash(SUITES["agentic-hard"]))
        self.assertIn('r.suite === "agentic-hard" && r.suiteHash !== activeHardHash',
                      (ROOT / "docs/assets/site.js").read_text())

    def test_suite_descriptions_call_archives_and_floor_out_explicitly(self):
        self.assertIn("not ranking", DESCRIPTIONS["agentic"])
        self.assertIn("archive", DESCRIPTIONS["agentic-hard-v1"])
        self.assertIn("not ranking", DESCRIPTIONS["agentic-all"])
        self.assertIn("active ranking", DESCRIPTIONS["agentic-hard"])


if __name__ == "__main__":
    unittest.main()
