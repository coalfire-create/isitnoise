"""Statistics for comparing two models scored on the same fixed set of questions.

Only aggregate scores are known (no per-question results), so the paired test cannot be run directly.
What can be computed exactly:

* The best case. Model A's lead is most convincing if every question the two models disagree on went to A.
  Under the exact paired sign test (McNemar), a lead of g questions then has two-sided p = 2 * 0.5**g.
  If even that is >= alpha, no per-question data could ever make the lead significant.
* The disagreement budget. For a lead of g questions, the largest number of questions the two models may
  disagree on (D) while the lead is still significant. Real models disagree on many questions, so a small
  budget means the lead is almost certainly noise.
* An independence check. If a two-sample interval that ignores pairing already excludes zero, the lead holds
  in any realistic case (hard questions are hard for both models, so pairing only narrows the interval).
"""
from __future__ import annotations

import math
from dataclasses import dataclass


def _log_comb(n: int, k: int) -> float:
    return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)


def upper_tail(k: int, n: int) -> float:
    """P(X >= k) for X ~ Binomial(n, 1/2), exact."""
    if k <= 0:
        return 1.0
    if k > n:
        return 0.0
    if n <= 1000:
        return sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n
    logs = [_log_comb(n, i) - n * math.log(2) for i in range(k, n + 1)]
    m = max(logs)
    return min(1.0, math.exp(m) * sum(math.exp(x - m) for x in logs))


def sign_test_p(wins: int, discordant: int) -> float:
    """Exact two-sided sign test (McNemar) p for `wins` of `discordant` disagreements going to one model."""
    if discordant == 0:
        return 1.0
    k = max(wins, discordant - wins)
    return min(1.0, 2 * upper_tail(k, discordant))


def best_case_min_gap(alpha: float = 0.05) -> int:
    """Smallest lead (in questions) that can be significant under any pairing: 2 * 0.5**g < alpha."""
    g = 1
    while sign_test_p(g, g) >= alpha:
        g += 1
    return g


def disagreement_budget(gap: int, n: int, alpha: float = 0.05) -> int | None:
    """Largest number of disagreements D (D >= gap, D = gap mod 2, D <= n) at which a lead of `gap` questions
    is still significant. None if the lead cannot be significant at all."""
    gap = abs(gap)
    if gap == 0 or sign_test_p(gap, gap) >= alpha:
        return None
    sig = lambda t: sign_test_p(gap + t, gap + 2 * t) < alpha   # D = gap + 2t disagreements; p rises with t
    lo, hi = 0, (n - gap) // 2
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if sig(mid):
            lo = mid
        else:
            hi = mid - 1
    return gap + 2 * lo


def newcombe_diff_ci(p1: float, p2: float, n1: int, n2: int, z: float = 1.959964) -> tuple[float, float]:
    """Newcombe hybrid score interval for p1 - p2 with independent samples (method 10)."""
    def wilson(p, n):
        c = z * z / n
        mid = (p + c / 2) / (1 + c)
        half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + c)
        return mid - half, mid + half
    l1, u1 = wilson(p1, n1)
    l2, u2 = wilson(p2, n2)
    d = p1 - p2
    lo = d - math.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2)
    hi = d + math.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)
    return lo, hi


def wilson_ci(p: float, n: int, z: float = 1.959964) -> tuple[float, float]:
    c = z * z / n
    mid = (p + c / 2) / (1 + c)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + c)
    return max(0.0, mid - half), min(1.0, mid + half)


TIE, DEPENDS, SEPARATED = "NOISE", "UNCLEAR", "REAL"


@dataclass
class Comparison:
    score_a: float           # percent
    score_b: float
    n: int
    gap_points: float        # a - b, percentage points
    gap_questions: float     # a - b, in questions
    averaged: bool           # scores are not whole-question counts (averaged over samples or rounded oddly)
    min_gap: int             # best-case minimum lead in questions
    budget: int | None       # disagreement budget for this lead
    ci: tuple[float, float]  # independence interval for a - b, percentage points
    verdict: str
    reason: str


def compare(score_a: float, score_b: float, n: int, alpha: float = 0.05) -> Comparison:
    if not (0 <= score_a <= 100 and 0 <= score_b <= 100):
        raise ValueError("scores are percentages between 0 and 100")
    if n < 1:
        raise ValueError("n must be a positive number of questions")
    pa, pb = score_a / 100, score_b / 100
    qa, qb = pa * n, pb * n
    averaged = abs(qa - round(qa)) > 0.051 * max(1, n / 100) or abs(qb - round(qb)) > 0.051 * max(1, n / 100)
    gap_q = qa - qb
    g = int(round(abs(gap_q)))
    min_gap = best_case_min_gap(alpha)
    budget = disagreement_budget(g, n, alpha)
    lo, hi = newcombe_diff_ci(pa, pb, n, n)
    ci = (lo * 100, hi * 100)
    if g < min_gap:
        verdict = TIE
        reason = (f"{g} question{'s' if g != 1 else ''} apart. Even if every question the models disagree on went the "
                  f"same way, a lead under {min_gap} questions cannot reach p < {alpha:g}.")
    elif lo > 0 or hi < 0:
        verdict = SEPARATED
        reason = (f"{g} questions apart; the gap holds even without pairing "
                  f"(95% CI {ci[0]:+.1f} to {ci[1]:+.1f} points).")
    else:
        share = budget / n * 100
        verdict = DEPENDS
        reason = (f"{g} questions apart. Significant only if the two models disagree on at most {budget} of the {n} "
                  f"questions ({share:.1f}%). Needs per-question results to settle.")
    return Comparison(score_a, score_b, n, score_a - score_b, gap_q, averaged, min_gap, budget, ci, verdict, reason)
