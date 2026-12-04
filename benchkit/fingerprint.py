"""Stamp result summaries with what was measured, so old and new runs are comparable.

A change to a task's prompt, tests, files, scoring predicate or par silently
invalidates comparisons with older results. Every summary therefore carries:

- ``schema_version`` — the layout of the result file. Bump it when a field
  changes meaning; readers treat a missing value as ``0`` (pre-versioning).
  Version 2 adds the system-under-test block.
- ``suite_hash`` — a sha256 over exactly the tasks that were run. Two result
  files with the same ``suite_hash`` scored the same tasks the same way.
- ``sut`` and ``sut_hash`` — hardware, operating-system and serving-engine
  provenance, captured at run start and end by :mod:`benchkit.sut`.

The hash must be identical across processes, machines and Python versions
(re-runs are grouped by it), so it never uses ``hash()``, ``repr()`` of objects
or ``inspect.getsource`` of lambdas. It covers:

- each task's data fields (id, difficulty, prompt, tests, files, state,
  questions, answer), sorted by id;
- each agentic task's par (its oracle's minimum tool-call count);
- the source text of every module that defines a task's callables (``check``,
  ``oracle``) plus the agentic workspace, whose behaviour decides scoring. Line
  endings are normalised so a CRLF checkout hashes the same.
"""
import hashlib
import json
import sys

SCHEMA_VERSION = 2

_DATA_FIELDS = ("id", "difficulty", "prompt", "tests", "files",
                "state", "questions", "answer")
_ENV_MODULE = "benchkit.agentic.env"


def _module_text(name):
    path = getattr(sys.modules.get(name), "__file__", None)
    if not path:
        return ""
    with open(path, "rb") as f:
        return f.read().replace(b"\r\n", b"\n").decode("utf-8")


def _canonical(tasks):
    from .agentic.loop import par_calls  # lazy: loop imports runner

    entries, modules = [], set()
    for t in sorted(tasks, key=lambda t: t["id"]):
        e = {k: t[k] for k in _DATA_FIELDS if k in t}
        for k, v in t.items():
            if callable(v):
                modules.add(v.__module__)
        if callable(t.get("oracle")):
            e["par"] = par_calls(t)
            modules.add(_ENV_MODULE)
        entries.append(e)
    return {"tasks": entries,
            "sources": {m: _module_text(m) for m in sorted(modules)}}


def suite_hash(tasks):
    """Deterministic sha256 hex digest of the task definitions that were run."""
    blob = json.dumps(_canonical(tasks), sort_keys=True, ensure_ascii=True,
                      separators=(",", ":"))
    return hashlib.sha256(blob.encode("ascii")).hexdigest()


def stamp(summary, tasks, sut_collection=None):
    """Add schema, suite and system-under-test provenance to a summary.

    ``sut_collection`` is normally the object returned by
    :func:`benchkit.sut.begin_collection` when the run started.  Direct callers
    that have no run lifecycle get an immediate two-snapshot collection, so a
    summary never silently omits the block because a producer forgot it.
    """
    from types import SimpleNamespace

    from . import sut as sut_mod

    sh = suite_hash(tasks)
    summary["schema_version"] = SCHEMA_VERSION
    summary["suite_hash"] = sh

    if isinstance(sut_collection, dict):
        sut_block = dict(sut_collection)
        digest = sut_collection.get("_sut_hash") or sut_mod.sut_hash(sut_block)
    else:
        if sut_collection is None:
            cfg_dict = summary.get("config") if isinstance(summary.get("config"), dict) else {}
            cfg = SimpleNamespace(**cfg_dict)
            sut_collection = sut_mod.immediate_collection(
                cfg,
                harness_block=summary.get("harness") if isinstance(summary.get("harness"), dict) else None,
            )
        sut_block, digest = sut_collection.finish(sh)
    sut_block.pop("_sut_hash", None)
    summary["sut"] = sut_block
    summary["sut_hash"] = digest
    return summary


def schema_version(summary):
    """Schema version of a stored summary; ``0`` for files written before it existed."""
    return (summary or {}).get("schema_version", 0)
