# Notice Agent (Lecture-03 assignment)

A three-tool agent that answers questions about the Class 2 corpus of 50 domain-registrar
notices. It extends the staff `run_agent` loop from Lecture 03 and is built on the lecture's
contracts: JSON-Schema tool inputs and outputs, a validating `execute_tool` over an
allowlisted registry, `tool_call`/`tool_result` messages with call IDs, a schema-validated
final answer, and one JSONL run record per attempt.

**Results of the submitted run** (`qwen2.5:3b`, 20 tasks × 3 fresh trials):
pass@3 = **85%**, pass^3 = **40%**, per-trial pass rate = **63.3%**, median 31.9 s and p95 59.0 s
per attempt, notional cost $0.026 under the Class 1 ledger. See
[artifacts/results_summary.md](artifacts/results_summary.md).

## Setup

```bash
cd Week3Assignment
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt     # jsonschema, the validator used in Lecture 03
```

The evaluation also needs a local Ollama server:

```bash
ollama serve                 # if it is not already running
ollama pull qwen2.5:3b
```

## Commands

```bash
# Assignment 2: the scripted-LM tests (no network, no model weights)
python -m unittest -v test_agent

# Every test: loop, tools, schemas, graders, metrics, and the evaluation harness
python -m unittest discover -v

# Assignment 3: 20 tasks x 3 fresh trials on the local model -> 60 run records
python eval/run_eval.py
```

## Project layout

```
Week3Assignment/
  data/notices.json        the 50-notice Class 2 corpus (id, title, category, text)
  corpus.py                loads the corpus into a read-only index
  schemas.py               every JSON Schema: tool inputs and outputs, tool call, tool result,
                           final answer, model reply, run record
  tools.py                 the three functions, the registry (TOOLS), and execute_tool
  loop.py                  run_agent: the extended staff loop, ModelOutput, RunResult
  local_model.py           the Ollama model adapter (used only by the evaluation)
  test_agent.py            Assignment 2 scripted-LM tests (ScriptedLM from the lecture)
  tests/
    test_tools.py          schemas, the three tools, execute_tool, the model reply schema
    test_graders.py        code graders, plus checks that the answer key is true of the corpus
    test_metrics.py        pass@3 / pass^3 / per-trial maths, the evaluation command run with a fake model,
                           and consistency checks on the submitted artifacts
  eval/
    tasks.py               the 20 tasks (task, fixture, success contract, grader)
    graders.py             Python code graders (includes the lecture's grade_deadline)
    metrics.py             pass@k, pass^k, per-trial rate and percentiles (pure functions)
    export_compact.py      rebuilds artifacts/run_summaries.json from eval_run.jsonl
    run_eval.py            the single evaluation command
  artifacts/
    eval_run.jsonl         60 run records from the submitted evaluation
    results_summary.md     metrics, failure analysis, reproduction info
    tool_calls.jsonl       every executed tool call: its tool_call and the tool_result it produced
    run_summaries.json     all 60 attempts in the short form of the lecture's example record (JSON array)
    run_manifest.json      exact settings and the full system prompt
  requirements.txt
```

## Lecture 03 code

The agent applies the patterns from the Lecture-03 code:

| Lecture code | Where the agent applies it |
|---|---|
| `sample_schema_defination.py`: an input schema (`assignment_status_tool`) and an output schema (`assignment_status_output_schema`) | [schemas.py](schemas.py): `SEARCH_NOTICES_TOOL`, `GET_NOTICE_TOOL`, `LIST_NOTICES_TOOL` and their `*_OUTPUT_SCHEMA` |
| Slides-02: the `TOOLS` registry and `execute_tool` with input and output validation | [tools.py](tools.py): `TOOLS`, `execute_tool`, `validate_arguments` |
| `schema_notice.py`: tool definition, `tool_call`, `tool_result` (ok and error), run record | [schemas.py](schemas.py): `TOOL_CALL_SCHEMA`, `TOOL_RESULT_SCHEMA`, `RUN_RECORD_SCHEMA` |
| `completed_test.py`: the staff `run_agent` loop, `ScriptedLM`, the four lab tests | [loop.py](loop.py): `run_agent`; [test_agent.py](test_agent.py): the same `ScriptedLM` and the four tests adapted |
| `sample_grader.py`: `grade_deadline` | [eval/graders.py](eval/graders.py): `grade_deadline` unchanged, used by `grade_date` |

One deliberate difference: in the lecture's executor, invalid arguments become an
`invalid_arguments` observation. The assignment's malformed-reply test instead requires a
tool request with a missing argument to end the run as `malformed_reply` without running
the handler. So `run_agent` checks each tool call against the input schema *before*
dispatch and stops on failure. `execute_tool` still validates on its own as a second
line of defence.

## The three tools and their contracts

The model sees each tool's full definition (`name`, `description`, `parameters`), in the
lecture's format. Every input schema has `"additionalProperties": false`. A function
receives its validated arguments as keyword arguments (`function(**arguments)`), and its
return value must pass its output schema.

| Tool | Arguments (input schema) | Success result (output schema) | Errors |
|---|---|---|---|
| `search_notices` | `query`: string, **required**, 1-100 chars, at least one non-space character | `{"query": str, "count": int, "results": [{"notice_id", "title"}]}`, every case-insensitive substring match on title or text, sorted by ID | none at runtime; a bad query is rejected by the schema |
| `get_notice` | `notice_id`: string, **required**, pattern `^n[0-9]{2}$` | `{"notice_id", "title", "category", "text"}` | `NOTICE_NOT_FOUND` (not retryable) when a well-formed ID such as `n99` is not in the corpus |
| `list_notices` | `limit`: integer, **required**, ≥ 1 (capped at 50); `category`: optional, one of `expiry`, `other`, `payment`, `renewal`, `suspension`, `transfer` | `{"category": str or null, "count": int, "results": [{"notice_id", "title"}]}` in ID order, at most `min(limit, 50)` items | none at runtime |

Error codes that `execute_tool` can return (each with a `message` and a `retryable` flag):
`TEMPORARY_TIMEOUT` (the tool raised `TimeoutError`; retryable), `NOTICE_NOT_FOUND`,
`INVALID_ARGUMENTS`, `UNKNOWN_TOOL`, `INVALID_TOOL_OUTPUT` (the function returned data
outside its output schema), and `TOOL_ERROR` (any other exception).

## Message formats

| Message | Shape | Schema |
|---|---|---|
| Model tool call | `{"type": "tool_call", "id"?: str, "name": str, "arguments": {...}}` | `TOOL_CALL_SCHEMA` |
| Observation (role `tool`) | `{"type": "tool_result", "tool_call_id": str, "ok": true, "data": {...}}` or `{..., "ok": false, "error": {"code", "message", "retryable"}}` | `TOOL_RESULT_SCHEMA` |
| Model final answer | `{"type": "final", "answer": {"notice_ids": [str], "deadline": "YYYY-MM-DD" or null, "text": str}}` | `FINAL_ANSWER_SCHEMA` |

If the model gives a call `id` that has not been used yet in the run, it is kept;
otherwise the runtime assigns `call_<step>`. Each observation carries that ID as
`tool_call_id`. For evaluation, `MODEL_REPLY_SCHEMA` (any valid tool call or final answer)
is passed to Ollama as `format` (structured outputs). Use `--format json` to evaluate with
plain JSON mode instead.

## The loop (`loop.py: run_agent`)

`run_agent(question, model, *, registry, max_steps=6, task_id, run_id, ledger)`:

1. Sends the conversation to the model. Every request counts as one step, including the
   one that returns the final answer. A model can return the bare reply (a dict or JSON
   text), like the lecture's `ScriptedLM`, or `ModelOutput(reply, usage)` when it can
   report token counts.
2. Decodes JSON text and validates the reply. It must be a `final` that matches
   `FINAL_ANSWER_SCHEMA`, or a `tool_call` that matches `TOOL_CALL_SCHEMA`, names a
   registered tool, and has arguments that pass that tool's input schema. Anything else
   ends the run as `malformed_reply`, and no handler runs.
3. Runs a valid tool call through `execute_tool` and appends the call and its
   `tool_result` observation, linked by call ID. Tool exceptions become structured error
   observations, so the model can retry while steps remain.
4. Stops on a valid final answer (`completed`), a malformed reply (`malformed_reply`), the
   step cap (`step_limit`), or a failed model call (`model_error`).

## Run records

`run_eval.py` writes one JSON object per attempt to `artifacts/eval_run.jsonl`. Each one
is validated against `RUN_RECORD_SCHEMA` before it is written. The field names follow the
lecture's `schema_notice.py`:

| Assignment field | Record field |
|---|---|
| `task_id`, `run_id` | `task_id`, `run_id`: `run_id` is unique per attempt (`T07-t2-1a2b3c4d`); a fresh trial gets a new one, and a retry inside an attempt stays in the same record |
| `status`, `final_answer` | `status` (`completed`, `malformed_reply`, `step_limit`, `model_error`); `final_answer` (the answer object, or `null`) |
| `steps`, `tool_calls` | `model_steps` (model requests), `tool_calls_requested`, `tool_calls_executed`; `steps` is the trace, one entry per model request: the raw `model_reply`, `decision`, and either `call_id`, `tool_call`, `tool_result`, `outcome` (`ok` or the error code), or the final answer (`valid_json`), or the malformed `reason`; plus `model_ms` and `tool_ms` |
| `tokens`, `cost` | `usage: {"input_tokens", "output_tokens"}` summed over every model call; `cost_usd` |
| `wall_clock_ms` | `wall_clock_ms`, from the start of the attempt to its terminal state, model and tool time included |

**Every call, in the lecture's formats.** Each executed call has a `tool_call`
(`{"type": "tool_call", "id": "call_1", "name": ..., "arguments": {...}}`) and the
`tool_result` it produced (`{"type": "tool_result", "tool_call_id": "call_1", "ok": true,
"data": {...}}`, or `"ok": false` with `error: {code, message, retryable}`). Both are
stored in the call's `steps` entry and written, one line per call, to
`artifacts/tool_calls.jsonl` (the submitted run has 97). Add `--verbose` to print each
pair as the evaluation runs.

**Short form.** `artifacts/run_summaries.json` is a pretty-printed JSON array with all 60
attempts in the exact shape of the lecture's example record: the same top-level fields
(plus `final_answer`), and each step reduced to `step`, `decision`, `call_id` and
`outcome`. `run_eval.py` writes it at the end of every run; to rebuild it from an existing
`eval_run.jsonl` without re-running the model, use `python eval/export_compact.py`.

`run_eval.py` adds `eval_run_id`, `trial`, `task_group`, `model`, `seed`, and
`grading: {passed, reason, failure_kind}`.

**Reporting policy for tokens and cost.** Token counts come from Ollama
(`prompt_eval_count`, `eval_count`). If any call in an attempt does not report a count,
that count is `null` for the whole attempt, never 0. A scripted model that reports no
usage also gives `null`. Cost uses the Class 1 ledger from `Token-Cost-master`:
$0.15 per million input tokens and $0.60 per million output tokens. It is notional, since
the model runs locally for free, and it is `null` whenever a token count is `null`. Use
`--price-input-per-million` / `--price-output-per-million` to apply other rates, or
`--no-cost` to report `null`.

## Testing with a scripted LM (Assignment 2)

[test_agent.py](test_agent.py) uses the lecture's `ScriptedLM` unchanged. It returns
prepared replies in order and keeps a `deepcopy` of every conversation it receives. A fake
handler is put into the real registry, and each fake records the arguments it was called
with.

- **Malformed reply** (`test_malformed_reply_missing_required_argument_never_runs_handler`):
  a `get_notice` call with `arguments: {}`. Asserts `malformed_reply`, that the fake
  handler was never called, one model request, and `tool_calls_executed == 0`.
- **Tool exception** (`test_tool_timeout_reaches_model_and_retry_succeeds`): the fake
  lookup raises `TimeoutError` first and returns the notice on the retry. Asserts that
  `model.requests[1][-1]` is the `TEMPORARY_TIMEOUT` observation, `model.requests[2][-1]`
  is the successful observation, the status is `completed`, and there were two tool
  executions.
- **Step cap** (`test_step_cap_prevents_a_third_model_call`): `max_steps=2` with two lookups
  scripted before a final answer. Asserts `step_limit`, exactly two model requests, and that
  the final reply is still unused in the script.

The file also contains the lecture's success test and tests for reply validation, the
missing-notice structured failure, `invalid_tool_output`, and run records. For the
lecture's class exercise, deleting the line in `loop.py` that appends the tool observation
makes the success and timeout tests fail, even though the scripted model still returns its
answer. This was checked.

## Evaluation (Assignment 3)

[eval/tasks.py](eval/tasks.py) defines 20 tasks. Each has the lecture's four parts: the
task (`prompt`), the **fixture** (the read-only corpus and the real tools), the **success
contract** (`success_criteria`), and the **grader**. Expected values are stored in
`expected`, which only the grader sees.

| Group | Tasks | What is checked |
|---|---|---|
| direct lookup | T01-T03 | `deadline` equals the date, and `notice_ids` includes the notice |
| deadline among several dates | T04-T09 | the date that was asked for; another real date from the same notice fails as `distractor_date` |
| absent deadline | T10-T13 | `deadline` is `null`; an invented date fails |
| search by topic | T14-T16 | `notice_ids` is exactly the search result set |
| list / filter | T17-T18 | `notice_ids` is exactly the listed set |
| multi-field | T19 | the text contains the domain and the case-sensitive EPP code |
| structured failure | T20 | **trace condition**: `get_notice(n99)` returned `NOTICE_NOT_FOUND`; the answer invents no date and cites no other notice |

Each grader first validates the answer against `ANSWER_SCHEMA`, then compares the fields,
and returns a pass/fail verdict, a reason, and a failure kind.
[tests/test_graders.py](tests/test_graders.py) checks every expected value against the
corpus and the real tools.

The evaluation code itself is tested without a model:
[tests/test_metrics.py](tests/test_metrics.py) checks the metrics against the assignment's
Pass/Fail/Pass example and the lecture's four-task worked example (75% / 25% / 50%), runs
the real `run_eval.py` with a fake model (3 fresh trials per task, unique run IDs, one
seed per trial, a fresh two-message conversation each time, correct verdicts, summary
and manifest written, and the answer key never in a prompt), and checks that the
submitted `eval_run.jsonl` has 60 valid records and that its summary numbers match them.

Before every trial, `run_eval.py` resets the fixture: it checks the corpus hash, reloads
the corpus, and builds a fresh registry. Each trial starts a new conversation and uses its
own seed (`42 + trial - 1`) at temperature 0.7. The summary reports pass@3, pass^3, the
per-trial pass rate, failures grouped by kind, median and p95 wall-clock time, tokens, and
cost. The manifest records the model, Ollama options, response format, step cap, corpus
hash, system-prompt hash and full text, Python version, and command.

Useful flags: `--verbose` (print every tool call and result), `--tasks T01,T10 --trials 1` (quick smoke test), `--max-steps 8`,
`--model llama3.2:3b`, `--format json`, `--no-cost`.

## Submission checklist

- [x] `loop.py` and supporting code (`schemas.py`, `tools.py`, `corpus.py`, `local_model.py`)
- [x] Scripted tests: `test_agent.py`, plus `tests/`
- [x] 20 task definitions and code graders: `eval/tasks.py`, `eval/graders.py`
- [x] JSONL output: `artifacts/eval_run.jsonl` (60 records)
- [x] Results summary: `artifacts/results_summary.md` and `artifacts/run_manifest.json`
