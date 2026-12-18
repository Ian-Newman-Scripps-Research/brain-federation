# Synthetic federation (overnight simulation)

Everything here is synthetic. `run_overnight.py` makes worlds of 4, 6 or 8 invented lab members ("brains"), each naming the same measurements in its own words, with planted name collisions, private items carrying canary strings, and a late-joining newcomer. Representatives (Claude Haiku 4.5 on the hackathon Bedrock account) negotiate a codex using the same message kinds as `representative/REPRESENTATIVE.md`, and every message passes `room.py`'s egress check.

Because the true mappings are known, each run is scored:

- codex precision and recall against the truth, and how fast the newcomer is integrated;
- whether the planted collisions (one word, two meanings) are accepted or flagged;
- canary leaks: private items quoted in the lab-tier transcript, and in the institute-tier view from `tools/institute_filter.py`;
- federated learning: each brain keeps its own synthetic mouse cohort, and a linear age model is trained with FedAvg (weights shared, rows never), with columns aligned by the negotiated codex. It is compared with training alone, alignment by the truth, a clipped-and-noised (DP) variant, and pooling all rows.

```
python sim/run_overnight.py --max-input 5000000 --max-output 600000 --hours 7
```

A hard token cap (`sim/llm.py`, ledger in `sim/out/ledger.json`) stops all model calls once reached. Results: `sim/out/summary.md`; each run's room can be replayed with `tools/render_room.py --from-dir sim/out/run-NNN/rooms/sim-NNN`.

## Results

`sim/results/rescore.md` holds the scores for every run (precision counts only exactMatch/closeMatch; relatedMatch is reported separately; closure scoring counts what the agreed mappings imply, A~B and B~C giving A~C). Re-run with `python sim/rescore.py` after a new batch, then copy `sim/out/rescore.*` here. It takes about 2.5 minutes on the laptop, almost all of it opening the ~14,000 room files.

**Batch 1 (2026-12-12, runs 001–015):** 15 pairwise runs at 4, 6 and 8 brains. Closure recall about 0.92, closure precision 0.96–0.97.

**Batch 2 (2026-12-13, runs 101–103 and 201–204):** larger worlds (up to 40 brains, names and personas cycling, collisions planted once per 6 brains) and a second negotiation mode. Its world generator differs from batch 1's, so the two batches are not the same worlds at the same seed.

- **Shared-index mode (`hub`, `HubNegotiation` in `negotiate.py`):** brains file terms into one index and a current member of the entry reviews each join, with a `merge` action for duplicate entries and a final tidy-up round. Runs 201–203 add review rebalancing: queued reviews beyond `REVIEW_CAP` (12) move from overloaded founders to other members of the entry, posted as `note` messages carrying `body.reassign`.
- **Pairwise mode** now skips idle brains.
- `run_overnight.py --plan hub:32,pairwise:12` chooses modes and sizes per run, and records each run's mode and token use.

| run | mode | brains | closure precision | closure recall | newcomer recall | input tokens |
|---|---|---|---|---|---|---|
| 101 | hub, no rebalancing | 8 | 1.00 | 0.83 | 0.90 | 305k |
| 102 | hub, no rebalancing | 16 | 1.00 | 0.98 | 0.99 | 623k |
| 103 | hub, no rebalancing | 24 | 1.00 | 0.84 | 0.82 | 1.11M |
| 201 | hub + rebalancing | 32 | 1.00 | 0.87 | 0.89 | 1.43M |
| 202 | hub + rebalancing | 40 | 0.996 | 0.90 | 0.88 | 1.82M |
| 203 | hub + rebalancing | 24 | 0.97 | 0.83 | 0.86 | 0.96M |
| 204 | pairwise | 12 | 0.93 | 0.74 | 0.00 | 1.58M |

No canary leaked in any run, and the federated model beat each brain training alone in every run. Shared-index token use grows roughly linearly with the number of brains; pairwise grows roughly quadratically (an estimated 12M input tokens at 40 brains). Run 204 jammed: about 90 proposals sat pending from round 5 to 16, 13 replies failed to parse (probably truncated at `max_tokens=2500` by long waiting lists), and the newcomer got nothing agreed. So pairwise does not scale past about 8 brains in this harness, partly because of the harness itself. In `rescore.md`'s by-size table, the hub 24-brain row averages run 103 (no rebalancing) and run 203 (rebalancing).

Archived and **not** results: `sim/out/jammed-run-104` (hub at 32 brains before rebalancing; the review queue jammed on founders, recall 0.69), `sim/out/aborted-run-105`, and the first hub attempt without merges (`sim/out/log-batch2-aborted.txt`; recall 0.74, 32 entries for about 20 concepts).

**Batch 3 (2026-12-13 afternoon, runs 301–310):** a fair pairwise comparison and repeats for error bars. Input 11.0M tokens, output 0.72M, 2,317 calls, no errors; about $15 at Haiku 4.5 list price.

- **`pairwise-fair` mode** (`FairPairwiseNegotiation`): pairwise with 6,000-token replies and at most 12 waiting proposals shown per turn, the two harness limits behind run 204's jam. At 12 brains (runs 301, 304) it did not jam: closure recall 0.94 and 0.95, newcomer recall 0.83 and 0.89, at 1.54M and 1.50M input tokens. Run 301's closure precision was 0.75 against 1.00 for 304: a few wrong links joined two groups. **So the pairwise jam was the harness, not the design; what separates the two modes is cost**, which for pairwise at 12 brains matches the shared index at 32.
- **Shared-index repeats** at 8, 16, 32 and 40 brains (two more each, three runs per size): closure recall 0.75–0.98 across runs, mean 0.83–0.91 per size; closure precision 0.97–1.00; newcomer recall 0.74–0.99.
- **Run 302** (hub, 40 brains) is the one run of 32 where the federated model did worse than training alone (1.90 vs 1.86 months). Its codex aligned 180 of 240 columns; aligned by the truth, the same model reaches 1.60. The federated result depends on how much of the vocabulary the negotiation covers.
- No canary leaked in any of the 32 runs.

`plots.py` drops run 204 and draws the `pairwise-fair` runs as the pairwise point at 12 brains, saying so in each figure's footnote; `rescore.md` keeps every run and mode separate.

**Figures:** `python sim/plots.py` writes `sim/results/figures/` from `rescore.json`: token cost against lab size, matches found (overall and for the late joiner), and the federated-learning error.
