import contextlib
import io
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from isitnoise import cli  # noqa: E402
from isitnoise.benchmarks import lookup  # noqa: E402
from isitnoise.stats import (DEPENDS, SEPARATED, TIE, best_case_min_gap, compare,  # noqa: E402
                             disagreement_budget, sign_test_p, upper_tail)
from isitnoise.table import analyse, summary  # noqa: E402


def run(*args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cli.main(list(args))
    return code, out.getvalue()


class Stats(unittest.TestCase):
    def test_tail_exact_and_large(self):
        self.assertAlmostEqual(upper_tail(5, 5), 1 / 32)
        self.assertAlmostEqual(upper_tail(0, 7), 1.0)
        # large-n log-space branch agrees with the normal approximation
        n, k = 4000, 2080
        z = (k - 0.5 - n / 2) / math.sqrt(n / 4)
        self.assertAlmostEqual(upper_tail(k, n), 0.5 * math.erfc(z / math.sqrt(2)), places=3)

    def test_min_gap_is_six_at_005(self):
        self.assertEqual(best_case_min_gap(0.05), 6)       # 2 * 0.5**5 = 0.0625, 2 * 0.5**6 = 0.031
        self.assertEqual(best_case_min_gap(0.01), 8)
        self.assertAlmostEqual(sign_test_p(6, 6), 2 / 64)

    def test_budget_is_tight(self):
        b = disagreement_budget(10, 198)
        self.assertLess(sign_test_p((b + 10) // 2, b), 0.05)
        self.assertGreaterEqual(sign_test_p((b + 12) // 2, b + 2), 0.05)
        self.assertIsNone(disagreement_budget(5, 198))

    def test_verdicts(self):
        self.assertEqual(compare(86.7, 83.3, 30).verdict, TIE)          # one AIME question
        self.assertEqual(compare(84.8, 81.8, 198).verdict, DEPENDS)
        self.assertEqual(compare(90.0, 60.0, 500).verdict, SEPARATED)
        self.assertEqual(compare(83.3, 86.7, 30).verdict, TIE)          # order does not matter for the verdict

    def test_bad_input(self):
        with self.assertRaises(ValueError):
            compare(120, 3, 30)


class Lookup(unittest.TestCase):
    def test_names(self):
        self.assertEqual(lookup("AIME 2025")["n"], 30)
        self.assertEqual(lookup("GPQA-Diamond")["n"], 198)
        self.assertEqual(lookup("SWE-bench Verified (agentic)")["n"], 500)
        self.assertIsNone(lookup("MMLU-Redux"))          # must not fall back to MMLU's size
        self.assertIsNone(lookup("HLE (text only)"))     # subset of a different size
        self.assertIsNone(lookup("LiveCodeBench"))


class Table(unittest.TestCase):
    MD = """| Benchmark | A | B |
|---|---|---|
| AIME 2025 | 93.3 | 90.0 |
| MMLU-Pro | 86.1 | 80.0 |
| Mystery | 50 | 40 |
"""

    def test_markdown_and_csv_agree(self):
        csv = "Benchmark,A,B\nAIME 2025,93.3,90.0\nMMLU-Pro,86.1,80.0\nMystery,50,40\n"
        for text in (self.MD, csv):
            _, rows = analyse(text)
            s = summary(rows)
            self.assertEqual(s[TIE], ["AIME 2025"])
            self.assertEqual(s[SEPARATED], ["MMLU-Pro"])
            self.assertEqual(s["unknown size"], ["Mystery"])

    def test_fractions_become_percent(self):
        _, rows = analyse("Benchmark,A,B\nGPQA Diamond,0.848,0.818\n")
        self.assertAlmostEqual(rows[0].scores["A"], 84.8)

    def test_custom_size(self):
        _, rows = analyse(self.MD, {"Mystery": 1000})
        self.assertEqual(rows[2].n, 1000)


class CLI(unittest.TestCase):
    def test_compare(self):
        code, out = run("86.7", "83.3", "--bench", "AIME 2025")
        self.assertEqual(code, 0)
        self.assertIn("NOISE", out)
        self.assertIn("1 question apart", out)

    def test_sizes(self):
        code, out = run("sizes")
        self.assertIn("GPQA Diamond", out)
        self.assertIn("6 questions", out)

    def test_table_outputs(self):
        import tempfile
        d = Path(tempfile.mkdtemp())
        (d / "t.md").write_text(Table.MD, encoding="utf-8")
        code, out = run("table", str(d / "t.md"), "--n", "Mystery=1000", "--md", str(d / "o.md"), "--svg", str(d / "o.svg"))
        self.assertEqual(code, 0)
        self.assertIn("1 of 3 are NOISE", out)
        self.assertTrue((d / "o.svg").read_text(encoding="utf-8").startswith("<svg"))
        self.assertIn("≈ 90", (d / "o.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()


class WebParity(unittest.TestCase):
    """The browser page re-implements the math in JavaScript; its verdicts must match the Python."""

    def test_js_matches_python(self):
        import re
        import shutil
        import subprocess
        node = shutil.which("node")
        if not node:
            self.skipTest("node not installed")
        js = re.search(r"<script>(.*?)</script>", (ROOT / "docs" / "index.html").read_text(encoding="utf-8"), re.S).group(1)
        js = js[:js.index("const $=")]
        cases = [(86.7, 83.3, 30), (84.8, 81.8, 198), (74.4, 69.0, 500), (90, 60, 500), (26.4, 24.9, 2500),
                 (86.1, 85.5, 12032), (46.1, 43.8, 89), (71.2, 69.8, 500), (55.0, 49.0, 164)]
        js += "\nfor(const [a,b,n] of %s){const r=compare(a,b,n);console.log(r.v+' '+budget(r.g,n,0.05))}" % json_list(cases)
        js += "\nfor(const x of %s){const b=lookup(x);console.log(b?b[1]:'none')}" % json_list(NAMES)
        got = subprocess.run([node, "-e", js], capture_output=True, text=True, check=True).stdout.split()
        want = []
        for a, b, n in cases:
            c = compare(a, b, n)
            want += [c.verdict, str(disagreement_budget(int(round(abs(c.gap_questions))), n) or "null")]
        want += [str(lookup(x)["n"]) if lookup(x) else "none" for x in NAMES]
        self.assertEqual(got, want)


NAMES = ["AIME 2025", "GPQA-Diamond", "MMLU-Redux", "HLE (text only)", "SWE-bench Verified (agentic)", "Terminal-Bench 2.0"]


def json_list(x):
    import json
    return json.dumps(x)
