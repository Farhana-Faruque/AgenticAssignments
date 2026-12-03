"""Extract the notices with two methods (prompt-only vs grammar-constrained), N runs each.

Both methods use the same model, prompt, temperature and token limit; run k uses seed k for both.
Writes <out>/<method>_run<k>.jsonl (raw model output + ledger). Resumable.
"""
import json

from .config import METHODS, NOTICES_PATH, SCHEMA_PATH, SETTINGS, load_json, read_jsonl
from .llm import OllamaChat
from .prompts import SYSTEM_PROMPT


def extract_one(llm, notice, method, schema):
    messages = [{"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": notice["text"]}]
    raw = llm.chat(messages, format=schema if method == "grammar" else None)
    return {"id": notice["id"], "method": method, "raw": raw, **llm.ledger[-1]}


def run_extraction(out_dir, runs, limit=None):
    schema = load_json(SCHEMA_PATH)
    notices = load_json(NOTICES_PATH)
    notices = notices[:limit] if limit else notices
    out_dir.mkdir(parents=True, exist_ok=True)

    for run in range(1, runs + 1):
        for method in METHODS:
            llm = OllamaChat(SETTINGS["model"], temperature=SETTINGS["temperature"], seed=run,
                             num_ctx=SETTINGS["num_ctx"], num_predict=SETTINGS["num_predict"])
            path = out_dir / f"{method}_run{run}.jsonl"
            done = {r["id"] for r in read_jsonl(path)} if path.exists() else set()
            with path.open("a", encoding="utf-8") as f:
                for notice in notices:
                    if notice["id"] in done:
                        continue
                    rec = {"run": run, "seed": run, **extract_one(llm, notice, method, schema)}
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    f.flush()
                    print(f"run {run} {method:7} {notice['id']} {rec['seconds']:5.1f}s "
                          f"{rec['done_reason']}", flush=True)
