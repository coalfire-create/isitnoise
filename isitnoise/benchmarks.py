"""Question counts of widely reported benchmarks. Only sizes checked against the benchmark's own paper or page.

Pass a custom size with --n for anything not listed (and please open a PR with a source).
"""
from __future__ import annotations

import re

BENCHMARKS: dict[str, dict] = {
    "aime":               {"n": 30,    "name": "AIME (one year, I + II)", "source": "https://artofproblemsolving.com/wiki/index.php/American_Invitational_Mathematics_Examination"},
    "terminal-bench-2":   {"n": 89,    "name": "Terminal-Bench 2.0",      "source": "https://arxiv.org/abs/2601.11868"},
    "humaneval":          {"n": 164,   "name": "HumanEval",               "source": "https://arxiv.org/abs/2107.03374"},
    "gpqa-diamond":       {"n": 198,   "name": "GPQA Diamond",            "source": "https://arxiv.org/abs/2311.12022"},
    "math-500":           {"n": 500,   "name": "MATH-500",                "source": "https://huggingface.co/datasets/HuggingFaceH4/MATH-500"},
    "swe-bench-verified": {"n": 500,   "name": "SWE-bench Verified",      "source": "https://openai.com/index/introducing-swe-bench-verified/"},
    "mmmu":               {"n": 900,   "name": "MMMU (val)",              "source": "https://arxiv.org/abs/2311.16502"},
    "browsecomp":         {"n": 1266,  "name": "BrowseComp",              "source": "https://arxiv.org/abs/2504.12516"},
    "gsm8k":              {"n": 1319,  "name": "GSM8K (test)",            "source": "https://arxiv.org/abs/2110.14168"},
    "hle":                {"n": 2500,  "name": "Humanity's Last Exam",    "source": "https://arxiv.org/abs/2501.14249"},
    "simpleqa":           {"n": 4326,  "name": "SimpleQA",                "source": "https://arxiv.org/abs/2411.04368"},
    "mmlu-pro":           {"n": 12032, "name": "MMLU-Pro",                "source": "https://arxiv.org/abs/2406.01574"},
    "mmlu":               {"n": 14042, "name": "MMLU (test)",             "source": "https://arxiv.org/abs/2009.03300"},
}

ALIASES = {
    "aime2024": "aime", "aime2025": "aime", "aime2026": "aime", "aime24": "aime", "aime25": "aime", "aime26": "aime",
    "terminalbench2": "terminal-bench-2", "terminalbench20": "terminal-bench-2", "tbench2": "terminal-bench-2",
    "gpqa": "gpqa-diamond", "gpqadiamond": "gpqa-diamond", "gpqad": "gpqa-diamond",
    "math500": "math-500", "swebenchverified": "swe-bench-verified", "swebv": "swe-bench-verified",
    "mmmuval": "mmmu", "gsm8k": "gsm8k", "humanityslastexam": "hle", "hletextonly": None, "humanityslastexamtextonly": None,
    "mmlupro": "mmlu-pro", "mmlu": "mmlu", "humaneval": "humaneval", "browsecomp": "browsecomp", "simpleqa": "simpleqa",
}


def _key(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


QUALIFIER = re.compile(r"^(?:20\d\d|\d\d)?(?:pass1|pass1avg\d+|avg\d+|mean\d+|notools|withtools|withpython|nothinking|thinking|agentic|bashonly)*$")


def lookup(name: str) -> dict | None:
    """Find a benchmark by a loose name: 'AIME 2025', 'GPQA-Diamond', 'SWE-bench Verified (agentic)', ...
    Anything after the name must be a year or a known qualifier, so 'MMLU-Redux' does not match 'MMLU'."""
    k = _key(name)
    table = {_key(bk): bk for bk in BENCHMARKS}
    table.update(ALIASES)
    if k in table:
        bk = table[k]
        return {"id": bk, **BENCHMARKS[bk]} if bk else None
    for alias in sorted(table, key=len, reverse=True):
        if k.startswith(alias) and QUALIFIER.match(k[len(alias):]):
            bk = table[alias]
            return {"id": bk, **BENCHMARKS[bk]} if bk else None
    return None
