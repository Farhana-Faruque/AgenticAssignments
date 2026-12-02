# Evaluation summary

## Reproduction
- Eval run ID: `20261202T100329Z-4de67c` (started 2026-12-02T10:03:29Z UTC)
- Command: `python eval/run_eval.py`
- Local model: `qwen2.5:3b` via Ollama at `http://localhost:11434`; response format: schemas.MODEL_REPLY_SCHEMA (Ollama structured outputs)
- Sampling options: temperature=0.7, num_ctx=8192, seed=42 + (trial - 1)
- Corpus: `data/notices.json` (50 notices), sha256[:16] `54219f34ce913e2a`
- System prompt: sha256[:16] `e72492fe1a67073b` (full text in `artifacts/run_manifest.json`)
- Tasks: 20, fresh trials per task: 3, max_steps: 6
- Python 3.10.0 on Windows-10-10.0.26200-SP0

## Metrics
- pass@3: 17/20 = 85.0%
- pass^3: 8/20 = 40.0%
- Per-trial pass rate: 38/60 = 63.3%
- Wall-clock per attempt: median 31948 ms, p95 58982 ms (nearest-rank), max 91987 ms
- Tokens: 147006 input / 5819 output (complete counts for 60/60 attempts; unavailable counts are null)
- Cost: $0.025542 total, $0.000426 per attempt, for 60/60 attempts with complete token counts (Class 1 ledger: $0.15/M input, $0.6/M output; notional, since the model runs locally)
- Terminal statuses: completed=58, step_limit=2

## Pass rate by task group

| Group | Trials passed |
|---|---|
| direct_lookup | 6/9 = 66.7% |
| multi_date | 8/18 = 44.4% |
| absent_deadline | 7/12 = 58.3% |
| search_topic | 6/9 = 66.7% |
| list_filter | 6/6 = 100.0% |
| multi_field | 2/3 = 66.7% |
| missing_notice | 3/3 = 100.0% |

## Most common failure reasons

- **missed_date** (9x) -- e.g. `T02-t1-9b686841`: expected 2026-12-16, but the answer said there is no date
- **wrong_notice_id** (5x) -- e.g. `T10-t1-35a48e06`: expected notice n43 in notice_ids, got []
- **wrong_notice_ids** (3x) -- e.g. `T15-t1-f7adbdd3`: missing=['n35', 'n48'] extra=[] (expected ['n23', 'n24', 'n25', 'n26', 'n27', 'n28', 'n29', 'n35', 'n48'])
- **status:step_limit** (2x) -- e.g. `T04-t3-8a97bea8`: run ended with status=step_limit; no final answer to grade
- **wrong_date** (2x) -- e.g. `T05-t1-15b69e93`: expected 2026-11-18, got 1811-11-20
- **missing_fields** (1x) -- e.g. `T19-t3-035451ab`: answer text is missing ['amberroast.co', '4mT@w2Zr']

## Per-task result

| Task | Group | Trials | Failure kinds |
|---|---|---|---|
| T01 | direct_lookup | PPP | - |
| T02 | direct_lookup | FPP | missed_date |
| T03 | direct_lookup | FPF | missed_date |
| T04 | multi_date | PPF | status:step_limit |
| T05 | multi_date | FFF | missed_date; wrong_date |
| T06 | multi_date | PFF | missed_date; status:step_limit |
| T07 | multi_date | PPF | missed_date |
| T08 | multi_date | PPP | - |
| T09 | multi_date | FFF | missed_date |
| T10 | absent_deadline | FPF | wrong_notice_id |
| T11 | absent_deadline | FPF | wrong_notice_id |
| T12 | absent_deadline | PPP | - |
| T13 | absent_deadline | PPF | wrong_notice_id |
| T14 | search_topic | PPP | - |
| T15 | search_topic | FFF | wrong_notice_ids |
| T16 | search_topic | PPP | - |
| T17 | list_filter | PPP | - |
| T18 | list_filter | PPP | - |
| T19 | multi_field | PPF | missing_fields |
| T20 | missing_notice | PPP | - |

## Interpretation (written after reading every failing trace in `eval_run.jsonl`)

All 22 failing trials come from what the model chose to do. No attempt ended in
`malformed_reply` or `model_error`.

- **Searches that find nothing (12 trials: T02, T03, T04, T05, T06, T07, T09, T13, T19).**
  `search_notices` is a substring match, but the model searched for phrases such as
  `"pixelforge.gg renewal receipt"`, which appear in no notice, or misspelled the domain
  (T05-t2, `triumpate.com.bd`). It then usually reported that nothing exists, or kept
  rephrasing until the step limit (T04-t3). Matching individual words in `search_notices`
  is the most promising fix.
- **Found but not read (T09-t2).** The search returned n42, but the model answered
  without calling `get_notice` and said there was no expiry date.
- **Corrupted date (T05-t1, T05-t3).** The text said "18 November 2026", but the
  `deadline` field was `1811-11-20`.
- **Answer fields that disagree (T10, T11; 4 trials).** The model fetched the right
  notice, ran a second search that found nothing, and left `notice_ids` empty.
- **Incomplete ID lists (T15, 3 trials).** The search returned 9 notices, but the model
  listed 7 and dropped n35 and n48.

Strengths: list/filter and the missing-notice case passed 9/9, and no multi-date answer
gave a distractor date. pass@3 (85%) is well above pass^3 (40%): this model can often
solve a task but is not reliable from one trial to the next.
