"""Read a model-launch results table and judge every lead against the benchmark's size."""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field

from .benchmarks import lookup
from .stats import DEPENDS, SEPARATED, TIE, Comparison, best_case_min_gap, compare, wilson_ci

NUM = re.compile(r"-?\d+(?:\.\d+)?")


@dataclass
class Row:
    label: str
    n: int | None
    bench_id: str | None
    scores: dict[str, float | None]
    leader: str | None = None
    vs_leader: dict[str, Comparison] = field(default_factory=dict)

    @property
    def runner_up(self) -> str | None:
        rest = sorted(((s, m) for m, s in self.scores.items() if s is not None and m != self.leader), reverse=True)
        return rest[0][1] if rest else None


def parse(text: str) -> tuple[list[str], list[list[str]]]:
    """CSV, TSV or a markdown table -> (header, rows)."""
    lines = [l for l in text.strip().splitlines() if l.strip()]
    if lines and lines[0].lstrip().startswith("|"):
        cells = [[c.strip() for c in l.strip().strip("|").split("|")] for l in lines]
        cells = [r for r in cells if not all(re.fullmatch(r":?-{2,}:?", c) for c in r if c)]
    else:
        dialect = "excel-tab" if "\t" in lines[0] else "excel"
        cells = [[c.strip() for c in r] for r in csv.reader(io.StringIO("\n".join(lines)), dialect=dialect)]
    return cells[0], cells[1:]


def score(cell: str) -> float | None:
    m = NUM.search(cell.replace(",", ""))
    if not m:
        return None
    return float(m.group())


def analyse(text: str, sizes: dict[str, int] | None = None, alpha: float = 0.05) -> tuple[list[str], list[Row]]:
    header, raw = parse(text)
    models = header[1:]
    rows = []
    for r in raw:
        if not r or not r[0]:
            continue
        label = r[0]
        b = lookup(label)
        n = (sizes or {}).get(label) or (b["n"] if b else None)
        sc = {m: score(r[i + 1]) if i + 1 < len(r) else None for i, m in enumerate(models)}
        if all(v is None or 0 <= v <= 1 for v in sc.values()) and any(v for v in sc.values()):
            sc = {m: None if v is None else v * 100 for m, v in sc.items()}   # fractions, not percents
        row = Row(label, n, b["id"] if b else None, sc)
        present = {m: s for m, s in sc.items() if s is not None}
        if present:
            row.leader = max(present, key=present.get)
            if n:
                for m, s in present.items():
                    if m != row.leader:
                        row.vs_leader[m] = compare(present[row.leader], s, n, alpha)
        rows.append(row)
    return models, rows


def summary(rows: list[Row]) -> dict:
    out = {TIE: [], DEPENDS: [], SEPARATED: [], "unknown size": []}
    for r in rows:
        ru = r.runner_up
        if r.leader is None or ru is None:
            continue
        if r.n is None:
            out["unknown size"].append(r.label)
        else:
            out[r.vs_leader[ru].verdict].append(r.label)
    return out


MARK = {TIE: "≈", DEPENDS: "?", SEPARATED: ""}


def text_report(models: list[str], rows: list[Row], alpha: float = 0.05) -> str:
    w0 = max([len("benchmark")] + [len(r.label) for r in rows]) + 2
    wm = [max(len(m), 7) + 2 for m in models]
    head = "benchmark".ljust(w0) + "n".rjust(6) + "  " + "".join(m.rjust(w) for m, w in zip(models, wm)) + "   lead"
    out = [head, None]
    for r in rows:
        cells = []
        for m, w in zip(models, wm):
            s = r.scores.get(m)
            if s is None:
                txt = "-"
            elif m == r.leader:
                txt = f"*{s:g}"
            elif m in r.vs_leader:
                txt = MARK[r.vs_leader[m].verdict] + f"{s:g}"
            else:
                txt = f"{s:g}"
            cells.append(txt.rjust(w))
        ru = r.runner_up
        if r.n is None:
            lead = "size unknown (pass --n 'label=N')"
        elif ru is None:
            lead = ""
        else:
            c = r.vs_leader[ru]
            lead = f"{c.verdict:<6} {r.leader} over {ru}: {c.gap_points:+.1f} pts = {abs(c.gap_questions):.0f} q"
        out.append(r.label.ljust(w0) + (str(r.n) if r.n else "?").rjust(6) + "  " + "".join(cells) + "   " + lead)
    out[1] = "-" * max(len(l) for l in out if l)
    s = summary(rows)
    total = sum(len(v) for k, v in s.items() if k != "unknown size")
    g = best_case_min_gap(alpha)
    out += ["",
            "* leader   ≈ cannot be told apart from the leader under any pairing   ? needs per-question data",
            f"A lead needs at least {g} questions before any paired test can reach p < {alpha:g}.",
            "",
            f"Leads over the runner-up: {len(s[TIE])} of {total} are NOISE, {len(s[DEPENDS])} UNCLEAR, "
            f"{len(s[SEPARATED])} REAL."]
    if s["unknown size"]:
        out.append(f"Skipped (unknown size): {', '.join(s['unknown size'])}")
    return "\n".join(out)


def markdown_report(models: list[str], rows: list[Row], alpha: float = 0.05) -> str:
    out = ["| Benchmark | n | " + " | ".join(models) + " | Lead over runner-up |",
           "|---|---:|" + "---:|" * len(models) + "---|"]
    for r in rows:
        cells = []
        for m in models:
            s = r.scores.get(m)
            if s is None:
                cells.append("–")
            elif m == r.leader:
                cells.append(f"**{s:g}**")
            elif m in r.vs_leader and r.vs_leader[m].verdict == TIE:
                cells.append(f"≈ {s:g}")
            elif m in r.vs_leader and r.vs_leader[m].verdict == DEPENDS:
                cells.append(f"? {s:g}")
            else:
                cells.append(f"{s:g}")
        ru = r.runner_up
        if r.n is None or ru is None:
            lead = "size unknown" if r.n is None else ""
        else:
            c = r.vs_leader[ru]
            lead = f"{c.verdict}: {abs(c.gap_questions):.0f} question{'s' if round(abs(c.gap_questions)) != 1 else ''}"
        out.append(f"| {r.label} | {r.n or '?'} | " + " | ".join(cells) + f" | {lead} |")
    out.append(f"\n**bold** leader · ≈ indistinguishable from the leader under any pairing · ? needs per-question data "
               f"(α = {alpha:g}, exact paired sign test). Made with [isitnoise](https://github.com/coalfire-create/isitnoise).")
    return "\n".join(out)


PALETTE = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300"]


def svg_chart(models: list[str], rows: list[Row], title: str = "", alpha: float = 0.05) -> str:
    """One row per benchmark: each model's score with a 95% interval, and a band marking where a model cannot be
    told apart from the leader under any pairing."""
    rows = [r for r in rows if r.n and r.leader]
    W, L, R, top, rh = 900, 210, 40, 92 if title else 64, 58
    H = top + rh * len(rows) + 64
    g = best_case_min_gap(alpha)
    e = []
    esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    e.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
             f'font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif">')
    e.append(f'<rect width="{W}" height="{H}" rx="14" fill="#fcfcfb"/>')
    if title:
        e.append(f'<text x="28" y="44" font-size="22" font-weight="650" fill="#1d1d1b">{esc(title)}</text>')
    ly = top - 26
    lx = L
    for i, m in enumerate(models):
        c = PALETTE[i % len(PALETTE)]
        e.append(f'<circle cx="{lx}" cy="{ly}" r="6" fill="{c}"/>'
                 f'<text x="{lx + 12}" y="{ly + 5}" font-size="14" fill="#3d3d3a">{esc(m)}</text>')
        lx += 24 + 8.2 * len(m) + 18
    for j, r in enumerate(rows):
        y0 = top + j * rh
        vals = [s for s in r.scores.values() if s is not None]
        lo_ci = [wilson_ci(s / 100, r.n)[0] * 100 for s in vals]
        hi_ci = [wilson_ci(s / 100, r.n)[1] * 100 for s in vals]
        lead = r.scores[r.leader]
        band_lo = lead - g / r.n * 100
        xmin = max(0, min(lo_ci + [band_lo]) - 2)
        xmax = min(100, max(hi_ci) + 2)
        if xmax - xmin < 6:
            xmax = min(100, xmin + 6)
        x = lambda v: L + (v - xmin) / (xmax - xmin) * (W - L - R)
        cy = y0 + rh / 2
        e.append(f'<line x1="{L}" x2="{W - R}" y1="{cy}" y2="{cy}" stroke="#e6e5e0" stroke-width="1"/>')
        e.append(f'<rect x="{x(max(band_lo, xmin)):.1f}" y="{cy - 16}" width="{x(lead) - x(max(band_lo, xmin)):.1f}" '
                 f'height="32" rx="4" fill="#d9d8d2" opacity="0.55"/>')
        e.append(f'<text x="28" y="{cy - 2}" font-size="15" font-weight="600" fill="#1d1d1b">{esc(r.label)}</text>'
                 f'<text x="28" y="{cy + 16}" font-size="12" fill="#6b6a64">{r.n} questions · 1 q = {100 / r.n:.2g} pts</text>')
        order = sorted(((s, m) for m, s in r.scores.items() if s is not None))
        for s, m in order:
            k = models.index(m)
            c = PALETTE[k % len(PALETTE)]
            lo, hi = wilson_ci(s / 100, r.n)
            dy = (k - (len(models) - 1) / 2) * 6
            e.append(f'<line x1="{x(lo * 100):.1f}" x2="{x(hi * 100):.1f}" y1="{cy + dy}" y2="{cy + dy}" '
                     f'stroke="{c}" stroke-width="2" stroke-linecap="round" opacity="0.8"/>')
            e.append(f'<circle cx="{x(s):.1f}" cy="{cy + dy}" r="6" fill="{c}" stroke="#fcfcfb" stroke-width="2"/>')
        for v in (xmin, xmax):
            e.append(f'<text x="{x(v):.1f}" y="{cy + 30}" font-size="10.5" fill="#8a8983" '
                     f'text-anchor="{"start" if v == xmin else "end"}">{v:.0f}</text>')
    fy = top + rh * len(rows) + 26
    e.append(f'<rect x="28" y="{fy - 11}" width="22" height="14" rx="3" fill="#d9d8d2" opacity="0.8"/>'
             f'<text x="58" y="{fy}" font-size="12.5" fill="#3d3d3a">Shaded: within {g} questions of the leader. '
             f'No per-question result could make that lead significant (exact paired test, α = {alpha:g}).</text>')
    e.append(f'<text x="58" y="{fy + 20}" font-size="12.5" fill="#6b6a64">Lines: 95% interval of each score. '
             f'github.com/coalfire-create/isitnoise</text>')
    e.append("</svg>")
    return "\n".join(e)
