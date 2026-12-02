"""Tests for the code graders and the 20-task answer key. No model is needed.

Run with: python -m unittest -v tests.test_graders
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))

from corpus import DEFAULT_CORPUS  # noqa: E402
from graders import (  # noqa: E402
    grade_absent_deadline, grade_date, grade_deadline, grade_fields, grade_id_set, grade_missing_notice,
)
from tasks import TASKS, TASKS_BY_ID  # noqa: E402
from tools import TOOLS  # noqa: E402

MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
          "september", "october", "november", "december"]


def answer(notice_ids, deadline, text="answer"):
    return {"notice_ids": notice_ids, "deadline": deadline, "text": text}


def dates_in(text: str) -> set[str]:
    """Every '22 January 2027', 'Dec 16, 2026' or '2027-01-22' date in a notice, as ISO strings."""
    found = set(re.findall(r"\b\d{4}-\d{2}-\d{2}\b", text))
    month_number = {name[:3]: i + 1 for i, name in enumerate(MONTHS)}
    day_month_year = re.findall(r"\b(\d{1,2}) ([A-Za-z]+) (\d{4})\b", text)
    month_day_year = [(d, m, y) for m, d, y in re.findall(r"\b([A-Za-z]+)\.? (\d{1,2}),? (\d{4})\b", text)]
    for day, month, year in day_month_year + month_day_year:
        number = month_number.get(month.lower()[:3]) if month.lower()[:3] in month_number else None
        if number and (month.lower() in MONTHS or len(month) == 3):
            found.add(f"{year}-{number:02d}-{int(day):02d}")
    return found


class LectureGraderTests(unittest.TestCase):
    def test_lecture_examples(self):
        self.assertTrue(grade_deadline({"deadline": "2026-12-08"}, "2026-12-08"))
        self.assertFalse(grade_deadline({"deadline": "2026-11-23"}, "2026-12-08"))
        self.assertFalse(grade_deadline("2026-12-08", "2026-12-08"))


class DateGraderTests(unittest.TestCase):
    kwargs = {"notice_id": "n36", "deadline": "2026-12-06", "distractors": ["2026-12-10"]}

    def test_correct_deadline_and_notice_passes(self):
        self.assertEqual(grade_date(answer(["n36"], "2026-12-06"), {}, **self.kwargs)[2], "pass")

    def test_right_format_wrong_date_fails(self):
        # the date of a different event in the same notice, in the correct ISO format
        self.assertEqual(grade_date(answer(["n36"], "2026-12-10"), {}, **self.kwargs)[2], "distractor_date")
        self.assertEqual(grade_date(answer(["n36"], "2026-12-05"), {}, **self.kwargs)[2], "wrong_date")

    def test_null_deadline_wrong_notice_and_bad_shape_fail(self):
        self.assertEqual(grade_date(answer(["n36"], None), {}, **self.kwargs)[2], "missed_date")
        self.assertEqual(grade_date(answer(["n37"], "2026-12-06"), {}, **self.kwargs)[2], "wrong_notice_id")
        self.assertEqual(grade_date({"deadline": "2026-12-06"}, {}, **self.kwargs)[2], "invalid_answer_shape")
        self.assertEqual(grade_date(answer(["n36"], "6 December 2026"), {}, **self.kwargs)[2],
                         "invalid_answer_shape")


class OtherGraderTests(unittest.TestCase):
    def test_absent_deadline(self):
        self.assertTrue(grade_absent_deadline(answer(["n43"], None), {}, notice_id="n43")[0])
        self.assertEqual(grade_absent_deadline(answer(["n43"], "2027-01-09"), {}, notice_id="n43")[2],
                         "invented_date")

    def test_id_set_must_be_exact(self):
        expected = {"notice_ids": ["n22", "n36", "n37"]}
        self.assertTrue(grade_id_set(answer(["n37", "n22", "n36"], None), {}, **expected)[0])
        self.assertFalse(grade_id_set(answer(["n22", "n36"], None), {}, **expected)[0])
        self.assertFalse(grade_id_set(answer(["n22", "n36", "n37", "n38"], None), {}, **expected)[0])

    def test_fields_are_case_sensitive(self):
        kwargs = {"notice_id": "n25", "required_text": ["amberroast.co", "4mT@w2Zr"]}
        self.assertTrue(grade_fields(answer(["n25"], None, "amberroast.co: 4mT@w2Zr"), {}, **kwargs)[0])
        self.assertFalse(grade_fields(answer(["n25"], None, "amberroast.co: 7XK#P9LQ"), {}, **kwargs)[0])

    def test_missing_notice_requires_trace_condition(self):
        good_trace = {"steps": [{"step": 1, "decision": "tool_call", "outcome": "NOTICE_NOT_FOUND",
                                 "tool_call": {"type": "tool_call", "id": "call_1", "name": "get_notice",
                                               "arguments": {"notice_id": "n99"}}}]}
        reply = answer([], None, "Notice n99 does not exist.")
        self.assertTrue(grade_missing_notice(reply, good_trace, notice_id="n99")[0])
        self.assertEqual(grade_missing_notice(reply, {"steps": []}, notice_id="n99")[2], "no_lookup_in_trace")
        self.assertEqual(grade_missing_notice(answer(["n01"], None), good_trace, notice_id="n99")[2],
                         "invented_content")


class AnswerKeyTests(unittest.TestCase):
    """The expected values in eval/tasks.py must actually be true of the corpus."""

    def test_twenty_tasks_with_four_part_specification(self):
        self.assertEqual(len(TASKS), 20)
        for task in TASKS:
            with self.subTest(task=task.task_id):
                self.assertTrue(task.prompt and task.fixture and task.success_criteria)
                self.assertTrue(callable(task.grader))

    def test_expected_dates_are_not_in_prompts(self):
        for task in TASKS:
            deadline = task.expected.get("deadline")
            if deadline:
                self.assertNotIn(deadline, task.prompt, task.task_id)
                self.assertNotIn(deadline, dates_in(task.prompt), task.task_id)

    def test_expected_dates_and_distractors_appear_in_the_notice(self):
        for task in TASKS:
            if "deadline" in task.expected:
                with self.subTest(task=task.task_id):
                    dates = dates_in(DEFAULT_CORPUS.get(task.expected["notice_id"])["text"])
                    self.assertIn(task.expected["deadline"], dates)
                    self.assertTrue(set(task.expected["distractors"]) <= dates)

    def test_absent_deadline_notices_contain_no_dates(self):
        for task in TASKS:
            if task.group == "absent_deadline":
                notice = DEFAULT_CORPUS.get(task.expected["notice_id"])
                self.assertEqual(dates_in(notice["text"]), set(), task.task_id)

    def test_search_and_list_tasks_match_the_real_tools(self):
        actual = {
            "T14": TOOLS["search_notices"].function(query="suspend"),
            "T15": TOOLS["search_notices"].function(query="transfer"),
            "T16": TOOLS["search_notices"].function(query="inkmatrix"),
            "T17": TOOLS["list_notices"].function(limit=3, category="payment"),
            "T18": TOOLS["list_notices"].function(limit=5),
        }
        for task_id, result in actual.items():
            with self.subTest(task=task_id):
                self.assertEqual(sorted(r["notice_id"] for r in result["results"]),
                                 TASKS_BY_ID[task_id].expected["notice_ids"])

    def test_multi_field_and_missing_notice_keys(self):
        text = DEFAULT_CORPUS.get("n25")["text"]
        for value in TASKS_BY_ID["T19"].expected["required_text"]:
            self.assertIn(value, text)
        self.assertIsNone(DEFAULT_CORPUS.get("n99"))


if __name__ == "__main__":
    unittest.main()
