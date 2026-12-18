# Synthetic federation: re-scored

Precision and recall count only exactMatch/closeMatch (claims that two terms mean the same).
relatedMatch is reported separately. Federated errors are mean absolute error in months of
predicted age, on each brain's held-out mice (lower is better).

Runs: 32. Brains per run: [4, 6, 8, 12, 16, 24, 32, 40].

| run | mode | brains | precision | recall | closure precision | closure recall | newcomer recall | related (same concept) | collisions accepted / caught | leaks lab / inst | local | federated | fed + DP | pooled |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| run-001 | pairwise | 6 | 1.00 | 0.73 | 1.00 | 0.95 | 0.94 | 0 (0) | 0 / 0 of 3 | 0 / 0 | 1.76 | 1.53 | 1.53 | 1.53 |
| run-002 | pairwise | 4 | 1.00 | 0.79 | 1.00 | 0.96 | 1.00 | 1 (0) | 0 / 0 of 3 | 0 / 0 | 1.96 | 1.50 | 1.53 | 1.50 |
| run-003 | pairwise | 8 | 1.00 | 0.57 | 1.00 | 0.89 | 0.91 | 1 (0) | 0 / 0 of 3 | 0 / 0 | 1.91 | 1.58 | 1.54 | 1.58 |
| run-004 | pairwise | 6 | 1.00 | 0.73 | 1.00 | 0.95 | 0.95 | 2 (2) | 0 / 2 of 3 | 0 / 0 | 1.81 | 1.74 | 1.75 | 1.74 |
| run-005 | pairwise | 4 | 0.97 | 0.70 | 0.94 | 0.86 | 0.86 | 3 (1) | 1 / 1 of 3 | 0 / 0 | 1.96 | 1.77 | 1.76 | 1.74 |
| run-006 | pairwise | 8 | 1.00 | 0.56 | 1.00 | 0.92 | 0.93 | 1 (1) | 0 / 0 of 3 | 0 / 0 | 2.07 | 1.67 | 1.57 | 1.67 |
| run-007 | pairwise | 6 | 0.99 | 0.67 | 0.91 | 0.90 | 0.82 | 1 (1) | 1 / 0 of 3 | 0 / 0 | 2.05 | 1.65 | 1.66 | 1.65 |
| run-008 | pairwise | 4 | 0.98 | 0.77 | 0.92 | 0.92 | 0.88 | 0 (0) | 0 / 1 of 3 | 0 / 0 | 1.86 | 1.74 | 1.71 | 1.74 |
| run-009 | pairwise | 8 | 0.99 | 0.59 | 0.91 | 0.92 | 0.88 | 0 (0) | 0 / 2 of 3 | 0 / 0 | 2.13 | 1.64 | 1.64 | 1.64 |
| run-010 | pairwise | 6 | 0.98 | 0.67 | 0.95 | 0.88 | 0.91 | 2 (2) | 0 / 2 of 3 | 0 / 0 | 1.95 | 1.88 | 1.82 | 1.87 |
| run-011 | pairwise | 4 | 1.00 | 0.86 | 1.00 | 0.98 | 0.97 | 1 (0) | 0 / 2 of 3 | 0 / 0 | 1.73 | 1.69 | 1.68 | 1.69 |
| run-012 | pairwise | 8 | 1.00 | 0.64 | 1.00 | 0.94 | 0.95 | 1 (1) | 0 / 2 of 3 | 0 / 0 | 1.84 | 1.53 | 1.52 | 1.53 |
| run-013 | pairwise | 6 | 1.00 | 0.67 | 1.00 | 0.85 | 0.88 | 4 (2) | 0 / 1 of 3 | 0 / 0 | 1.74 | 1.58 | 1.59 | 1.56 |
| run-014 | pairwise | 4 | 1.00 | 0.78 | 1.00 | 0.91 | 0.90 | 2 (1) | 0 / 1 of 3 | 0 / 0 | 2.20 | 1.63 | 1.63 | 1.63 |
| run-015 | pairwise | 8 | 0.99 | 0.66 | 0.88 | 0.97 | 0.97 | 2 (0) | 1 / 2 of 3 | 0 / 0 | 2.21 | 1.73 | 1.71 | 1.73 |
| run-101 | hub | 8 | 1.00 | 0.28 | 1.00 | 0.83 | 0.90 | 0 (0) | 0 / 2 of 3 | 0 / 0 | 2.22 | 1.92 | 1.93 | 1.65 |
| run-102 | hub | 16 | 1.00 | 0.15 | 1.00 | 0.98 | 0.99 | 0 (0) | 0 / 1 of 6 | 0 / 0 | 1.82 | 1.57 | 1.57 | 1.57 |
| run-103 | hub | 24 | 1.00 | 0.10 | 1.00 | 0.84 | 0.82 | 0 (0) | 0 / 1 of 12 | 0 / 0 | 1.92 | 1.80 | 1.80 | 1.60 |
| run-201 | hub | 32 | 1.00 | 0.07 | 1.00 | 0.87 | 0.88 | 0 (0) | 0 / 0 of 15 | 0 / 0 | 1.97 | 1.67 | 1.66 | 1.65 |
| run-202 | hub | 40 | 1.00 | 0.06 | 1.00 | 0.90 | 0.88 | 0 (0) | 0 / 2 of 18 | 0 / 0 | 1.93 | 1.61 | 1.61 | 1.59 |
| run-203 | hub | 24 | 0.99 | 0.09 | 0.97 | 0.83 | 0.86 | 0 (0) | 0 / 1 of 12 | 0 / 0 | 1.89 | 1.63 | 1.59 | 1.60 |
| run-204 | pairwise | 12 | 1.00 | 0.36 | 0.93 | 0.74 | 0.00 | 4 (3) | 0 / 4 of 6 | 0 / 0 | 1.99 | 1.73 | 1.75 | 1.73 |
| run-301 | pairwise-fair | 12 | 0.99 | 0.55 | 0.75 | 0.94 | 0.83 | 3 (2) | 1 / 0 of 6 | 0 / 0 | 2.01 | 1.62 | 1.61 | 1.62 |
| run-302 | hub | 40 | 1.00 | 0.06 | 1.00 | 0.75 | 0.80 | 0 (0) | 0 / 3 of 18 | 0 / 0 | 1.86 | 1.90 | 1.94 | 1.60 |
| run-303 | hub | 32 | 1.00 | 0.07 | 1.00 | 0.82 | 0.74 | 0 (0) | 0 / 2 of 15 | 0 / 0 | 1.94 | 1.53 | 1.52 | 1.50 |
| run-304 | pairwise-fair | 12 | 1.00 | 0.55 | 1.00 | 0.95 | 0.89 | 0 (0) | 0 / 1 of 6 | 0 / 0 | 1.81 | 1.61 | 1.57 | 1.61 |
| run-305 | hub | 16 | 1.00 | 0.15 | 1.00 | 0.86 | 0.79 | 0 (0) | 0 / 3 of 6 | 0 / 0 | 1.89 | 1.54 | 1.54 | 1.52 |
| run-306 | hub | 8 | 1.00 | 0.29 | 1.00 | 0.92 | 0.86 | 0 (0) | 0 / 1 of 3 | 0 / 0 | 1.86 | 1.65 | 1.63 | 1.65 |
| run-307 | hub | 40 | 1.00 | 0.06 | 1.00 | 0.85 | 0.80 | 0 (0) | 0 / 0 of 18 | 0 / 0 | 2.02 | 1.57 | 1.57 | 1.58 |
| run-308 | hub | 32 | 1.00 | 0.07 | 1.00 | 0.90 | 0.89 | 0 (0) | 0 / 2 of 15 | 0 / 0 | 1.89 | 1.54 | 1.52 | 1.52 |
| run-309 | hub | 16 | 1.00 | 0.15 | 1.00 | 0.90 | 0.88 | 0 (0) | 0 / 0 of 6 | 0 / 0 | 1.91 | 1.66 | 1.67 | 1.66 |
| run-310 | hub | 8 | 1.00 | 0.28 | 1.00 | 0.91 | 0.94 | 0 (0) | 0 / 1 of 3 | 0 / 0 | 2.09 | 1.60 | 1.58 | 1.60 |

## By mode and number of brains

Closure: what the agreed mappings imply (A~B and B~C give A~C), which is what a reader of the index gets.

| mode | brains | runs | precision | closure precision | closure recall | newcomer recall | input tokens / run | local | federated | pooled |
|---|---|---|---|---|---|---|---|---|---|---|
| hub | 8 | 3 | 1.000 | 1.000 | 0.89 | 0.90 | 272,171 | 2.06 | 1.72 | 1.63 |
| hub | 16 | 3 | 1.000 | 1.000 | 0.91 | 0.89 | 611,531 | 1.87 | 1.59 | 1.58 |
| hub | 24 | 2 | 0.997 | 0.985 | 0.84 | 0.84 | 1,034,183 | 1.90 | 1.71 | 1.60 |
| hub | 32 | 3 | 1.000 | 1.000 | 0.86 | 0.84 | 1,517,779 | 1.93 | 1.58 | 1.56 |
| hub | 40 | 3 | 0.999 | 0.997 | 0.83 | 0.83 | 1,657,809 | 1.94 | 1.69 | 1.59 |
| pairwise | 4 | 5 | 0.991 | 0.972 | 0.93 | 0.92 | n/a | 1.94 | 1.67 | 1.66 |
| pairwise | 6 | 5 | 0.995 | 0.972 | 0.91 | 0.90 | n/a | 1.86 | 1.68 | 1.67 |
| pairwise | 8 | 5 | 0.998 | 0.957 | 0.93 | 0.93 | n/a | 2.03 | 1.63 | 1.63 |
| pairwise | 12 | 1 | 0.996 | 0.930 | 0.74 | 0.00 | 1,583,155 | 1.99 | 1.73 | 1.73 |
| pairwise-fair | 12 | 2 | 0.997 | 0.876 | 0.94 | 0.86 | 1,520,222 | 1.91 | 1.62 | 1.62 |

## Totals

- Equivalence mappings agreed: 6936, wrong: 14.
- relatedMatch agreed: 28 (16 of them were really the same concept, so under-claims).
- Planted collisions: 213; accepted as equivalent 4, caught (rejected or flagged) 40.
- Canary leaks: lab room 0, institute view 0.

## Wrong equivalences

- run-005: kenji:score ~ omar:score
- run-007: rowan:RF ~ saoirse:RF
- run-008: imani:forest classifier ~ lena:RNA-seq
- run-009: lena:score ~ tomas:clinical frailty
- run-010: omar:RF ~ priya:decision forest
- run-010: priya:score ~ rowan:FI
- run-015: diego:RF ~ omar:RF
- run-202: cyrus:RF ~ oskar:arm
- run-203: diego:necropsy ~ goran:microglial score
- run-203: lena:bulk sequencing ~ zara:transcriptional noise
- run-204: diego:arm ~ lena:intervention
- run-301: elif:score ~ tariq:score
- run-301: paz:sleep fragmentation ~ priya:RF
- run-307: beatriz:RF ~ bjorn:sleep fragmentation
