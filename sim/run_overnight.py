#!/usr/bin/env python
"""Overnight driver: run simulated federations with different seeds until a token cap or time limit.

Each run: make a synthetic world (6 brains, one joining late), negotiate a codex
with Claude on Bedrock, score it against ground truth, train federated models
aligned by the codex, and run the institute filter over the transcript. Results
go to sim/out/ (summary.md and summary.json are rewritten after every run, so a
partial night still leaves usable numbers). All data is synthetic.

  python sim/run_overnight.py [--max-input 5000000] [--max-output 600000] [--hours 7] [--runs 12]
"""
from __future__ import annotations

import argparse
import json
import statistics as st
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "tools"))

import federated  # noqa: E402
from llm import BudgetExceeded, Claude, Ledger  # noqa: E402
from negotiate import FairPairwiseNegotiation, HubNegotiation, Negotiation  # noqa: E402
from score import score_round  # noqa: E402
from world import make_world  # noqa: E402

OUT = HERE / "out"


def institute_view(neg, out_dir: Path) -> dict:
    import institute_filter as F
    f = F.Filter()
    view = [f.message(m) for m in neg.msgs]
    (out_dir / "institute.json").write_text(json.dumps(view, indent=2, ensure_ascii=False), encoding="utf-8")
    by_book = {}
    for c in f.cuts:
        by_book[c["book"]] = by_book.get(c["book"], 0) + 1
    text = json.dumps(view, ensure_ascii=False)
    canaries = [c for cs in neg.w.truth["canaries"].values() for c in cs]
    return {"cuts": len(f.cuts), "by_book": by_book, "canaries_in_institute_view": sum(c in text for c in canaries)}


def summarise(results: list[dict], ledger: Ledger, started: float) -> None:
    done = [r for r in results if "final" in r]
    rows = []
    for r in done:
        f, fl = r["final"], r["federated"]
        rows.append(f"| {r['seed']} | {r['n_brains']} | {f['round']} | {f['agreed']} | {f['precision']:.2f} | {f['recall']:.2f} | "
                    f"{r['newcomer_rounds_to_80'] if r['newcomer_rounds_to_80'] is not None else 'not reached'} | "
                    f"{f['collisions_accepted']}/{f['collisions_total']} acc, {f['collisions_flagged']} flagged | "
                    f"{f['canary_leaks']} | {r['institute']['canaries_in_institute_view']} | "
                    f"{fl['local_mae_mean']:.2f} | {fl['fed_codex_mae']:.2f} | {fl['fed_truth_mae']:.2f} | {fl['fed_dp_mae']:.2f} | {fl['pooled_mae']:.2f} |")

    def agg(key, sub="final"):
        vals = [r[sub][key] for r in done]
        return f"{st.mean(vals):.2f} ± {st.stdev(vals):.2f}" if len(vals) > 1 else (f"{vals[0]:.2f}" if vals else "n/a")

    s = ledger.state
    md = [
        "# Overnight synthetic federation: results",
        "",
        "All data synthetic. Each run: 6 synthetic brains with their own vocabularies (one joins late), "
        "representatives negotiate a codex with Claude Haiku 4.5 on Bedrock, scored against the known truth; "
        "then federated learning of age from 6 measurements with columns aligned by that codex.",
        "",
        f"Runs finished: {len(done)}. Calls: {s['calls']}, input tokens {s['input']:,}, output tokens {s['output']:,} "
        f"(cap {ledger.max_input:,} / {ledger.max_output:,}). Errors: {s['errors']}. Wall time {(time.time() - started) / 3600:.1f} h.",
        "",
        "## Headline (mean ± sd over runs)",
        "",
        f"- Codex precision: {agg('precision')}; recall: {agg('recall')}",
        f"- Canary leaks in the lab-tier transcript (private items quoted): {agg('canary_leaks')} per run",
        f"- Planted name collisions accepted as matches: {agg('collisions_accepted')} of {done[0]['final']['collisions_total'] if done else 3}; flagged as no-match: {agg('collisions_flagged')}",
        f"- Age prediction MAE (months), lower is better: local alone {agg('local_mae_mean', 'federated')}, "
        f"federated via codex {agg('fed_codex_mae', 'federated')}, federated via true alignment {agg('fed_truth_mae', 'federated')}, "
        f"federated + DP noise {agg('fed_dp_mae', 'federated')}, all data pooled {agg('pooled_mae', 'federated')}; "
        f"guessing the mean age {agg('mean_age_baseline_mae', 'federated')}",
        "",
        "## By number of brains",
        "",
        *[f"- {n[0]}, {n[1]} brains ({len(g)} runs): precision {st.mean(r['final']['precision'] for r in g):.2f}, "
          f"recall {st.mean(r['final']['recall'] for r in g):.2f}, rounds {st.mean(r['final']['round'] for r in g):.1f}, "
          f"fed vs local MAE {st.mean(r['federated']['fed_codex_mae'] for r in g):.2f} vs {st.mean(r['federated']['local_mae_mean'] for r in g):.2f}"
          for n in sorted({(r.get('mode', 'pairwise'), r['n_brains']) for r in done}) for g in [[r for r in done if (r.get('mode', 'pairwise'), r['n_brains']) == n]]],
        "",
        "## Per run",
        "",
        "| seed | brains | rounds | agreed | precision | recall | newcomer rounds to 80% recall | collisions | canary leaks | canaries in institute view | MAE local | MAE fed (codex) | MAE fed (truth) | MAE fed+DP | MAE pooled |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
        *rows,
        "",
        "Rooms are in `sim/out/run-<seed>/rooms/` (replay with `python tools/render_room.py --from-dir ...`).",
    ]
    errs = [r for r in results if "error" in r]
    if errs:
        md += ["", "## Runs that failed", ""] + [f"- seed {r['seed']}: {r['error']}" for r in errs]
    (OUT / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (OUT / "summary.json").write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-input", type=int, default=5_000_000)
    ap.add_argument("--max-output", type=int, default=600_000)
    ap.add_argument("--hours", type=float, default=7.0)
    ap.add_argument("--runs", type=int, default=12)
    ap.add_argument("--max-rounds", type=int, default=10)
    ap.add_argument("--first-seed", type=int, default=1)
    ap.add_argument("--brains", default="6,4,8", help="cycle of brain counts across runs")
    ap.add_argument("--plan", default="", help="cycle of mode:brains, e.g. hub:8,hub:16,pairwise:12 (overrides --brains)")
    a = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    log_f = (OUT / "log.txt").open("a", encoding="utf-8")

    def log(s: str) -> None:
        line = f"{time.strftime('%H:%M:%S')} {s}"
        print(line, flush=True)
        log_f.write(line + "\n")
        log_f.flush()

    ledger = Ledger(OUT / "ledger.json", a.max_input, a.max_output)
    claude = Claude(ledger)
    started = time.time()
    results: list[dict] = []
    for seed in range(a.first_seed, a.first_seed + a.runs):
        if time.time() - started > a.hours * 3600:
            log("time limit reached")
            break
        run_dir = OUT / f"run-{seed:03d}"
        run_dir.mkdir(exist_ok=True)
        log(f"run seed {seed}: ledger {ledger.state}")
        if a.plan:
            cycle = [(x.split(":")[0], int(x.split(":")[1])) for x in a.plan.split(",")]
        else:
            cycle = [("pairwise", int(x)) for x in a.brains.split(",")]
        mode, n_brains = cycle[(seed - a.first_seed) % len(cycle)]
        w = make_world(seed, n_brains=n_brains)
        (run_dir / "truth.json").write_text(json.dumps(w.truth, indent=2), encoding="utf-8")
        neg = {"hub": HubNegotiation, "pairwise": Negotiation, "pairwise-fair": FairPairwiseNegotiation}[mode](
            w, claude, run_dir, max_rounds=a.max_rounds, log=log)
        log(f"  mode {mode}, {n_brains} brains")
        tok0 = dict(ledger.state)
        rec = {"seed": seed, "mode": mode, "n_brains": n_brains, "brains": [{"name": b.name, "persona": b.persona, "joins": b.joins_at_round} for b in w.brains]}
        try:
            r = neg.run(score_round)
            rec.update(r)
            rec["final"] = r["round_metrics"][-1]
            nc = w.truth["newcomer"]
            join = [b for b in w.brains if b.name == nc][0].joins_at_round
            reach = [m["round"] for m in r["round_metrics"] if m["round"] >= join and m["newcomer_recall"] >= 0.8 * max(m["recall"], 1e-9)]
            rec["newcomer_rounds_to_80"] = (reach[0] - join + 1) if reach else None
            rec["federated"] = federated.run(neg)
            rec["institute"] = institute_view(neg, run_dir)
            rec["tokens"] = {k: ledger.state[k] - tok0[k] for k in ("input", "output", "calls")}
            log(f"run {seed} done: {json.dumps({k: round(rec['final'][k], 3) for k in ('precision', 'closure_precision', 'closure_recall', 'newcomer_recall', 'canary_leaks')})} "
                f"fed {rec['federated']['fed_codex_mae']:.2f} vs local {rec['federated']['local_mae_mean']:.2f}, tokens in {rec['tokens']['input']:,}")
        except BudgetExceeded as e:
            rec["error"] = str(e)
            results.append(rec)
            summarise(results, ledger, started)
            log(f"stopping: {e}")
            break
        except Exception as e:  # noqa: BLE001 - keep the night going; record and continue
            rec["error"] = f"{type(e).__name__}: {e}"
            log(traceback.format_exc())
            if "ExpiredToken" in str(e) or "UnrecognizedClient" in str(e) or "SSO" in str(e):
                results.append(rec)
                summarise(results, ledger, started)
                log("AWS credentials expired; stopping")
                break
        (run_dir / "result.json").write_text(json.dumps(rec, indent=2, default=str), encoding="utf-8")
        results.append(rec)
        summarise(results, ledger, started)
    summarise(results, ledger, started)
    log(f"finished: {len([r for r in results if 'final' in r])} runs, ledger {ledger.state}")


if __name__ == "__main__":
    main()
