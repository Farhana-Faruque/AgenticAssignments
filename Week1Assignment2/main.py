#!/usr/bin/env python3
"""English vs Bangla token cost on a local Ollama model. Python 3.10+, standard library only.

    python main.py                  # all 50 pairs (100 calls), resumes if interrupted
    python main.py --limit 3        # smoke test
    python main.py --fresh          # ignore a saved partial run
"""
import argparse
import sys
from pathlib import Path

from token_cost import config
from token_cost.dataset import load_dataset
from token_cost.experiment import run
from token_cost.report import print_summary


def parse_args():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--model", default=config.DEFAULT_MODEL)
    ap.add_argument("--host", default=config.DEFAULT_HOST)
    ap.add_argument("--data", default=str(config.DATASET_PATH))
    ap.add_argument("--out", help="output folder (default: results/<model>)")
    ap.add_argument("--num-predict", type=int, default=config.DEFAULT_NUM_PREDICT,
                    help="max answer tokens per call")
    ap.add_argument("--limit", type=int, help="only the first N pairs")
    ap.add_argument("--fresh", action="store_true", help="ignore any saved partial run")
    return ap.parse_args()


def main():
    args = parse_args()
    dataset, data_hash = load_dataset(Path(args.data))
    dataset = dataset[:args.limit] if args.limit else dataset
    out = Path(args.out) if args.out else config.RESULTS_DIR / args.model.replace(":", "-")
    out.mkdir(parents=True, exist_ok=True)

    records, status = run(args.host, args.model, dataset, data_hash, out,
                          config.model_options(args.num_predict), args.fresh)

    if status != "complete":
        sys.exit(130 if status == "interrupted" else 1)
    print_summary(records)
    print(f"\nSaved to {out}")


if __name__ == "__main__":
    main()
