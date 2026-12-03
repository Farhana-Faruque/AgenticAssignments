#!/usr/bin/env python3
"""Structured output for domain-name notices: prompt-only vs grammar-constrained.

    python main.py extract                            # 300 calls, resumable
    python main.py extract --runs 1 --limit 3 --out smoke
    python main.py score                              # runs/ -> results/
    python main.py kv-cache
    python main.py cache-log ollama_server.log        # optional, needs OLLAMA_DEBUG=1
"""
import argparse

from notice_extractor.config import DEFAULT_RUNS, ROOT


def parse_args():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)

    p = sub.add_parser("extract", help="call the model and save raw outputs")
    p.add_argument("--runs", type=int, default=DEFAULT_RUNS)
    p.add_argument("--limit", type=int, help="only the first N notices")
    p.add_argument("--out", default="runs", help="output folder")

    p = sub.add_parser("score", help="score saved runs against the answer key")
    p.add_argument("--runs", default="runs")
    p.add_argument("--out", default="results")

    p = sub.add_parser("kv-cache", help="KV-cache size of Qwen2.5-7B")
    p.add_argument("--tokens", type=int, nargs="+")

    p = sub.add_parser("cache-log", help="measured prompt-cache hits from a server log")
    p.add_argument("log")
    p.add_argument("--runs", default="runs")
    return ap.parse_args()


def main():
    args = parse_args()
    # imported per command so that only `score` needs jsonschema
    if args.command == "extract":
        from notice_extractor.extract import run_extraction
        run_extraction(ROOT / args.out, args.runs, args.limit)
    elif args.command == "score":
        from notice_extractor.report import write_report
        write_report(ROOT / args.runs, ROOT / args.out)
    elif args.command == "kv-cache":
        from notice_extractor.kv_cache import DEFAULT_TOKENS, print_report
        print_report(args.tokens or DEFAULT_TOKENS)
    else:
        from notice_extractor.cache_log import match_log
        match_log(args.log, ROOT / args.runs)


if __name__ == "__main__":
    main()
