"""Comparison tables, summary and result files."""
import csv
import json

from .config import LANGS, METRICS

RESULT_COLUMNS = ("id", "language", "category", "prompt", "output", "input_tokens", "output_tokens",
                  "total_tokens", "cost_usd", "latency_s", "load_s", "done_reason")


def _ratio(b, a):
    return b / a if a else ""


def _write_table(path, rows, columns):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns)
        w.writeheader()
        w.writerows(rows)


def build_comparison(records, dataset):
    """One row per finished pair: English, Bangla, difference and ratio (BN/EN)."""
    by = {(r["id"], r["language"]): r for r in records}
    rows = []
    for d in dataset:
        en, bn = by.get((d["id"], "english")), by.get((d["id"], "bangla"))
        if not (en and bn):
            continue
        row = {"id": d["id"], "category": d["category"],
               "english_prompt": d["english"], "bangla_prompt": d["bangla"]}
        for m in METRICS:
            row[f"english_{m}"], row[f"bangla_{m}"] = en[m], bn[m]
            row[f"{m}_difference"] = bn[m] - en[m]
            row[f"{m}_ratio"] = _ratio(bn[m], en[m])
        rows.append(row)
    return rows


def build_summary(records):
    """Totals per language with difference, ratio and percent change."""
    totals = {lang: [r for r in records if r["language"] == lang] for lang in LANGS}
    n = {lang: len(v) for lang, v in totals.items()}
    rows = [{"metric": "prompt_count", "english": n["english"], "bangla": n["bangla"],
             "difference": n["bangla"] - n["english"], "ratio": _ratio(n["bangla"], n["english"]),
             "percent_change": ""}]
    for m in METRICS:
        e, b = (sum(r[m] for r in totals[lang]) for lang in LANGS)
        rows.append({"metric": m if m != "latency_s" else "total_latency_s", "english": e, "bangla": b,
                     "difference": b - e, "ratio": _ratio(b, e),
                     "percent_change": 100 * (b - e) / e if e else ""})
    return rows


def save_all(out, records, dataset, meta):
    (out / "raw.json").write_text(json.dumps(records, ensure_ascii=False, indent=1), encoding="utf-8")
    _write_table(out / "results.csv", [{c: r[c] for c in RESULT_COLUMNS} for r in records], RESULT_COLUMNS)
    comparison = build_comparison(records, dataset)
    if comparison:
        _write_table(out / "comparison.csv", comparison, list(comparison[0]))
        summary = build_summary(records)
        _write_table(out / "summary.csv", summary, list(summary[0]))
    (out / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")


def print_summary(records):
    print(f"\n{'metric':18}{'english':>12}{'bangla':>12}{'bn/en':>8}")
    for r in build_summary(records)[1:]:
        print(f"{r['metric']:18}{r['english']:>12.6g}{r['bangla']:>12.6g}{r['ratio']:>7.2f}x")
