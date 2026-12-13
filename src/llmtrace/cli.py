"""``llmtrace report trace.jsonl`` prints a cost / latency summary."""

from __future__ import annotations

import argparse
import json
import sys

from .core import load_spans
from .report import format_table, summarize


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="llmtrace", description="Summarise LLM trace files.")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("report", help="Summarise a JSONL trace file")
    r.add_argument("path")
    r.add_argument("--json", action="store_true", help="Emit JSON instead of a table")
    args = p.parse_args(argv)

    summary = summarize(load_spans(args.path))
    print(json.dumps(summary, indent=2) if args.json else format_table(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
