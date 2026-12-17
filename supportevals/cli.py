"""Command line entry point: ``python -m supportevals run ...``."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .bots import make_bot
from .cases import load_cases
from .kb import load_kb
from .report import render_markdown, write_reports
from .retrieval import BM25
from .runner import run, summarize


def load_env(path: str = ".env") -> None:
    """Minimal .env loader so the tool has no dependencies."""
    p = Path(path)
    if not p.exists():
        return
    for line in p.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def read_models(arg: str) -> list[str]:
    if os.path.isfile(arg):
        lines = Path(arg).read_text().splitlines()
        return [ln.split("#")[0].strip() for ln in lines if ln.split("#")[0].strip()]
    return [m.strip() for m in arg.split(",") if m.strip()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="supportevals", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("run", help="run eval cases against one or more bots")
    p.add_argument("--models", required=True, help="comma-separated model ids or a file with one per line")
    p.add_argument("--kb", default="kb", help="folder with Markdown articles")
    p.add_argument("--cases", default="cases/hard_chats.jsonl")
    p.add_argument("--tags", default="", help="only run cases with one of these tags")
    p.add_argument("--out", default="reports/latest")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--min-pass-rate", type=float, default=None, help="exit 1 if the gate model scores lower")
    p.add_argument("--gate-model", default=None, help="model checked by --min-pass-rate (default: first)")
    args = parser.parse_args(argv)

    load_env()
    chunks = load_kb(args.kb)
    retriever = BM25(chunks)
    known_docs = {c.doc_id for c in chunks}
    tags = {t.strip() for t in args.tags.split(",") if t.strip()} or None
    cases = load_cases(args.cases, tags)
    models = read_models(args.models)
    bots = [make_bot(m, retriever) for m in models]

    print(f"Running {len(cases)} cases x {len(bots)} models ...", file=sys.stderr)
    results = run(bots, cases, known_docs, workers=args.workers)
    summaries = summarize(results)
    report = write_reports(args.out, results, summaries)
    markdown = render_markdown(results, summaries)
    print(markdown)
    print(f"Saved {report}", file=sys.stderr)

    if summary_file := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(summary_file, "a", encoding="utf-8") as f:
            f.write(markdown)

    if args.min_pass_rate is not None:
        gate = args.gate_model or models[0]
        score = next(s.pass_rate for s in summaries if s.model == gate)
        if score < args.min_pass_rate:
            print(f"FAIL: {gate} pass rate {score:.0%} < {args.min_pass_rate:.0%}", file=sys.stderr)
            return 1
        print(f"OK: {gate} pass rate {score:.0%} >= {args.min_pass_rate:.0%}", file=sys.stderr)
    return 0
