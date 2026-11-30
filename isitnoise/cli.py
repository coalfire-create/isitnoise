"""isitnoise - is that benchmark lead real, or one question of luck?

  isitnoise 86.7 83.3 --bench "AIME 2025"     compare two scores
  isitnoise 71.2 69.8 --n 500                  any benchmark, by size
  isitnoise table launch.md                    judge every lead in a launch table (markdown, CSV or TSV)
  isitnoise table launch.csv --svg chart.svg --md out.md
  pbpaste | isitnoise table -                  read the table from stdin
  isitnoise sizes                              how big a lead each benchmark needs
"""
from __future__ import annotations

import argparse
import sys
import textwrap
from pathlib import Path

from . import __version__
from .benchmarks import BENCHMARKS, lookup
from .stats import best_case_min_gap, compare, disagreement_budget
from .table import analyse, markdown_report, svg_chart, text_report

COLOR = {"NOISE": "\033[33m", "UNCLEAR": "\033[36m", "REAL": "\033[32m"}


def _paint(word: str, on: bool) -> str:
    return f"{COLOR.get(word, '')}{word}\033[0m" if on else word


def resolve_n(args) -> tuple[int, str]:
    if args.n:
        return args.n, f"{args.n} questions"
    if args.bench:
        b = lookup(args.bench)
        if not b:
            sys.exit(f"isitnoise: unknown benchmark {args.bench!r}. Pass its size with --n (see `isitnoise sizes`).")
        return b["n"], f"{b['name']}, {b['n']} questions"
    sys.exit("isitnoise: give the benchmark (--bench 'GPQA Diamond') or its number of questions (--n 198).")


def cmd_compare(args) -> int:
    n, what = resolve_n(args)
    c = compare(args.a, args.b, n, args.alpha)
    color = sys.stdout.isatty()
    print(f"{args.a:g} vs {args.b:g} on {what}")
    print(f"  gap {c.gap_points:+.1f} points = {abs(c.gap_questions):.1f} questions   (1 question = {100 / n:.2g} points)")
    body = textwrap.wrap(c.reason, 84)
    print(f"  {_paint(c.verdict, color)}  {body[0]}")
    for line in body[1:]:
        print(" " * (4 + len(c.verdict)) + line)
    if c.averaged:
        print("  note: these scores are not whole-question counts (averaged over several samples?). The question-level"
              "\n        bound still applies to generalising beyond these questions, but treat it as approximate.")
    return 0


def cmd_table(args) -> int:
    text = sys.stdin.read() if args.file == "-" else Path(args.file).read_text(encoding="utf-8")
    sizes = {}
    for spec in args.n or []:
        label, _, num = spec.rpartition("=")
        if not label or not num.isdigit():
            sys.exit(f"isitnoise: --n takes 'Benchmark label=N', got {spec!r}")
        sizes[label] = int(num)
    models, rows = analyse(text, sizes, args.alpha)
    print(text_report(models, rows, args.alpha))
    if args.md:
        Path(args.md).write_text(markdown_report(models, rows, args.alpha) + "\n", encoding="utf-8")
        print(f"\n  wrote {args.md}")
    if args.svg:
        Path(args.svg).write_text(svg_chart(models, rows, args.title or "", args.alpha), encoding="utf-8")
        print(f"  wrote {args.svg}")
    return 0


def cmd_sizes(args) -> int:
    g = best_case_min_gap(args.alpha)
    print(f"Smallest lead any paired test could call significant (alpha {args.alpha:g}): {g} questions.\n")
    print(f"{'benchmark':<26}{'n':>7}{'min lead':>11}   a 2-point lead is real only if the models disagree on")
    for k, b in sorted(BENCHMARKS.items(), key=lambda kv: kv[1]["n"]):
        n = b["n"]
        two = round(0.02 * n)
        budget = disagreement_budget(two, n, args.alpha)
        if budget is None:
            tail = "never (too few questions)"
        elif budget >= n - 1:
            tail = "always (any amount of disagreement)"
        else:
            tail = f"<= {budget} questions ({budget / n:.1%})"
        pts = g / n * 100
        print(f"{b['name']:<26}{n:>7}{pts:>9.{1 if pts >= 0.1 else 2}f} pts   {tail}")
    return 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] not in ("table", "sizes", "-h", "--help", "--version"):
        argv = ["compare", *argv]
    ap = argparse.ArgumentParser(prog="isitnoise", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"isitnoise {__version__}")
    sub = ap.add_subparsers(dest="cmd")
    c = sub.add_parser("compare", help="compare two scores")
    c.add_argument("a", type=float, help="leader's score, percent")
    c.add_argument("b", type=float, help="other score, percent")
    c.add_argument("--bench", help="benchmark name, e.g. 'AIME 2025', 'GPQA Diamond'")
    c.add_argument("--n", type=int, help="number of questions, if the benchmark is not built in")
    t = sub.add_parser("table", help="judge every lead in a results table")
    t.add_argument("file", help="markdown, CSV or TSV file; '-' for stdin. First column: benchmark. Header: model names.")
    t.add_argument("--n", action="append", metavar="LABEL=N", help="size of a benchmark that is not built in")
    t.add_argument("--md", help="write an annotated markdown table")
    t.add_argument("--svg", help="write a chart")
    t.add_argument("--title", help="chart title")
    s = sub.add_parser("sizes", help="lead needed per benchmark")
    for p in (c, t, s):
        p.add_argument("--alpha", type=float, default=0.05)
    args = ap.parse_args(argv)
    if args.cmd == "compare":
        return cmd_compare(args)
    if args.cmd == "table":
        return cmd_table(args)
    if args.cmd == "sizes":
        return cmd_sizes(args)
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
