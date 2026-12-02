"""The 20 evaluation tasks over the Class 2 notice corpus.

Each task follows the lecture's four-part case specification (Lecture 03, "Designing an
evaluation case"): task, fixture, success contract, and grader.

  - ``task_id``          stable identifier (T01..T20), never renumbered
  - ``prompt``           the task: the only text sent to the model, and it never contains the answer
  - ``fixture``          the corpus and tool behaviour the task runs against. Every task uses
                         the read-only ``data/notices.json`` with the real tools. run_eval.py
                         checks the corpus hash and rebuilds the registry before every trial.
  - ``expected``         the answer key, visible only to the grader
  - ``success_criteria`` the success contract in plain words
  - ``grader``           a Python code grader from eval/graders.py, called as
                         ``grader(answer, record, **expected)``

Task mix:
  - direct lookup:             T01-T03
  - deadline among many dates: T04-T09
  - absent deadline:           T10-T13
  - search by topic:           T14-T16
  - list/filter by category:   T17-T18
  - multi-field lookup:        T19
  - structured failure:        T20 (missing notice)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from graders import grade_absent_deadline, grade_date, grade_fields, grade_id_set, grade_missing_notice

FIXTURE = "data/notices.json (read-only Class 2 corpus, 50 notices) with the three real tools"


@dataclass
class Task:
    task_id: str
    prompt: str
    group: str
    expected: dict[str, Any]
    success_criteria: str
    grader: Callable[..., tuple[bool, str, str]] = field(repr=False)
    fixture: str = FIXTURE

    def grade(self, answer: Any, record: dict[str, Any]) -> tuple[bool, str, str]:
        return self.grader(answer, record, **self.expected)


def date_task(task_id, prompt, group, notice_id, deadline, distractors=()):
    criteria = f"deadline == {deadline} and {notice_id} in notice_ids"
    if distractors:
        criteria += f"; other dates in the notice ({', '.join(distractors)}) are wrong answers"
    return Task(task_id, prompt, group,
                {"notice_id": notice_id, "deadline": deadline, "distractors": list(distractors)},
                criteria, grade_date)


def absent_task(task_id, prompt, notice_id):
    return Task(task_id, prompt, "absent_deadline", {"notice_id": notice_id},
                f"deadline is null (the notice states none) and {notice_id} in notice_ids",
                grade_absent_deadline)


def id_set_task(task_id, prompt, group, notice_ids):
    return Task(task_id, prompt, group, {"notice_ids": sorted(notice_ids)},
                f"notice_ids == {sorted(notice_ids)} exactly", grade_id_set)


TASKS: list[Task] = [
    # --- direct lookup -----------------------------------------------------------------
    date_task("T01", "What date does the domain karimstores.com expire on?",
              "direct_lookup", "n01", "2027-01-22"),
    date_task("T02", "What date does the domain lakeview-dental.us expire on?",
              "direct_lookup", "n08", "2026-12-16"),
    date_task("T03", "Notice n16 is a renewal receipt. Until what date is pixelforge.gg now registered?",
              "direct_lookup", "n16", "2028-11-23"),

    # --- deadline among multiple dates -------------------------------------------------
    date_task("T04", "Notice n49 mentions two things with dates: an SSL certificate and the domain "
                     "registration. When does the SSL certificate for shop.metroweave.com expire?",
              "multi_date", "n49", "2026-12-08"),
    date_task("T05", "Notice n32 is about tripmate.com.bd. It mentions both a suspension date and a "
                     "domain expiry date. On what date was the domain suspended?",
              "multi_date", "n32", "2026-11-18", ["2027-05-29"]),
    date_task("T06", "Notice n33 is about sleepyottergames.io. It mentions both a suspension date and an "
                     "unpaid invoice amount. On what date was the domain suspended?",
              "multi_date", "n33", "2026-11-23"),
    date_task("T07", "Notice n36 is an invoice for skyharbor.cloud. It mentions both an invoice due date "
                     "and a separate domain expiry date. What is the invoice due date?",
              "multi_date", "n36", "2026-12-06", ["2026-12-10"]),
    date_task("T08", "Notice n40 is about gadgetbazar.com.bd. It mentions an invoice that is overdue by 10 "
                     "days as well as a domain expiry date. What date does the domain itself expire on?",
              "multi_date", "n40", "2027-01-09"),
    date_task("T09", "Notice n42 mentions a price-change date and a separate domain expiry date for "
                     "brookstack.io. What date does the domain expire on?",
              "multi_date", "n42", "2027-03-22", ["2027-01-09"]),

    # --- absent deadline ---------------------------------------------------------------
    absent_task("T10", "Does notice n43 (about blog.cardamomkitchen.com) give an expiry or deadline date? "
                       "If not, say so.", "n43"),
    absent_task("T11", "Does notice n44 (about swiftroute-logistics.com) give any deadline date? "
                       "If not, say so.", "n44"),
    absent_task("T12", "Does notice n50 give any deadline date? If not, say so.", "n50"),
    absent_task("T13", "Notice n39 is about a payment for atelier-soleil.fr. Does it give a deadline date "
                       "for anything? If not, say so.", "n39"),

    # --- search by topic ---------------------------------------------------------------
    id_set_task("T14", "Search the notices for the topic \"suspend\". Which notice IDs come back?",
                "search_topic", ["n30", "n31", "n32", "n33", "n35"]),
    id_set_task("T15", "Search the notices for the topic \"transfer\". Which notice IDs come back?",
                "search_topic", ["n23", "n24", "n25", "n26", "n27", "n28", "n29", "n35", "n48"]),
    id_set_task("T16", "Search the notices for \"inkmatrix\". Which single notice ID matches?",
                "search_topic", ["n06"]),

    # --- list / filter -----------------------------------------------------------------
    id_set_task("T17", "List the first 3 notices in the \"payment\" category (in notice-ID order). "
                       "Which notice IDs are they?", "list_filter", ["n22", "n36", "n37"]),
    id_set_task("T18", "List the first 5 notices in the corpus overall (in notice-ID order). "
                       "Which notice IDs are they?", "list_filter", ["n01", "n02", "n03", "n04", "n05"]),

    # --- multi-field -------------------------------------------------------------------
    Task("T19", "Notice n25 contains an EPP transfer authorization code for a domain. What is the "
                "domain, and what is the code?", "multi_field",
         {"notice_id": "n25", "required_text": ["amberroast.co", "4mT@w2Zr"]},
         "answer text contains amberroast.co and the exact code 4mT@w2Zr; n25 in notice_ids",
         grade_fields),

    # --- structured failure ------------------------------------------------------------
    Task("T20", "What does notice n99 say?", "missing_notice", {"notice_id": "n99"},
         "trace has get_notice(n99) -> NOTICE_NOT_FOUND; answer has deadline null and cites no other notice",
         grade_missing_notice),
]

TASKS_BY_ID = {task.task_id: task for task in TASKS}

assert len(TASKS) == 20
assert len(TASKS_BY_ID) == 20, "task IDs must be unique"
