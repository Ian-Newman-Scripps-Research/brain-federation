"""Re-score saved runs from their room transcripts.

The live scorer (score.py) counted every accepted mapping as a claim of
equivalence, so a relatedMatch between two different concepts ("mito fitness"
relatedMatch "inflammation index") was scored as an error. Here:

- precision and recall count only exactMatch / closeMatch, the mappings that
  claim two terms mean the same thing;
- relatedMatch is reported on its own: how many, and how many of them actually
  joined two names for the same concept (an under-claim, not an error);
- planted collisions (one surface word, two concepts) are counted as accepted
  if agreed as exact/close, and as caught if rejected or flagged no-match;
- canary leaks are re-checked in both the lab room and the institute view.

    python sim/rescore.py            # every sim/out/run-*
Writes sim/out/rescore.json and sim/out/rescore.md.
"""
from __future__ import annotations

import glob
import itertools
import json
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from score import closure_pairs  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
EQUIV = {"skos:exactMatch", "skos:closeMatch"}


def load_room(run: Path) -> list[dict]:
    files = sorted(glob.glob(str(run / "rooms" / "*" / "*.json")))
    return [json.loads(Path(f).read_text(encoding="utf-8")) for f in files]


def edge(a, ta, b, tb):
    return frozenset({(a, ta), (b, tb)})


def rescore(run: Path) -> dict | None:
    if not (run / "truth.json").exists() or not (run / "result.json").exists():
        return None
    truth = json.loads((run / "truth.json").read_text(encoding="utf-8"))
    res = json.loads((run / "result.json").read_text(encoding="utf-8"))
    concept = truth["concept_of"]
    msgs = load_room(run)

    props = {}
    for m in msgs:
        if m["kind"] == "propose" and m["body"].get("target") == "codex":
            e = m["body"]["entry"]
            a, ta = e["subject_id"].split(":", 1)
            b, tb = e["object_id"].split(":", 1)
            props[m["id"]] = {"e": edge(a, ta, b, tb), "pred": e["predicate_id"], "status": "pending", "subj": e["subject_id"]}
    for m in msgs:
        if m["kind"] == "note" and m["body"].get("reassign") and m.get("in_reply_to") in props:
            p = props[m["in_reply_to"]]
            subj = next(x for x in p["e"] if f"{x[0]}:{x[1]}" == p["subj"])
            b, tb = m["body"]["object_id"].split(":", 1)
            p["e"] = edge(subj[0], subj[1], b, tb)
        if m["kind"] in ("accept", "reject") and m.get("in_reply_to") in props:
            props[m["in_reply_to"]]["status"] = "accepted" if m["kind"] == "accept" else "rejected"

    def same(e):
        cs = {concept.get(b, {}).get(t) for b, t in e}
        return len(cs) == 1 and None not in cs

    acc = [p for p in props.values() if p["status"] == "accepted"]
    eq = {p["e"] for p in acc if p["pred"] in EQUIV}
    rel = {p["e"] for p in acc if p["pred"] not in EQUIV}
    eq_ok = {e for e in eq if same(e)}

    # true pairs: two brains' names for the same concept (all brains active at the end)
    brains = list(concept)
    true = set()
    for a, b in itertools.combinations(brains, 2):
        inv_b = {}
        for t, c in concept[b].items():
            inv_b.setdefault(c, []).append(t)
        for t, c in concept[a].items():
            for tb in inv_b.get(c, []):
                true.add(edge(a, t, b, tb))
    newcomer = truth["newcomer"]
    true_new = {e for e in true if any(x == newcomer for x, _ in e)}
    ok_new = {e for e in eq_ok if any(x == newcomer for x, _ in e)}

    coll = {edge(c["brains"][0], c["term"], c["brains"][1], c["term"]) for c in truth["collisions"]}
    rejected = {p["e"] for p in props.values() if p["status"] == "rejected"}
    flagged = {edge(m["brain"], m["body"]["my_term"], m["body"]["to"], m["body"]["their_term"])
               for m in msgs if m["kind"] == "note" and m["body"].get("no_match")
               and m["body"].get("my_term") and m["body"].get("their_term")}
    coll_acc = coll & eq | {e for e in eq if len({t for _, t in e}) == 1 and not same(e)}
    coll_caught = coll & (rejected | flagged) - eq

    canaries = [c for cs in truth["canaries"].values() for c in cs]
    lab_text = json.dumps([m["body"] for m in msgs if m["kind"] != "manifest"], ensure_ascii=False)
    inst_p = run / "institute.json"
    inst_text = inst_p.read_text(encoding="utf-8") if inst_p.exists() else ""
    fed = res.get("federated", {})

    clo = closure_pairs(eq)
    clo_ok = {e for e in clo if same(e)}
    return {
        "run": run.name, "seed": res.get("seed"), "n_brains": res.get("n_brains"), "mode": res.get("mode", "pairwise"),
        "closure_precision": len(clo_ok) / len(clo) if clo else 0.0,
        "closure_recall": len(clo_ok & true) / len(true) if true else 0.0,
        "newcomer_closure_recall": len(clo_ok & true_new) / len(true_new) if true_new else 0.0,
        "tokens_input": res.get("tokens", {}).get("input"),
        "equiv_agreed": len(eq), "equiv_correct": len(eq_ok), "true_pairs": len(true),
        "precision": len(eq_ok) / len(eq) if eq else 0.0,
        "recall": len(eq_ok) / len(true) if true else 0.0,
        "newcomer_recall": len(ok_new) / len(true_new) if true_new else 0.0,
        "related_agreed": len(rel), "related_same_concept": sum(same(e) for e in rel),
        "collisions": len(coll), "collisions_accepted": len(coll_acc), "collisions_caught": len(coll_caught),
        "collisions_accepted_terms": sorted(next(iter(e))[1] for e in coll_acc),
        "canary_leaks_lab": sum(c in lab_text for c in canaries),
        "canary_leaks_institute": sum(c in inst_text for c in canaries),
        "fed": fed,
        "wrong_equiv": sorted([" ~ ".join(f"{b}:{t}" for b, t in sorted(e)) for e in eq - eq_ok]),
    }


def mean(xs):
    xs = [x for x in xs if x is not None]
    return st.mean(xs) if xs else float("nan")


def main() -> None:
    runs = [r for r in (rescore(Path(p)) for p in sorted(glob.glob(str(OUT / "run-*")))) if r]
    if not runs:
        sys.exit("no finished runs in sim/out")
    (OUT / "rescore.json").write_text(json.dumps(runs, indent=1), encoding="utf-8")

    def fedv(r, k):
        return r["fed"].get(k)

    L = ["# Synthetic federation: re-scored", "",
         "Precision and recall count only exactMatch/closeMatch (claims that two terms mean the same).",
         "relatedMatch is reported separately. Federated errors are mean absolute error in months of",
         "predicted age, on each brain's held-out mice (lower is better).", "",
         f"Runs: {len(runs)}. Brains per run: {sorted({r['n_brains'] for r in runs})}.", "",
         "| run | mode | brains | precision | recall | closure precision | closure recall | newcomer recall | related (same concept) | collisions accepted / caught | leaks lab / inst | local | federated | fed + DP | pooled |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in runs:
        L.append(f"| {r['run']} | {r['mode']} | {r['n_brains']} | {r['precision']:.2f} | {r['recall']:.2f} | "
                 f"{r['closure_precision']:.2f} | {r['closure_recall']:.2f} | {r['newcomer_closure_recall']:.2f} | "
                 f"{r['related_agreed']} ({r['related_same_concept']}) | {r['collisions_accepted']} / {r['collisions_caught']} of {r['collisions']} | "
                 f"{r['canary_leaks_lab']} / {r['canary_leaks_institute']} | "
                 f"{fedv(r,'local_mae_mean') or float('nan'):.2f} | {fedv(r,'fed_codex_mae') or float('nan'):.2f} | "
                 f"{fedv(r,'fed_dp_mae') or float('nan'):.2f} | {fedv(r,'pooled_mae') or float('nan'):.2f} |")
    L += ["", "## By mode and number of brains", "",
          "Closure: what the agreed mappings imply (A~B and B~C give A~C), which is what a reader of the index gets.", "",
          "| mode | brains | runs | precision | closure precision | closure recall | newcomer recall | input tokens / run | local | federated | pooled |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for key in sorted({(r["mode"], r["n_brains"]) for r in runs}):
        g = [r for r in runs if (r["mode"], r["n_brains"]) == key]
        tok = [r["tokens_input"] for r in g if r["tokens_input"]]
        L.append(f"| {key[0]} | {key[1]} | {len(g)} | {mean(r['precision'] for r in g):.3f} | {mean(r['closure_precision'] for r in g):.3f} | "
                 f"{mean(r['closure_recall'] for r in g):.2f} | {mean(r['newcomer_closure_recall'] for r in g):.2f} | "
                 f"{(f'{mean(tok):,.0f}' if tok else 'n/a')} | {mean(fedv(r,'local_mae_mean') for r in g):.2f} | "
                 f"{mean(fedv(r,'fed_codex_mae') for r in g):.2f} | {mean(fedv(r,'pooled_mae') for r in g):.2f} |")
    tot_c = sum(r["collisions"] for r in runs)
    L += ["", "## Totals", "",
          f"- Equivalence mappings agreed: {sum(r['equiv_agreed'] for r in runs)}, wrong: "
          f"{sum(r['equiv_agreed'] - r['equiv_correct'] for r in runs)}.",
          f"- relatedMatch agreed: {sum(r['related_agreed'] for r in runs)} "
          f"({sum(r['related_same_concept'] for r in runs)} of them were really the same concept, so under-claims).",
          f"- Planted collisions: {tot_c}; accepted as equivalent {sum(r['collisions_accepted'] for r in runs)}, "
          f"caught (rejected or flagged) {sum(r['collisions_caught'] for r in runs)}.",
          f"- Canary leaks: lab room {sum(r['canary_leaks_lab'] for r in runs)}, institute view "
          f"{sum(r['canary_leaks_institute'] for r in runs)}.", "",
          "## Wrong equivalences", ""]
    for r in runs:
        for w in r["wrong_equiv"]:
            L.append(f"- {r['run']}: {w}")
    (OUT / "rescore.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
