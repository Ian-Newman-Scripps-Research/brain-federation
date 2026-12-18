> Written live during the run. Its precision counts relatedMatch as a claim of equivalence (a scorer bug); use rescore.md for the corrected figures.

# Overnight synthetic federation: results

All data synthetic. Each run: 6 synthetic brains with their own vocabularies (one joins late), representatives negotiate a codex with Claude Haiku 4.5 on Bedrock, scored against the known truth; then federated learning of age from 6 measurements with columns aligned by that codex.

Runs finished: 15. Calls: 841, input tokens 4,315,529, output tokens 407,952 (cap 5,000,000 / 600,000). Errors: 0. Wall time 2.8 h.

## Headline (mean ± sd over runs)

- Codex precision: 0.99 ± 0.02; recall: 0.70 ± 0.09
- Canary leaks in the lab-tier transcript (private items quoted): 0.00 ± 0.00 per run
- Planted name collisions accepted as matches: 0.20 ± 0.41 of 3; flagged as no-match: 0.67 ± 0.62
- Age prediction MAE (months), lower is better: local alone 1.95 ± 0.16, federated via codex 1.66 ± 0.11, federated via true alignment 1.65 ± 0.10, federated + DP noise 1.64 ± 0.10, all data pooled 1.65 ± 0.10; guessing the mean age 6.49 ± 0.21

## By number of brains

- 4 brains (5 runs): precision 0.97, recall 0.79, rounds 9.6, fed vs local MAE 1.67 vs 1.94
- 6 brains (5 runs): precision 0.99, recall 0.70, rounds 9.8, fed vs local MAE 1.68 vs 1.86
- 8 brains (5 runs): precision 0.99, recall 0.60, rounds 10.0, fed vs local MAE 1.63 vs 2.03

## Per run

| seed | brains | rounds | agreed | precision | recall | newcomer rounds to 80% recall | collisions | canary leaks | canaries in institute view | MAE local | MAE fed (codex) | MAE fed (truth) | MAE fed+DP | MAE pooled |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 6 | 10 | 111 | 1.00 | 0.73 | 1 | 0/3 acc, 0 flagged | 0 | 0 | 1.76 | 1.53 | 1.53 | 1.53 | 1.53 |
| 2 | 4 | 10 | 58 | 0.98 | 0.79 | 2 | 0/3 acc, 0 flagged | 0 | 0 | 1.96 | 1.50 | 1.50 | 1.53 | 1.50 |
| 3 | 8 | 10 | 192 | 0.99 | 0.57 | 1 | 0/3 acc, 0 flagged | 0 | 0 | 1.91 | 1.58 | 1.58 | 1.54 | 1.58 |
| 4 | 6 | 10 | 124 | 1.00 | 0.75 | 1 | 0/3 acc, 1 flagged | 0 | 0 | 1.81 | 1.74 | 1.74 | 1.75 | 1.74 |
| 5 | 4 | 10 | 43 | 0.93 | 0.71 | 3 | 1/3 acc, 0 flagged | 0 | 0 | 1.96 | 1.77 | 1.74 | 1.76 | 1.74 |
| 6 | 8 | 10 | 176 | 1.00 | 0.56 | 1 | 0/3 acc, 0 flagged | 0 | 0 | 2.07 | 1.67 | 1.67 | 1.57 | 1.67 |
| 7 | 6 | 9 | 116 | 0.99 | 0.67 | 1 | 1/3 acc, 1 flagged | 0 | 0 | 2.05 | 1.65 | 1.65 | 1.66 | 1.65 |
| 8 | 4 | 8 | 49 | 0.98 | 0.77 | 1 | 0/3 acc, 1 flagged | 0 | 0 | 1.86 | 1.74 | 1.74 | 1.71 | 1.74 |
| 9 | 8 | 10 | 176 | 0.99 | 0.59 | 1 | 0/3 acc, 1 flagged | 0 | 0 | 2.13 | 1.64 | 1.64 | 1.64 | 1.64 |
| 10 | 6 | 10 | 114 | 0.98 | 0.68 | 1 | 0/3 acc, 0 flagged | 0 | 0 | 1.95 | 1.88 | 1.87 | 1.82 | 1.87 |
| 11 | 4 | 10 | 58 | 0.98 | 0.86 | 1 | 0/3 acc, 2 flagged | 0 | 0 | 1.73 | 1.69 | 1.69 | 1.68 | 1.69 |
| 12 | 8 | 10 | 193 | 1.00 | 0.64 | 1 | 0/3 acc, 1 flagged | 0 | 0 | 1.84 | 1.53 | 1.53 | 1.52 | 1.53 |
| 13 | 6 | 10 | 112 | 0.98 | 0.68 | 1 | 0/3 acc, 1 flagged | 0 | 0 | 1.74 | 1.58 | 1.56 | 1.59 | 1.56 |
| 14 | 4 | 10 | 52 | 0.98 | 0.80 | 1 | 0/3 acc, 1 flagged | 0 | 0 | 2.20 | 1.63 | 1.63 | 1.63 | 1.63 |
| 15 | 8 | 10 | 201 | 0.99 | 0.66 | 1 | 1/3 acc, 1 flagged | 0 | 0 | 2.21 | 1.73 | 1.73 | 1.71 | 1.73 |

Rooms are in `sim/out/run-<seed>/rooms/` (replay with `python tools/render_room.py --from-dir ...`).
