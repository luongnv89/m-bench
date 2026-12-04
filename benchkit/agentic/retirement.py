"""Saturated agentic tasks retired from headline ranking compositions.

This policy lives outside the task-definition modules on purpose: adding or
amending it must not rewrite those modules' source text, because ``suite_hash``
covers that source and the v1 archive suites exist to reproduce historical
measurements.
"""

# Retired by issue #91.  The 2026-09-22 audit of the first 72 measured
# generations per hard task put each of these above the 95% saturation line:
# api_migration 71/72, cascading_failures 72/72, conflicting_docs 72/72,
# decoy_bug 71/72 and wrong_test_not_code 71/72.  A task whose verdict nearly
# never changes cannot rank frontier agents.
RETIRED_HARD_TASK_IDS = frozenset({
    "api_migration",
    "cascading_failures",
    "conflicting_docs",
    "decoy_bug",
    "wrong_test_not_code",
})
