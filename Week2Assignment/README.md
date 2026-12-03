# Week 2 assignment: structured output for domain-name notices

Extract 8 fields from 50 domain-name notices with a local `qwen2.5:3b` in two ways, prompt-only and
Ollama grammar-constrained (`format=<JSON Schema>`), 3 runs each, score both, and compute the
Qwen2.5-7B KV-cache size.

Python 3.10+. The only dependency is `jsonschema`.

## Run
```
pip install -r requirements.txt
ollama pull qwen2.5:3b

python main.py extract --runs 1 --limit 3 --out smoke   # smoke test (6 calls)
python main.py extract                                  # full: 2 methods x 3 runs x 50 = 300 calls
python main.py score                                    # writes results/summary.json and summary.md
python main.py kv-cache                                 # 8k and 32k tokens (or --tokens N ...)
python -m unittest
```

`extract` resumes: running it again skips the notices already saved. A full run takes the better
part of an hour or more on a CPU.

### Optional: measured prompt-cache hits
Start the Ollama server with `OLLAMA_DEBUG=1`, save its stderr to `ollama_server.log`, run the full
extraction, then:
```
python main.py cache-log ollama_server.log   # writes runs/prompt_cache.jsonl
python main.py score
```
Without this step, the "with cache" cost equals the "no cache" cost.

## Method
- Both methods use the same model, system prompt, `temperature` 0.3, `num_predict` 256 and `num_ctx`
  4096. Run k uses seed k for both. Only `grammar` sends the schema as `format`.
- 7 fields are scored (`schema_version` is a constant). An output that is not JSON, fails the schema
  or was cut off scores 0 on every field.
- Nothing is retried or repaired, except that a surrounding code fence is stripped.
- Schema v1 lets consumers ignore unknown fields. `tests/test_contract.py` checks which schema
  changes are additive and which are breaking.
- Cost is notional: $2.00 input, $0.50 cached input, $8.00 output per 1M tokens.

## Project layout
```
main.py              command-line entry point (extract, score, kv-cache, cache-log)
notice_extractor/
  config.py          paths, model settings, scored fields, prices
  prompts.py         system prompt
  llm.py             Ollama client and notional cost
  extract.py         the run loop: call, save, resume
  scoring.py         parse, validate and score one run
  report.py          summary.json and summary.md
  cache_log.py       prompt-cache hits from a server log
  kv_cache.py        KV-cache calculation
data/                50 notices and the answer key
schema/              JSON Schema v1
tests/               unit and contract tests
runs/, results/      created by `extract` and `score`
```

## Credit
Based on [tjadnan1520/agenticHW, week2_assignment1](https://github.com/tjadnan1520/agenticHW/tree/main/week2_assignment1).
The logic is the same; the code was reorganised into the layout above. The original's saved runs,
results and logs were not copied.
