"""Runs every prompt pair through the model, saving and resuming as it goes."""
import json
import platform
import sys
import time
from datetime import datetime, timezone

from . import llm
from .config import LANGS, PRICE_IN, PRICE_OUT, SYSTEM_PROMPT
from .report import save_all


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _load_previous(out, data_hash, model, options):
    """Records of a saved run, only if dataset, model and options all match."""
    meta_path, raw_path = out / "metadata.json", out / "raw.json"
    if meta_path.exists() and raw_path.exists():
        prev = json.loads(meta_path.read_text(encoding="utf-8"))
        if (prev.get("dataset_sha256"), prev.get("model"), prev.get("options")) == (data_hash, model, options):
            records = json.loads(raw_path.read_text(encoding="utf-8"))
            print(f"Resuming: {len(records)} calls already done")
            return records
    return []


def _measure(host, model, options, overhead, pair, lang):
    """Call the model for one prompt and return its record."""
    prompt = pair[lang]
    raw = llm.chat(host, model, prompt, options)
    n_in, n_out = raw["prompt_eval_count"], raw["eval_count"]
    if n_in <= overhead:
        raise RuntimeError(f"id {pair['id']} {lang}: input tokens {n_in} <= overhead {overhead}"
                           " (prompt cache hit?)")
    return {
        "id": pair["id"], "language": lang, "category": pair["category"], "prompt": prompt,
        "output": raw["message"]["content"], "input_tokens": n_in, "output_tokens": n_out,
        "total_tokens": n_in + n_out,
        "cost_usd": (n_in * PRICE_IN + n_out * PRICE_OUT) / 1e6,
        # inference time only; model load is reported separately
        "latency_s": round((raw["total_duration"] - raw.get("load_duration", 0)) / 1e9, 3),
        "load_s": round(raw.get("load_duration", 0) / 1e9, 3),
        "done_reason": raw.get("done_reason", ""),
    }


def run(host, model, dataset, data_hash, out, options, fresh=False):
    """Run the experiment. Returns (records, status): complete, interrupted or failed."""
    llm.ensure_model(host, model)
    # template overhead (system prompt + chat template): an empty user message. Also a sanity floor.
    overhead = llm.chat(host, model, "", {**options, "num_predict": 1})["prompt_eval_count"]

    records = [] if fresh else _load_previous(out, data_hash, model, options)
    done = {(r["id"], r["language"]) for r in records}

    meta = {"model": model, "ollama_version": llm.version(host),
            "options": options, "system_prompt": SYSTEM_PROMPT, "template_overhead_tokens": overhead,
            "dataset_sha256": data_hash, "pairs": len(dataset), "status": "running",
            "started_utc": _now(),
            "python": platform.python_version(), "platform": platform.platform(),
            "price_usd_per_million": {"input": PRICE_IN, "output": PRICE_OUT}}
    t0 = time.perf_counter()
    try:
        for i, pair in enumerate(dataset):
            # alternate who goes first so neither language always gets the warmer model
            for lang in (LANGS if i % 2 == 0 else LANGS[::-1]):
                if (pair["id"], lang) in done:
                    continue
                records.append(_measure(host, model, options, overhead, pair, lang))
                save_all(out, records, dataset, {**meta, "calls_completed": len(records)})
            print(f"[{i + 1}/{len(dataset)}] id {pair['id']}", flush=True)
        meta["status"] = "complete"
    except KeyboardInterrupt:
        meta["status"] = "interrupted"
        print("\nStopped. Progress is saved; run again to resume.")
    except Exception as e:
        meta["status"] = "failed"
        meta["error"] = str(e)
        print(f"\nFailed: {e}", file=sys.stderr)
    finally:
        meta.update(calls_completed=len(records), elapsed_s=round(time.perf_counter() - t0, 1),
                    finished_utc=_now())
        if records:
            save_all(out, records, dataset, meta)
    return records, meta["status"]
