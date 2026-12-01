# isitnoise

[![tests](https://github.com/coalfire-create/isitnoise/actions/workflows/test.yml/badge.svg)](https://github.com/coalfire-create/isitnoise/actions/workflows/test.yml) ![python](https://img.shields.io/badge/python-3.10%2B-blue) ![deps](https://img.shields.io/badge/dependencies-0-brightgreen) ![license](https://img.shields.io/badge/license-MIT-lightgrey)

**A model launch says 86.7 beats 83.3 on AIME. That is one question out of 30.**

Model launches put a bold number on every row of a benchmark table. Many of those leads are a question or
two on a small test set. `isitnoise` reads the scores alone (no per-question data needed) and tells you which
leads could be luck.

**Try it in the browser:** [coalfire-create.github.io/isitnoise](https://coalfire-create.github.io/isitnoise/) or on [Hugging Face Spaces](https://huggingface.co/spaces/kanaknk/isitnoise). Paste a launch table, get it back marked up.

![isitnoise demo](docs/demo.gif)

## The rule of six

Two models answer the same questions. The only questions that matter are the ones they disagree on. The most
favourable case for the leader is that it won **every** disagreement. Under the exact paired test (sign test,
McNemar), a lead of `g` questions then has p = 2 × 0.5<sup>g</sup>:

| lead (questions) | 1 | 2 | 3 | 4 | 5 | **6** |
|---|---|---|---|---|---|---|
| best-case p | 1.0 | 0.5 | 0.25 | 0.125 | 0.0625 | **0.031** |

So a lead under **6 questions can never reach p < 0.05**, whatever the per-question results are. What that
means in points:

| benchmark | questions | 1 question | smallest lead that could be real |
|---|---:|---:|---:|
| AIME (one year) | 30 | 3.3 pts | **20.0 pts** |
| Terminal-Bench 2.0 | 89 | 1.1 pts | **6.7 pts** |
| HumanEval | 164 | 0.61 pts | **3.7 pts** |
| GPQA Diamond | 198 | 0.51 pts | **3.0 pts** |
| SWE-bench Verified | 500 | 0.2 pts | **1.2 pts** |
| Humanity's Last Exam | 2,500 | 0.04 pts | 0.24 pts |
| MMLU-Pro | 12,032 | 0.008 pts | 0.05 pts |

That is the floor. Real models disagree on many questions, not just a handful, so real leads need to be
bigger still.

## Three verdicts

```
$ isitnoise 84.8 81.8 --bench "GPQA Diamond"
84.8 vs 81.8 on GPQA Diamond, 198 questions
  gap +3.0 points = 5.9 questions   (1 question = 0.51 points)
  UNCLEAR  6 questions apart. Significant only if the two models disagree on at most 6 of the
           198 questions (3.0%). Needs per-question results to settle.
```

- **NOISE**: under 6 questions. No per-question data could make it significant.
- **REAL**: a 95% interval that ignores pairing (Newcombe) already excludes zero. Pairing usually narrows the
  interval, because hard questions tend to be hard for both models, so the lead holds.
- **UNCLEAR**: in between. You get the *disagreement budget*: the largest number of questions the two models
  can disagree on for the lead to still count. "Real only if they disagree on at most 6 of 198 questions" is
  a claim you can weigh. Two different frontier models rarely agree that closely.

## Whole launch tables

```bash
isitnoise table launch.md                          # markdown, CSV or TSV
pbpaste | isitnoise table -                        # straight from the clipboard
isitnoise table launch.csv --md marked.md --svg chart.svg --title "Launch X"
isitnoise table launch.csv --n "LiveCodeBench v6=454"   # sizes for benchmarks not built in
```

First column: benchmark names. Header row: model names. Scores in percent or as fractions.

![example chart](docs/example.svg)

The shaded band is everything within 6 questions of the leader: no result inside it can be told apart from
the leader. The numbers above are an illustrative table, not a real launch.

## Install

```bash
pip install git+https://github.com/coalfire-create/isitnoise
# or run once without installing
uvx --from git+https://github.com/coalfire-create/isitnoise isitnoise sizes
```

Python 3.10+, no dependencies. The web page runs the same math in your browser; a test checks its verdicts
against the Python on every push.

## What it does not do

- **It is about the question set.** The verdict answers "would this lead survive a different draw of
  similar questions?" The rule of six assumes each question is scored right or wrong once. Scores averaged
  over several samples per question (avg@k) reduce the model's sampling noise but not the question noise;
  for them the rule is a guide, not a proof.
- **It cannot prove a lead is fake.** NOISE means the data cannot show the lead, not that the models are
  equal. More questions, or published per-question results, could settle it.
- **It trusts the benchmark sizes.** Built-in sizes come from each benchmark's paper or page
  (`isitnoise/benchmarks.py` links them). Subsets (HLE text-only, SWE-bench Lite) have different sizes and are
  deliberately not guessed; pass them with `--n`.
- **One comparison at a time.** A launch table makes many comparisons at once; with ten rows, one "win" at
  p < 0.05 is expected by chance alone. The verdicts are not corrected for that, which makes them generous.

For your own evals with per-question results, use a paired test directly (see Miller, [Adding Error Bars to
Evals](https://arxiv.org/abs/2411.00640)). `isitnoise` is for the tables you only see as screenshots.

## Related

Same author, same idea of checking claims: [didit](https://github.com/coalfire-create/didit) (how often was
your coding agent's "Fixed!" right?) and [honest-autoresearch](https://github.com/coalfire-create/honest-autoresearch)
(stop agent experiment loops from reporting seed noise as progress).

## 한국어 요약

AI 모델 발표 표에서 "86.7 대 83.3으로 AIME 1위"는 30문제 중 1문제 차이예요. 두 모델이 서로 다르게 맞힌
문제가 전부 한쪽으로 몰린 최선의 경우에도, 6문제 미만 차이는 어떤 통계 검정으로도 유의할 수 없어요.
AIME에선 20점, GPQA Diamond에선 3점이 최소선이에요. 발표 표를 붙여 넣으면 어떤 1위가 진짜이고 어떤 1위가
운인지 표시해 줘요.

## License

MIT. Author: Jeonghan Lee ([ORCID 0009-0002-3455-4776](https://orcid.org/0009-0002-3455-4776)).
