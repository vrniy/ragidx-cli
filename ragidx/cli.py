"""Command line entry point for the keyword index."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from .index import build_index, search


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ragidx", description="Keyword index over local notes."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    build = sub.add_parser("build", help="index a notes directory")
    build.add_argument("notes", type=Path, help="directory containing .md or .txt notes")
    build.add_argument("--db", type=Path, default=Path("idx.db"), help="index file")

    query = sub.add_parser("query", help="look up the top matching notes")
    query.add_argument("terms", nargs="+", help="keywords to look up")
    query.add_argument("--db", type=Path, default=Path("idx.db"), help="index file")
    query.add_argument("-k", "--top-k", type=int, default=5, help="number of hits")
    query.add_argument("--json", action="store_true", help="print machine-readable output")
    return parser


def cmd_build(args: argparse.Namespace) -> int:
    if not args.notes.is_dir():
        print(f"ragidx: notes directory not found: {args.notes}", file=sys.stderr)
        return 2
    count = build_index(args.notes, args.db)
    print(f"indexed {count} notes into {args.db}")
    return 0


def cmd_query(args: argparse.Namespace) -> int:
    if args.top_k < 1:
        print("ragidx: --top-k must be at least 1", file=sys.stderr)
        return 2
    if not args.db.exists():
        print(f"ragidx: index not found: {args.db}", file=sys.stderr)
        return 2
    hits = search(args.db, " ".join(args.terms), limit=args.top_k)
    if args.json:
        print(json.dumps([asdict(hit) for hit in hits], indent=2))
        return 0
    if not hits:
        print("no matches")
        return 1
    for rank, hit in enumerate(hits, start=1):
        print(f"{rank}. {hit.title} ({hit.score:.3f})")
        print(f"   {hit.path}")
        print(f"   {hit.snippet}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "build":
        return cmd_build(args)
    return cmd_query(args)


if __name__ == "__main__":
    raise SystemExit(main())
