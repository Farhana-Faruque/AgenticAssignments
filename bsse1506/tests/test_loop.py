"""Exercises the real loop.py against a scripted model -- no network access, no model
weights. Run with:

    python -m unittest -v tests.test_loop

(run from the Notice-Agent-master directory, see README.md for setup).
"""

from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from loop import run_loop  # noqa: E402
from tools import build_registry  # noqa: E402


class ScriptedModel:
    """A fake ModelFn: returns prepared replies in order and snapshots every request."""

    def __init__(self, replies: list[str], usage: dict[str, int] | None = None):
        self.replies = list(replies)
        self.requests: list[list[dict[str, str]]] = []
        self.usage = usage or {"prompt": 1, "completion": 1}

    def __call__(self, messages: list[dict[str, str]]) -> tuple[str, dict[str, int]]:
        self.requests.append(copy.deepcopy(messages))
        if not self.replies:
            raise AssertionError("ScriptedModel ran out of scripted replies")
        return self.replies.pop(0), dict(self.usage)


class MalformedReplyTests(unittest.TestCase):
    def test_missing_required_argument_is_malformed_and_handler_never_runs(self):
        registry = build_registry()
        calls: list[dict] = []
        real_func = registry["get_notice"].func
        registry["get_notice"].func = lambda args: calls.append(args) or real_func(args)

        model = ScriptedModel(['{"tool": "get_notice", "args": {}}'])
        result = run_loop("t-malformed", "What does notice n01 say?", model, registry=registry)

        self.assertEqual(result.status, "malformed_reply")
        self.assertEqual(calls, [])  # the handler must never have been dispatched
        self.assertEqual(len(model.requests), 1)

    def test_unknown_tool_name_is_malformed(self):
        model = ScriptedModel(['{"tool": "delete_notice", "args": {}}'])
        result = run_loop("t-unknown-tool", "Delete n01.", model)
        self.assertEqual(result.status, "malformed_reply")

    def test_non_json_reply_is_malformed(self):
        model = ScriptedModel(["sure, let me check that for you"])
        result = run_loop("t-non-json", "What does notice n01 say?", model)
        self.assertEqual(result.status, "malformed_reply")


class ToolExceptionRecoveryTests(unittest.TestCase):
    def test_timeout_then_success_is_forwarded_and_recovered(self):
        registry = build_registry()
        lookups: list[dict] = []
        notice_text = "Dear customer, your domain karimstores.com will expire on 22 January 2027."

        def flaky_lookup(args: dict) -> dict:
            lookups.append(args)
            if len(lookups) == 1:
                raise TimeoutError("notice service timed out")
            return {"ok": True, "notice_id": "n01", "title": "karimstores.com — expiry",
                     "category": "expiry", "text": notice_text}

        registry["get_notice"].func = flaky_lookup
        model = ScriptedModel([
            '{"tool": "get_notice", "args": {"notice_id": "n01"}}',
            '{"tool": "get_notice", "args": {"notice_id": "n01"}}',
            '{"final": "It expires on 2027-01-22."}',
        ])

        result = run_loop("t-exception", "When does n01 expire?", model, registry=registry, max_steps=5)

        self.assertEqual(result.status, "completed")
        self.assertEqual(result.final_answer, "It expires on 2027-01-22.")
        self.assertEqual(len(result.tool_calls), 2)
        self.assertEqual(len(lookups), 2)

        # the model must actually have been shown the timeout, then the real notice text
        self.assertEqual(model.requests[1][-1]["role"], "tool")
        first_observation = json.loads(model.requests[1][-1]["content"])["observation"]
        self.assertFalse(first_observation["ok"])
        self.assertEqual(first_observation["error"]["type"], "TimeoutError")

        second_observation = json.loads(model.requests[2][-1]["content"])["observation"]
        self.assertTrue(second_observation["ok"])
        self.assertIn("2027", second_observation["text"])


class StepCapTests(unittest.TestCase):
    def test_step_cap_stops_before_final_reply_is_used(self):
        model = ScriptedModel([
            '{"tool": "list_notices", "args": {"limit": 3}}',
            '{"tool": "list_notices", "args": {"limit": 3}}',
            '{"final": "unused"}',
        ])
        result = run_loop("t-stepcap", "List some notices.", model, max_steps=2)

        self.assertEqual(result.status, "step_limit")
        self.assertEqual(result.steps, 2)
        self.assertEqual(len(model.requests), 2)
        self.assertIsNone(result.final_answer)
        self.assertEqual(model.replies, ['{"final": "unused"}'])


class HappyPathTests(unittest.TestCase):
    def test_search_then_get_then_final_answer(self):
        model = ScriptedModel([
            '{"tool": "search_notices", "args": {"query": "inkmatrix"}}',
            '{"tool": "get_notice", "args": {"notice_id": "n06"}}',
            '{"final": "inkmatrix.dev expires on 2027-04-26 (n06)."}',
        ])
        result = run_loop("t-happy", "When does inkmatrix.dev expire?", model)

        self.assertEqual(result.status, "completed")
        self.assertEqual(result.steps, 3)
        self.assertEqual(len(result.tool_calls), 2)
        self.assertIn("2027-04-26", result.final_answer)

    def test_missing_notice_is_a_structured_failure_the_agent_can_report(self):
        model = ScriptedModel([
            '{"tool": "get_notice", "args": {"notice_id": "n99"}}',
            '{"final": "There is no notice n99 in the corpus."}',
        ])
        result = run_loop("t-missing", "What does notice n99 say?", model)

        self.assertEqual(result.status, "completed")
        self.assertEqual(len(result.tool_calls), 1)
        self.assertFalse(result.tool_calls[0].observation["ok"])
        self.assertEqual(result.tool_calls[0].observation["error"]["type"], "missing_notice")

        # the structured error must reach the model before it writes its final answer
        observation = json.loads(model.requests[1][-1]["content"])["observation"]
        self.assertEqual(observation["error"]["type"], "missing_notice")


class RunRecordTests(unittest.TestCase):
    def test_tokens_are_summed_and_record_is_one_json_line(self):
        model = ScriptedModel([
            '{"tool": "get_notice", "args": {"notice_id": "n01"}}',
            '{"final": "2027-01-22 (n01)"}',
        ], usage={"prompt": 10, "completion": 3})
        result = run_loop("t-record", "When does karimstores.com expire?", model,
                          pricing={"prompt_per_token": 0.001, "completion_per_token": 0.002})
        record = result.to_json_record()
        self.assertEqual(record["tokens"], {"prompt": 20, "completion": 6, "total": 26})
        self.assertAlmostEqual(record["cost"], 0.032)
        line = json.dumps(record)
        self.assertNotIn("\n", line)
        self.assertEqual(json.loads(line)["status"], "completed")
        self.assertEqual([t["step"] for t in record["trace"]], [1, 2])

    def test_unavailable_usage_is_null_not_zero(self):
        model = ScriptedModel(['{"final": "n/a"}'], usage={"prompt": None, "completion": None})
        result = run_loop("t-null", "Anything?", model,
                          pricing={"prompt_per_token": 0.001, "completion_per_token": 0.002})
        self.assertEqual(result.tokens, {"prompt": None, "completion": None, "total": None})
        self.assertIsNone(result.cost)

    def test_no_pricing_means_null_cost(self):
        model = ScriptedModel(['{"final": "n/a"}'])
        self.assertIsNone(run_loop("t-nocost", "Anything?", model).cost)


if __name__ == "__main__":
    unittest.main()
