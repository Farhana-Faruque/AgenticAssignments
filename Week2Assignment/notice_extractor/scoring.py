"""Score run files against data/answer_key.json.

Per run we report:
  json_valid_rate    output parses as a JSON object
  schema_valid_rate  parses AND passes schema v1 AND was not cut off (done_reason != "length")
  invalid_rate       1 - schema_valid_rate
  field_accuracy     correct fields / (calls x 7); an invalid output scores 0 on every field
  per-field and per-notice-type accuracy
Extra keys are ignored for accuracy (the schema allows them) but counted. Nothing is retried
or repaired, except that a surrounding ``` code fence is stripped.
"""
import json
import re
import statistics
from collections import defaultdict

from jsonschema import Draft202012Validator

from .config import ANSWER_KEY_PATH, FIELDS, SCHEMA_PATH, load_json, read_jsonl
from .llm import notional_cost

SCHEMA = load_json(SCHEMA_PATH)
KEY = load_json(ANSWER_KEY_PATH)
VALIDATOR = Draft202012Validator(SCHEMA)
FENCE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL)


def parse(raw):
    """Return the parsed JSON object (dict) or None."""
    text = raw.strip()
    m = FENCE.match(text)
    if m:
        text = m.group(1)
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None
    return obj if isinstance(obj, dict) else None


def _normalise_name(value):
    return " ".join(str(value).casefold().split())


def field_equal(name, got, want):
    if want is None or got is None:
        return got is None and want is None
    if name == "amount_due":
        return isinstance(got, (int, float)) and not isinstance(got, bool) and abs(got - want) < 0.005
    if name == "action_required":
        return got is want
    if name == "registrar":
        return _normalise_name(got) == _normalise_name(want)
    if name == "domain":
        return str(got).strip().lower() == want
    return got == want


def score_record(rec, key=KEY):
    obj = parse(rec["raw"])
    truncated = rec.get("done_reason") == "length"
    schema_ok = obj is not None and not any(VALIDATOR.iter_errors(obj))
    valid = schema_ok and not truncated
    want = key[rec["id"]]
    correct = {f: bool(valid and field_equal(f, obj.get(f), want[f])) for f in FIELDS}
    extra = len(set(obj) - set(SCHEMA["properties"])) if obj else 0
    return {"id": rec["id"], "type": want["notice_type"], "json_valid": obj is not None,
            "valid": valid, "truncated": truncated, "extra_keys": extra, "correct": correct}


def load_cache(path):
    """Measured cached tokens per (method, run, id); empty if the log step was not done."""
    if not path.exists():
        return {}
    return {(c["method"], c["run"], c["id"]): c["cached_tokens"] for c in read_jsonl(path)}


def score_run(path, cache):
    recs = read_jsonl(path)
    scored = [score_record(r) for r in recs]
    n = len(scored)
    by_type = defaultdict(list)
    for s in scored:
        by_type[s["type"]].append(sum(s["correct"].values()) / len(FIELDS))
    cached = [cache.get((r["method"], r["run"], r["id"]), 0) for r in recs]
    return {
        "file": path.name, "calls": n,
        "json_valid_rate": sum(s["json_valid"] for s in scored) / n,
        "schema_valid_rate": sum(s["valid"] for s in scored) / n,
        "invalid_rate": 1 - sum(s["valid"] for s in scored) / n,
        "field_accuracy": sum(sum(s["correct"].values()) for s in scored) / (n * len(FIELDS)),
        "per_field": {f: sum(s["correct"][f] for s in scored) / n for f in FIELDS},
        "per_type": {t: statistics.mean(v) for t, v in sorted(by_type.items())},
        "truncated": sum(s["truncated"] for s in scored),
        "extra_keys": sum(s["extra_keys"] for s in scored),
        "cost_usd": sum(r["cost_usd"] for r in recs),
        "cost_with_cache_usd": sum(notional_cost(r["prompt_tokens"], r["completion_tokens"], c)
                                   for r, c in zip(recs, cached)),
        "cached_tokens": sum(cached), "prompt_tokens": sum(r["prompt_tokens"] for r in recs),
        "seconds": sum(r["seconds"] for r in recs),
        "invalid_ids": [s["id"] for s in scored if not s["valid"]],
    }
