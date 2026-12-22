"""Command line version: python cli.py samples"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from detector.engine import DEFAULT_K, DEFAULT_THRESHOLD, analyze
from detector.files import load_folder, read_text, write_csv


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Rank .txt submissions by similarity.")
    parser.add_argument("folder", type=Path, help="folder of .txt submissions")
    parser.add_argument("-t", "--threshold", type=float, default=DEFAULT_THRESHOLD,
                        help="flag pairs above this percentage (default 30)")
    parser.add_argument("-k", type=int, default=DEFAULT_K, choices=range(2, 9),
                        help="words per shingle (default 3)")
    parser.add_argument("--template", type=Path, help="assignment text to ignore")
    parser.add_argument("--csv", type=Path, help="also save the ranking to this CSV file")
    args = parser.parse_args(argv)

    if not args.folder.is_dir():
        parser.error(f"not a folder: {args.folder}")
    items = load_folder(args.folder)
    if len(items) < 2:
        parser.error("the folder needs at least two .txt files")
    template = read_text(args.template) if args.template else ""

    result = analyze(items, args.k, template)
    names = [d["name"] for d in result["documents"]]
    width = max(len(n) for n in names)
    print(f"\n{len(items)} documents, {len(result['pairs'])} pairs, "
          f"{args.k}-word shingles, flag above {args.threshold:g}%\n")
    print(f"{'Document A':<{width}}  {'Document B':<{width}}  Similar  Contained")
    for p in result["pairs"]:
        flag = "  << REVIEW" if p["similarity"] > args.threshold else ""
        print(f"{names[p['a']]:<{width}}  {names[p['b']]:<{width}}  "
              f"{p['similarity']:6.1f}%  {p['containment']:8.1f}%{flag}")
    if args.csv:
        write_csv(result, args.csv, args.threshold)
        print(f"\nSaved {args.csv}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
