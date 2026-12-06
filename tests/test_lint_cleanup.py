"""Regression guards for the ruff lint cleanup of issues #118/#120.

Optional-rule lint debt (C408 ``dict()`` calls, SIM115 unclosed ``open()``,
DTZ005 naive datetimes, RUF059 unused unpacking) survived because CI and
pre-commit run only ruff's default rule selection, and the pinned ruff is old
enough that its default set does not include them. Auto-pilot flagged the debt
reviewing unrelated PRs. The findings are fixed; these tests keep the cleaned
files clean, so the debt cannot silently re-accumulate in them.

The `# noqa: E402` markers in benchkit/cli.py are *load-bearing*: the module
inserts the repo root into sys.path before importing benchkit, and E402 (in
the default set of the pinned ruff, now pinned explicitly via
`[tool.ruff.lint] extend-select` in pyproject.toml) fires on those imports
without the suppression. Newer ruff releases dropped E402 from their default
set, which is why their RUF100 read the directives as unused — a config
artifact, not dead markers. The E402 test below pins that reasoning: the
markers must stay, and the file must stay E402-clean with them.
"""

import os
import shutil
import subprocess
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# The files issues #118/#120 named, plus the other files PR #117 touched whose
# C408/SIM115/DTZ005 findings shared the same root cause.
CLEANED_FILES = [
    "benchkit/agentic/loop.py",
    "benchkit/cli.py",
    "benchkit/report.py",
    "benchkit/runner.py",
    "benchkit/s1_runner.py",
    "benchkit/serving.py",
    "tests/test_compare_dispatch.py",
]

# Rules available in every ruff release this repo may run (the pinned 0.6.9
# and newer). RUF059 is newer than the pin and is probed separately.
CORE_RULES = "C408,SIM115,DTZ005,E402"

RUFF = shutil.which("ruff")


def ruff_available(rule):
    """True when the ruff on PATH knows *rule* (RUF059 postdates the pin)."""
    probe = subprocess.run(
        [RUFF, "rule", rule],
        capture_output=True,
        check=False,
    )
    return probe.returncode == 0


@unittest.skipUnless(RUFF, "ruff is not on PATH")
class TestLintCleanup(unittest.TestCase):
    maxDiff = None

    def _check(self, select, files):
        return subprocess.run(
            [RUFF, "check", "--select", select, *files],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_cleaned_files_stay_clean_of_the_fixed_rules(self):
        res = self._check(CORE_RULES, CLEANED_FILES)
        self.assertEqual(
            res.returncode,
            0,
            f"lint debt reintroduced into the files cleaned for #118/#120:\n{res.stdout}",
        )

    def test_no_unused_unpacked_variables_in_cleaned_files(self):
        if not ruff_available("RUF059"):
            self.skipTest("the ruff on PATH predates RUF059")
        res = self._check("RUF059", CLEANED_FILES)
        self.assertEqual(
            res.returncode,
            0,
            f"unused unpacked variables reintroduced:\n{res.stdout}",
        )

    def test_e402_noqa_markers_in_cli_remain_load_bearing(self):
        """The sys.path bootstrap in benchkit/cli.py keeps its suppressions.

        Removing the markers breaks lint under any ruff with E402 enabled;
        removing the bootstrap is a deliberate decision this test does not
        forbid — it only requires that whichever is present stays consistent.
        """
        with open(os.path.join(REPO_ROOT, "benchkit/cli.py")) as f:
            src = f.read()
        if "sys.path.insert" not in src:
            self.skipTest("the sys.path bootstrap is gone — nothing to suppress")
        self.assertIn(
            "# noqa: E402",
            src,
            "benchkit/cli.py imports benchkit after sys.path.insert; without "
            "the noqa markers E402 fails under the project's ruff configuration",
        )
        res = self._check("E402", ["benchkit/cli.py"])
        self.assertEqual(
            res.returncode,
            0,
            f"benchkit/cli.py is not E402-clean:\n{res.stdout}",
        )


if __name__ == "__main__":
    unittest.main()
