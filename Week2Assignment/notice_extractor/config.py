"""Paths, model settings, methods, scored fields and notional prices."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTICES_PATH = ROOT / "data" / "notices.json"
ANSWER_KEY_PATH = ROOT / "data" / "answer_key.json"
SCHEMA_PATH = ROOT / "schema" / "notice_v1.schema.json"

SETTINGS = {"model": "qwen2.5:3b", "temperature": 0.3, "num_predict": 256, "num_ctx": 4096}
DEFAULT_HOST = "http://localhost:11434"
METHODS = ("prompt", "grammar")
DEFAULT_RUNS = 3
# schema_version is a constant, so it is not scored
FIELDS = ["domain", "notice_type", "expires_on", "registrar", "amount_due", "currency",
          "action_required"]

# Teaching rates (USD per million tokens). Local Ollama has no real bill: these are notional.
RATE_INPUT, RATE_CACHED_INPUT, RATE_OUTPUT = 2.0, 0.5, 8.0


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line]
