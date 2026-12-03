"""Aggregate the scored runs into summary.json and summary.md."""
import json
import statistics

from .config import FIELDS, METHODS
from .scoring import load_cache, score_run

RANGE_KEYS = ("json_valid_rate", "schema_valid_rate", "invalid_rate", "field_accuracy",
              "cost_usd", "cost_with_cache_usd", "seconds")


def mean_range(runs, key):
    v = [r[key] for r in runs]
    return {"mean": statistics.mean(v), "min": min(v), "max": max(v)}


def summarise(runs_dir):
    cache = load_cache(runs_dir / "prompt_cache.jsonl")
    out = {}
    for method in METHODS:
        runs = [score_run(p, cache) for p in sorted(runs_dir.glob(f"{method}_run*.jsonl"))]
        if runs:
            out[method] = {
                "runs": runs,
                **{k: mean_range(runs, k) for k in RANGE_KEYS},
                "per_field_mean": {f: statistics.mean(r["per_field"][f] for r in runs)
                                   for f in FIELDS},
                "per_type_mean": {t: statistics.mean(r["per_type"][t] for r in runs)
                                  for t in runs[0]["per_type"]},
            }
    return out


def _pct(s):
    return f"{s['mean']:.1%} ({s['min']:.1%}-{s['max']:.1%})"


def _usd(s):
    return f"${s['mean']:.4f} ({s['min']:.4f}-{s['max']:.4f})"


def markdown_table(summary):
    head = ("| Metric (mean, min-max over runs) | " + " | ".join(summary) + " |\n|---|"
            + "---|" * len(summary))
    rows = [("Valid JSON rate", lambda m: _pct(m["json_valid_rate"])),
            ("Schema-valid rate", lambda m: _pct(m["schema_valid_rate"])),
            ("Invalid rate", lambda m: _pct(m["invalid_rate"])),
            ("Field accuracy (invalid = 0)", lambda m: _pct(m["field_accuracy"])),
            ("Notional cost / run, no cache", lambda m: _usd(m["cost_usd"])),
            ("Notional cost / run, with measured cache hits",
             lambda m: _usd(m["cost_with_cache_usd"])),
            ("Seconds / run", lambda m: f"{m['seconds']['mean']:.0f}")]
    rows += [(f"  field: {f}", lambda m, f=f: f"{m['per_field_mean'][f]:.1%}") for f in FIELDS]
    types = next(iter(summary.values()))["per_type_mean"] if summary else {}
    rows += [(f"  type: {t}", lambda m, t=t: f"{m['per_type_mean'][t]:.1%}") for t in types]
    return head + "\n" + "\n".join(
        f"| {label} | " + " | ".join(cell(m) for m in summary.values()) + " |"
        for label, cell in rows)


def write_report(runs_dir, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = summarise(runs_dir)
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    table = markdown_table(summary)
    (out_dir / "summary.md").write_text(table + "\n", encoding="utf-8")
    print(table)
