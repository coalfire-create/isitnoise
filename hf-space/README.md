---
title: Is it noise?
emoji: 🎲
colorFrom: yellow
colorTo: gray
sdk: static
pinned: false
license: mit
short_description: Is that benchmark lead real, or one question of luck?
tags:
  - evaluation
  - benchmark
  - statistics
  - llm
---

# Is it noise?

A model launch says 86.7 beats 83.3 on AIME. That is one question out of 30.

Paste a model launch table and see which leads could be luck, from the scores alone. Two models must be at
least 6 questions apart before any paired test can tell them apart: 20 points on AIME, 3 on GPQA Diamond.

Code, CLI and method: https://github.com/coalfire-create/isitnoise
