# Assignment 2: English vs Bangla token cost

50 aligned English/Bangla prompt pairs (100 calls) are sent to a local `qwen2.5:3b` through Ollama.
For each call we record input tokens, output tokens, latency and a notional cost, then compare the languages.

Python 3.10+, standard library only. Token counts come from Ollama itself (`prompt_eval_count`, `eval_count`).

## Run
```
ollama pull qwen2.5:3b     # optional, the program pulls it if missing
python main.py             # all pairs
python main.py --limit 3   # smoke test (writes to the same folder as a full run, see below)
python main.py --fresh     # ignore a saved partial run
```
Options: `--model`, `--host`, `--data`, `--out`, `--num-predict` (default 128).

A run with `--limit` overwrites the files of a full run in the same folder.
Give it another folder to keep them: `python main.py --limit 3 --out smoke`.

## Method
- Fixed system prompt, `temperature` 0, `seed` 42, `num_ctx` 4096 for both languages.
- Pair order alternates (English first, then Bangla first) so neither language always gets the warmer model.
- The model stays loaded. Latency is inference time only (`total_duration - load_duration`); load time is logged separately as `load_s`.
- Chat-template overhead is measured once with an empty message (`metadata.json`). A call whose input tokens do not exceed it is rejected as a likely prompt-cache hit.
- Results are saved after every call. If the run stops, running again resumes it (only if model, options and dataset hash match).
- Cost is a course estimate: $0.15 / 1M input tokens, $0.60 / 1M output tokens.
- `--num-predict` caps answers, so long answers can be cut off (`done_reason: length`). Small models can also answer Bangla badly.

## Project layout
```
main.py              command-line entry point
token_cost/
  config.py          paths, model settings, prices
  llm.py             Ollama client
  dataset.py         loads and checks the prompt pairs
  experiment.py      the run loop: call, record, save, resume
  report.py          comparison, summary and result files
data/dataset.tsv     id, category, english, bangla: 50 rows in 6 categories
results/<model>/     created by a run
```

## Results
| File in `results/<model>/` | Contents |
|---|---|
| `results.csv` | one row per call |
| `raw.json` | same records as JSON |
| `comparison.csv` | one row per pair: English, Bangla, difference and ratio (BN/EN) for every metric |
| `summary.csv` | totals per language with difference, ratio and percent change |
| `metadata.json` | model, Ollama version, options, dataset hash, status, timing |

## Credit
Based on [tjadnan1520/agenticHW, week1_assignment2](https://github.com/tjadnan1520/agenticHW/tree/main/week1_assignment2).
The logic is the same; the code was reorganised into the layout above.
