# Evaluation summary

## Reproduction
- Eval run ID: `20261202T030613Z-7f846f` (started 2026-12-02T03:06:13Z UTC)
- Command: `python eval/run_eval.py`
- Local model: `qwen2.5:3b` via Ollama at `http://localhost:11434`; response format: schemas.MODEL_REPLY_SCHEMA (Ollama structured outputs)
- Sampling options: temperature=0.7, num_ctx=8192, seed=42 + (trial - 1)
- Corpus: `data/notices.json` (50 notices), sha256[:16] `e069e3d0f669a7ab`
- System prompt: sha256[:16] `9c9ad35ecdc9ec07` (full text in `artifacts/run_manifest.json`)
- Tasks: 20, fresh trials per task: 3, max_steps: 6
- Python 3.15.2 on macOS-27.0.1-arm64-arm-64bit-Mach-O

## Metrics
- pass@3: 18/20 = 90.0%
- pass^3: 11/20 = 55.0%
- Per-trial pass rate: 41/60 = 68.3%
- Wall-clock per attempt: median 3468 ms, p95 5857 ms (nearest-rank), max 7322 ms
- Tokens: 156266 input / 6097 output (complete counts for 60/60 attempts; unavailable counts are null)
- Cost: $0.027098 total, $0.000452 per attempt, for 60/60 attempts with complete token counts (Class 1 ledger: $0.15/M input, $0.6/M output; notional, since the model runs locally)
- Terminal statuses: completed=57, step_limit=3

## Pass rate by task group

| Group | Trials passed |
|---|---|
| direct_lookup | 7/9 = 77.8% |
| multi_date | 10/18 = 55.6% |
| absent_deadline | 6/12 = 50.0% |
| search_topic | 6/9 = 66.7% |
| list_filter | 6/6 = 100.0% |
| multi_field | 3/3 = 100.0% |
| missing_notice | 3/3 = 100.0% |

## Most common failure reasons

- **wrong_notice_id** (6x) -- e.g. `T10-t1-443bb4f5`: expected notice n43 in notice_ids, got []
- **missed_date** (4x) -- e.g. `T03-t1-1c67f87a`: expected 2028-11-15, but the answer said there is no date
- **status:step_limit** (3x) -- e.g. `T04-t1-ea6fb2ad`: run ended with status=step_limit; no final answer to grade
- **wrong_date** (3x) -- e.g. `T05-t1-1b514ce5`: expected 2026-11-10, got 1011-10-20
- **wrong_notice_ids** (3x) -- e.g. `T15-t1-ba292e50`: missing=['n35', 'n48'] extra=[] (expected ['n23', 'n24', 'n25', 'n26', 'n27', 'n28', 'n29', 'n35', 'n48'])

## Per-task result

| Task | Group | Trials | Failure kinds |
|---|---|---|---|
| T01 | direct_lookup | PPP | - |
| T02 | direct_lookup | PPP | - |
| T03 | direct_lookup | FFP | missed_date |
| T04 | multi_date | FFF | status:step_limit |
| T05 | multi_date | FPP | wrong_date |
| T06 | multi_date | PPP | - |
| T07 | multi_date | PPP | - |
| T08 | multi_date | FPF | missed_date |
| T09 | multi_date | FPF | wrong_date |
| T10 | absent_deadline | FPF | wrong_notice_id |
| T11 | absent_deadline | FPF | wrong_notice_id |
| T12 | absent_deadline | PPP | - |
| T13 | absent_deadline | FPF | wrong_notice_id |
| T14 | search_topic | PPP | - |
| T15 | search_topic | FFF | wrong_notice_ids |
| T16 | search_topic | PPP | - |
| T17 | list_filter | PPP | - |
| T18 | list_filter | PPP | - |
| T19 | multi_field | PPP | - |
| T20 | missing_notice | PPP | - |

## Interpretation (hand-written after reading every failing trace in `eval_run.jsonl`)

All 19 failing trials are model errors. In each one the loop, the schemas, and the
graders behaved as designed. No attempt ended in `malformed_reply`: with the reply schema
passed to Ollama as `format`, every reply was well-formed JSON. The failures are about
*what* the model chose to do:

- **Multi-word searches find nothing (T03, T04; step_limit and missed_date).**
  `search_notices` is a substring match, but the model searched for phrases such as
  `"renewal arcadeworks.gg"` or `"shop.urbanthreads.com SSL certificate"`, which appear in
  no notice. In T04 it kept rephrasing the search for all six steps and never called
  `get_notice("n49")`, even though the prompt names the notice. Matching individual words
  in `search_notices` is the most promising fix.
- **Answer fields that disagree (T10, T11, T13; wrong_notice_id).** The model fetched the
  right notice and correctly said there is no deadline, but left `notice_ids` empty. Its
  text referred to a second, failed search.
- **Incomplete ID lists (T15; wrong_notice_ids).** The model returned only the 7
  results titled "transfer" and dropped n35 and n48, whose titles say "suspension" and
  "other".
- **Wrong notice or a corrupted date (T05, T08, T09; wrong_date / missed_date).** In T09
  the model drifted to a different domain (n18). In T05-t1 its text said "10 November 2026",
  but the `deadline` field was `1011-10-20`.

Strengths: list/filter, multi-field lookup, and the missing-notice case passed 9/9, and no
multi-date answer gave a distractor date. pass@3 (90%) is well above pass^3 (55%): this
model can often solve a task but is not reliable from one trial to the next.
