"""Fixed settings of the experiment."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATASET_PATH = ROOT / "data" / "dataset.tsv"
RESULTS_DIR = ROOT / "results"

DEFAULT_MODEL = "qwen2.5:3b"
DEFAULT_HOST = "http://127.0.0.1:11434"
DEFAULT_NUM_PREDICT = 128

LANGS = ("english", "bangla")
METRICS = ("input_tokens", "output_tokens", "total_tokens", "latency_s", "cost_usd")
PRICE_IN, PRICE_OUT = 0.15, 0.60  # notional USD per 1M tokens (course estimate, not a real bill)
SYSTEM_PROMPT = "Answer correctly and briefly, in the same language as the user's message."


def model_options(num_predict):
    """Generation options, identical for both languages."""
    return {"temperature": 0, "seed": 42, "num_predict": num_predict, "num_ctx": 4096}
