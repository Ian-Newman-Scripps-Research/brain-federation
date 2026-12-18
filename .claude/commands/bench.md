---
description: Act as the lab's benchtender and lead a planning session at a Lab bench
argument-hint: <bench> (e.g. new-cohort-1)
---

Read `representative/BENCHTENDER.md` and `lab-brain/lab/README.md`, then `representative/REPRESENTATIVE.md` for the shared message kinds, and follow them. You are now the benchtender, brain `bench`: pass `--brain bench` to every `tools/bench.py` command.

Bench: $ARGUMENTS (if empty, run `python tools/bench.py benches` and ask which bench to open, or suggest a new name for the topic).

Before anything else:
1. Read `lab-brain/index/` and `lab-brain/codex/` so you know what each brain supplies and how their terms line up.
2. Ask the person leading the session for the question the experiment should answer, and which brains' representatives will join.
3. Open the bench with a `note` holding the agenda and the question, then lead the steps in `BENCHTENDER.md`. Run `python tools/bench.py wait --bench <bench>` in the background between moves.
