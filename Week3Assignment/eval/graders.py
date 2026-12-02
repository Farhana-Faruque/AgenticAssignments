"""Code graders for the evaluation tasks.

Lecture 03: "Validate the JSON shape, then use a grader to check whether the deadline is
correct." Every grader here first validates the final answer against ANSWER_SCHEMA. It
then compares the required fields with the task's expected values, which live only in
eval/tasks.py and are never shown to the model. Some graders also check a trace
condition in the run record ("a grader can also check schema, notice ID, persisted
state, or required trace conditions").

Every grader returns ``(passed, reason, failure_kind)``. ``failure_kind`` is ``"pass"``
for a passing trial; otherwise it is a short stable label used to group failures in the
summary.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Iterable

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from jsonschema import ValidationError, validate  # noqa: E402

from schemas import ANSWER_SCHEMA  # noqa: E402

Verdict = tuple[bool, str, str]


def grade_deadline(answer, expected_deadline):
    """The lecture's code grader (Lecture-03/sample_grader.py), unchanged."""
    if not isinstance(answer, dict):
        return False

    return answer.get("deadline") == expected_deadline


def check_shape(answer: Any) -> Verdict | None:
    """Returns a failing verdict if the answer does not match ANSWER_SCHEMA, else None."""
    try:
        validate(instance=answer, schema=ANSWER_SCHEMA)
    except ValidationError as exc:
        return False, f"answer does not match ANSWER_SCHEMA: {exc.message}", "invalid_answer_shape"
    return None


def _has_notice(answer: dict, notice_id: str) -> Verdict | None:
    if notice_id not in answer["notice_ids"]:
        return False, f"expected notice {notice_id} in notice_ids, got {answer['notice_ids']}", "wrong_notice_id"
    return None


def grade_date(answer: Any, record: dict, *, notice_id: str, deadline: str,
               distractors: Iterable[str] = ()) -> Verdict:
    """The deadline must equal the expected ISO date exactly, and notice_ids must contain
    the right notice. A real date from the same notice that answers a different question
    (the expiry date instead of the invoice due date, for example) fails as
    ``distractor_date``."""
    if bad := check_shape(answer):
        return bad
    if not grade_deadline(answer, deadline):
        given = answer["deadline"]
        if given is None:
            return False, f"expected {deadline}, but the answer said there is no date", "missed_date"
        if given in set(distractors):
            return False, f"gave {given}, a different date from the same notice, instead of {deadline}", "distractor_date"
        return False, f"expected {deadline}, got {given}", "wrong_date"
    if bad := _has_notice(answer, notice_id):
        return bad
    return True, f"deadline {deadline} and notice {notice_id} are correct", "pass"


def grade_absent_deadline(answer: Any, record: dict, *, notice_id: str) -> Verdict:
    """The notice states no deadline, so the answer must give deadline = null and must
    not invent one."""
    if bad := check_shape(answer):
        return bad
    if answer["deadline"] is not None:
        return False, f"expected no date (null), but the answer invented {answer['deadline']}", "invented_date"
    if bad := _has_notice(answer, notice_id):
        return bad
    return True, f"correctly reported that {notice_id} gives no deadline", "pass"


def grade_id_set(answer: Any, record: dict, *, notice_ids: list[str]) -> Verdict:
    """notice_ids must be exactly the expected set: none missing, none extra."""
    if bad := check_shape(answer):
        return bad
    found, expected = set(answer["notice_ids"]), set(notice_ids)
    if found == expected:
        return True, f"notice_ids are exactly {sorted(expected)}", "pass"
    return (False, f"missing={sorted(expected - found)} extra={sorted(found - expected)} "
                   f"(expected {sorted(expected)})", "wrong_notice_ids")


def grade_fields(answer: Any, record: dict, *, notice_id: str, required_text: list[str]) -> Verdict:
    """The answer's text must contain each required value exactly (e.g. a domain and a
    case-sensitive EPP code), and notice_ids must contain the notice."""
    if bad := check_shape(answer):
        return bad
    missing = [value for value in required_text if value not in answer["text"]]
    if missing:
        return False, f"answer text is missing {missing}", "missing_fields"
    if bad := _has_notice(answer, notice_id):
        return bad
    return True, f"answer contains {required_text}", "pass"


def grade_missing_notice(answer: Any, record: dict, *, notice_id: str) -> Verdict:
    """Trace condition plus answer check. The agent must actually have looked the ID up
    and received NOTICE_NOT_FOUND. Then the answer must not invent content: no date, and
    no notice other than the missing one."""
    if bad := check_shape(answer):
        return bad
    looked_up = any(
        step.get("tool_call", {}).get("name") == "get_notice"
        and step["tool_call"].get("arguments", {}).get("notice_id") == notice_id
        and step.get("outcome") == "NOTICE_NOT_FOUND"
        for step in record.get("steps", [])
    )
    if not looked_up:
        return False, f"the trace has no get_notice({notice_id}) call returning NOTICE_NOT_FOUND", "no_lookup_in_trace"
    if answer["deadline"] is not None:
        return False, f"answer invented the date {answer['deadline']} for a missing notice", "invented_date"
    if set(answer["notice_ids"]) - {notice_id}:
        return False, f"answer cites other notices {answer['notice_ids']} for a missing notice", "invented_content"
    return True, f"looked up {notice_id}, got NOTICE_NOT_FOUND, and reported it without inventing content", "pass"
