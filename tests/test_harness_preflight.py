"""Harness launch preflight: fail before a zero-turn campaign reaches results/."""

import os
import unittest
from unittest import mock

from benchkit import runner
from benchkit.harness import runner as hrunner
from benchkit.harness.base import Harness, HarnessResult
from benchkit.suites import SUITES


def _cfg():
    return runner.Config(samples=1, concurrency=1)


class ProbeHarness(Harness):
    name = "probe"

    def __init__(self, result):
        self.result = result
        self.containers = []
        self.prompts = []
        self.thinking = []

    def available(self):
        return True, "available"

    def describe(self):
        return {"name": self.name}

    def prepare(self, container):
        self.containers.append(container)
        return container

    def run(self, workdir, prompt, timeout=900, thinking=False):
        self.prompts.append(prompt)
        self.thinking.append(thinking)
        return self.result


class TestHarnessPreflight(unittest.TestCase):
    def test_success_runs_one_prompt_in_a_disposable_workspace(self):
        h = ProbeHarness(HarnessResult(turns=1, stop_reason="finished"))
        ok, detail = h.preflight(timeout=1)
        self.assertTrue(ok, detail)
        self.assertEqual(len(h.prompts), 1)
        self.assertIn("Do not use tools", h.prompts[0])
        self.assertEqual(len(h.containers), 1)
        self.assertFalse(
            os.path.exists(h.containers[0]), "the probe workspace must be removed after the probe"
        )

    def test_probe_uses_the_runs_thinking_mode(self):
        h = ProbeHarness(HarnessResult(turns=1, stop_reason="finished"))
        ok, detail = h.preflight(timeout=1, thinking=True)
        self.assertTrue(ok, detail)
        self.assertEqual(h.thinking, [True])

    def test_error_result_fails_with_the_adapter_detail(self):
        h = ProbeHarness(HarnessResult(stop_reason="error", error="Not logged in"))
        ok, detail = h.preflight(timeout=1)
        self.assertFalse(ok)
        self.assertIn("Not logged in", detail)

    def test_zero_turn_success_is_not_a_working_launch(self):
        h = ProbeHarness(HarnessResult(turns=0, tool_calls=0, stop_reason="finished"))
        ok, detail = h.preflight(timeout=1)
        self.assertFalse(ok)
        self.assertIn("no turns", detail)

    def test_runner_aborts_before_tasks_and_names_the_missing_result_file(self):
        class Broken(ProbeHarness):
            def __init__(self):
                super().__init__(HarnessResult())

            def preflight(self, timeout=120, thinking=False):
                return False, "authentication unavailable"

        with (
            mock.patch.object(hrunner, "run_task") as run_task,
            self.assertRaises(SystemExit) as raised,
        ):
            hrunner.run(Broken(), SUITES["agentic"][:1], _cfg())
        run_task.assert_not_called()
        message = str(raised.exception)
        self.assertIn("authentication unavailable", message)
        self.assertIn("no result file", message)


if __name__ == "__main__":
    unittest.main()
