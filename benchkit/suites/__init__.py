"""Task suites. A suite is a list of dicts; the fields depend on its kind.

Codegen tasks (core16, hard12) carry `prompt` + `tests` — Python source
appended after the model's code and executed — and each has a reference
solution in benchkit.references so `bench validate` can prove the tests are
passable before blaming a model. Agentic tasks carry `files`, `check` and
`oracle`, validated by running the oracle. System One tasks carry a `state`
plus typed `questions`, validated by a data lint (each answer must be one of
its own options).
"""
from ..agentic.retirement import RETIRED_HARD_TASK_IDS
from ..agentic.tasks import TASKS as AGENTIC
from ..agentic.tasks_hard import TASKS as AGENTIC_HARD_V1
from ..agentic.tasks_repo import TASKS as AGENTIC_REPO
from .core16 import TASKS as CORE16
from .hard12 import TASKS as HARD12
from .system1 import TASKS as SYSTEM1
from .system1_legacy import TASKS as SYSTEM1_LEGACY
from .system1_v2 import TASKS as SYSTEM1_V2

ACTIVE_SMALL_HARD_TASKS = [t for t in AGENTIC_HARD_V1 if t["id"] not in RETIRED_HARD_TASK_IDS]
RETIRED_SMALL_HARD_TASKS = [t for t in AGENTIC_HARD_V1 if t["id"] in RETIRED_HARD_TASK_IDS]

SUITES = {
    "core16": CORE16,
    "hard12": HARD12,
    "all": CORE16 + HARD12,
    "system1": SYSTEM1,
    "system1-v3": SYSTEM1,  # alias: the name v3 was measured under before promotion
    "system1-v2": SYSTEM1_V2,
    "system1-legacy": SYSTEM1_LEGACY,
    "agentic": AGENTIC,
    "agentic-hard": ACTIVE_SMALL_HARD_TASKS,
    "agentic-hard-v1": AGENTIC_HARD_V1,
    "agentic-repo": AGENTIC_REPO,
    "agentic-all": AGENTIC + AGENTIC_HARD_V1 + AGENTIC_REPO,
}

# The agentic suites that are allowed to rank frontier models.  `agentic` is a
# deliberately saturated floor for diagnosing broken tool use, `agentic-all` is
# the complete inventory for validation and historical reproduction, and the v1
# hard suite is its small-file archive; none of those is a headline ranking
# surface (issue #91).
HEADLINE_AGENTIC_SUITES = frozenset({"agentic-hard", "agentic-repo"})

# "codegen": one-shot, scored by hidden unit tests on the emitted code.
# "agentic": multi-turn tool calling, scored by a predicate over the final workspace.
# "s1":      one-shot decision questions over a state, scored by exact match.
KINDS = {"core16": "codegen", "hard12": "codegen", "all": "codegen",
         "system1": "s1", "system1-v3": "s1", "system1-v2": "s1", "system1-legacy": "s1",
         "agentic": "agentic", "agentic-hard": "agentic", "agentic-hard-v1": "agentic",
         "agentic-repo": "agentic", "agentic-all": "agentic"}

DESCRIPTIONS = {
    "core16": "16 general coding tasks — algorithms, data structures, parsing, Python idiom",
    "hard12": "12 hard tasks — built when core16 saturated; parsers, DP, cron, bigint, transactions",
    "all": "core16 + hard12, 28 tasks",
    "system1": f"{len(SYSTEM1)} decision scenarios "
               f"({sum(len(t['questions']) for t in SYSTEM1)} questions), v3 — "
               "precomputed facts in prose, claims vs confirmations, injection, "
               "paraphrase pairs; 200 calls per model at --samples 1",
    "system1-v3": "alias of system1 (v3), the name its first runs used",
    "system1-v2": f"{len(SYSTEM1_V2)} decision scenarios "
                  f"({sum(len(t['questions']) for t in SYSTEM1_V2)} questions), v2 — "
                  "arithmetic-heavy predecessor; retained for reproducing its results",
    "system1-legacy": "23 decision scenarios (49 questions), v1 — saturated; "
                      "retained for reproducing historical results",
    "agentic": "8 foundational tool-calling tasks — saturated floor for diagnosing tool use, "
               "not ranking",
    "agentic-hard": "3 active ranking small-file tasks — saturated v1 tasks retired",
    "agentic-hard-v1": "8 original small-file ranking tasks — saturated archive for "
                       "historical reproduction",
    "agentic-repo": "3 repository-scale tasks — tens of files, aiohttp dependency, "
                    "cascading defects",
    "agentic-all": "19-task complete agentic inventory — validation and historical reproduction, "
                   "not ranking",
}


def kind(name):
    return KINDS.get(name, "codegen")


def get(name):
    if name not in SUITES:
        raise SystemExit(f"unknown suite {name!r}; choose from {', '.join(SUITES)}")
    return SUITES[name]
