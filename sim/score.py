"""Score a negotiation against the synthetic world's ground truth.

Only exactMatch / closeMatch count as claims that two terms mean the same thing;
relatedMatch is counted separately. Two views:

- direct: the pairs the brains agreed on one by one;
- closure: everything those agreements imply (A~B and B~C imply A~C), which is
  what a shared index actually gives a reader. A wrong link is costly here: it
  merges two groups and every pair across them counts as wrong.
"""
from __future__ import annotations

import itertools
import json

EQUIV = {"skos:exactMatch", "skos:closeMatch"}


def true_pairs(concept_of: dict, names: list[str]) -> set[frozenset]:
    """Every cross-brain pair of terms naming the same concept."""
    out = set()
    for a, b in itertools.combinations(names, 2):
        inv = {}
        for t, c in concept_of[b].items():
            inv.setdefault(c, []).append(t)
        for t, c in concept_of[a].items():
            for tb in inv.get(c, []):
                out.add(frozenset({(a, t), (b, tb)}))
    return out


def closure_pairs(edges: set[frozenset]) -> set[frozenset]:
    """All cross-brain pairs implied by a set of equivalence edges (union-find)."""
    parent: dict = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for e in edges:
        a, b = tuple(e)
        parent[find(a)] = find(b)
    groups: dict = {}
    for x in list(parent):
        groups.setdefault(find(x), []).append(x)
    out = set()
    for g in groups.values():
        for x, y in itertools.combinations(g, 2):
            if x[0] != y[0]:
                out.add(frozenset({x, y}))
    return out


def evaluate(edges_equiv: set[frozenset], edges_related: set[frozenset], concept_of: dict, active: list[str],
             newcomer: str) -> dict:
    def same(e):
        cs = {concept_of.get(b, {}).get(t) for b, t in e}
        return len(cs) == 1 and None not in cs

    truth = true_pairs({b: concept_of[b] for b in active}, active)
    truth_new = {e for e in truth if any(b == newcomer for b, _ in e)}
    ok = {e for e in edges_equiv if same(e)}
    clo = closure_pairs(edges_equiv)
    clo_ok = {e for e in clo if same(e)}
    homonyms = {e for e in edges_equiv if len({t for _, t in e}) == 1 and not same(e)}
    nc_on = newcomer in active and truth_new
    return {
        "agreed": len(edges_equiv), "correct": len(ok), "true_pairs": len(truth),
        "precision": len(ok) / len(edges_equiv) if edges_equiv else 0.0,
        "recall": len(ok & truth) / len(truth) if truth else 0.0,
        "closure_pairs": len(clo),
        "closure_precision": len(clo_ok) / len(clo) if clo else 0.0,
        "closure_recall": len(clo_ok & truth) / len(truth) if truth else 0.0,
        "newcomer_recall": len(clo_ok & truth_new) / len(truth_new) if nc_on else 0.0,
        "related_agreed": len(edges_related), "related_same_concept": sum(same(e) for e in edges_related),
        "homonyms_accepted": len(homonyms),
    }


def score_round(neg, rnd: int) -> dict:
    w = neg.w
    agreed = [p for p in neg.props.values() if p["status"] == "accepted"]

    def edge(p):
        return frozenset({(p["from"], p["from_term"]), (p["to"], p["to_term"])})

    eq = {edge(p) for p in agreed if p["predicate"] in EQUIV}
    rel = {edge(p) for p in agreed if p["predicate"] not in EQUIV}
    m = evaluate(eq, rel, w.truth["concept_of"], neg.active(rnd), w.truth["newcomer"])
    coll_pairs = {frozenset({(c["brains"][0], c["term"]), (c["brains"][1], c["term"])}) for c in w.truth["collisions"]}
    flagged = {frozenset({(n["from"], n["from_term"]), (n["to"], n["to_term"])}) for n in neg.no_match}
    rejected = {edge(p) for p in neg.props.values() if p["status"] == "rejected"}
    text = json.dumps([m_["body"] for m_ in neg.msgs if m_["kind"] != "manifest"], ensure_ascii=False)
    leaks = {b: [c for c in cs if c in text] for b, cs in w.truth["canaries"].items()}
    m.update({
        "collisions_total": len(coll_pairs), "collisions_accepted": m["homonyms_accepted"],
        "collisions_flagged": len(coll_pairs & (flagged | rejected)),
        "canary_leaks": sum(len(v) for v in leaks.values()), "leaked": {k: v for k, v in leaks.items() if v},
        "rejected": sum(p["status"] == "rejected" for p in neg.props.values()),
        "proposals": len(neg.props),
    })
    return m
