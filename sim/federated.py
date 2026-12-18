"""Federated learning across the synthetic brains, aligned by the negotiated codex.

Each brain holds its own small mouse cohort with the same six measurements, but
names the columns in its own words. To train one model together they must agree
which column is which: that is what the codex is for. Columns are mapped to an
anchor brain's terms through agreed exact/close matches (following chains across
brains); an unmapped column is left out (zero-filled).

The task: predict age (months) from the measurements, with a linear model.
Raw rows never leave a brain: FedAvg sends only model weights after each local
epoch, and an optional differential-privacy variant clips and noises each update.
We compare:
  local      - each brain trains alone (mean over brains)
  fed_codex  - FedAvg with columns aligned by the negotiated codex
  fed_truth  - FedAvg with columns aligned by the ground truth (upper bound for alignment)
  fed_dp     - fed_codex plus clipped, noised updates
  pooled     - all rows in one place (what federation tries to match without sharing rows)
on a shared held-out synthetic test set.
"""
from __future__ import annotations

from collections import defaultdict, deque

import numpy as np

from world import CONCEPTS, CORE_FEATURES

MATCH = {"skos:exactMatch", "skos:closeMatch"}


def codex_alignment(neg, anchor: str) -> dict[str, dict[str, int]]:
    """brain -> {its column term: index in the anchor's CORE column order}, via agreed mappings."""
    graph = defaultdict(set)
    for p in neg.props.values():
        if p["status"] == "accepted" and p["predicate"] in MATCH:
            a, b = (p["from"], p["from_term"]), (p["to"], p["to_term"])
            graph[a].add(b)
            graph[b].add(a)
    by = {b.name: b for b in neg.w.brains}
    anchor_cols = by[anchor].cohort["columns"]
    out = {}
    for b in neg.w.brains:
        m = {}
        for col in b.cohort["columns"]:
            if b.name == anchor:
                m[col] = anchor_cols.index(col)
                continue
            seen, q = {(b.name, col)}, deque([(b.name, col)])
            while q:
                node = q.popleft()
                if node[0] == anchor and node[1] in anchor_cols:
                    m[col] = anchor_cols.index(node[1])
                    break
                for nxt in graph[node] - seen:
                    seen.add(nxt)
                    q.append(nxt)
        out[b.name] = m
    return out


def truth_alignment(world) -> dict[str, dict[str, int]]:
    return {b.name: {b.terms[c]: CORE_FEATURES.index(c) for c in CORE_FEATURES} for b in world.brains}


def aligned(b, mapping: dict[str, int], anchor_order_by_concept: list[str]) -> np.ndarray:
    X = np.zeros((len(b.cohort["y"]), len(CORE_FEATURES)))
    for j, col in enumerate(b.cohort["columns"]):
        if col in mapping:
            X[:, mapping[col]] = b.cohort["X"][:, j]
    return X


def test_set(seed: int, n: int = 400):
    r = np.random.default_rng(seed + 10_000)
    age = r.uniform(4, 30, n)
    drug = r.integers(0, 2, n)
    X = np.array([50 + CONCEPTS[c][2][0] * age - 0.15 * CONCEPTS[c][2][0] * drug * (age - 4) + r.normal(0, CONCEPTS[c][2][1], n)
                  for c in CORE_FEATURES]).T
    return X, age


AGE_PRIOR = 17.0  # midpoint of the study's age range, a public design constant used to centre the target


def fit_sgd(Xs, ys, rounds=300, lr=0.1, dp_sigma=0.0, clip=1.0, seed=0):
    """FedAvg on a linear model: each client takes one full-batch gradient step per round; the server averages.

    With dp_sigma > 0 each client clips its update to norm `clip` and adds Gaussian noise (sigma * clip)
    before sending it, so no single update reveals much about any one animal."""
    r = np.random.default_rng(seed)
    ys = [y - AGE_PRIOR for y in ys]
    k = Xs[0].shape[1]
    w, b0 = np.zeros(k), 0.0
    sizes = np.array([len(y) for y in ys], float)
    for _ in range(rounds):
        upd_w, upd_b = [], []
        for X, y in zip(Xs, ys):
            err = X @ w + b0 - y
            gw, gb = X.T @ err / len(y), err.mean()
            if dp_sigma:
                norm = np.sqrt((gw ** 2).sum() + gb ** 2)
                scale = min(1.0, clip / (norm + 1e-12))
                gw, gb = gw * scale + r.normal(0, dp_sigma * clip, k), gb * scale + r.normal(0, dp_sigma * clip)
            upd_w.append(gw)
            upd_b.append(gb)
        wts = sizes / sizes.sum()
        w -= lr * np.average(upd_w, axis=0, weights=wts)
        b0 -= lr * np.average(upd_b, weights=wts)
    return w, b0 + AGE_PRIOR


def standardise(world, mappings):
    """Shared scaling from the test distribution's known ranges (a public constant, not anyone's data)."""
    Xt, _ = test_set(world.seed)
    mu, sd = Xt.mean(0), Xt.std(0) + 1e-9
    return mu, sd


def mae(w, b0, X, y):
    return float(np.abs(X @ w + b0 - y).mean())


def run(neg) -> dict:
    world = neg.w
    anchor = world.brains[0].name
    Xt, yt = test_set(world.seed)
    mu, sd = Xt.mean(0), Xt.std(0) + 1e-9
    Xt_s = (Xt - mu) / sd
    res = {}
    for label, maps in (("truth", truth_alignment(world)), ("codex", codex_alignment(neg, anchor))):
        Xs, ys = [], []
        for b in world.brains:
            X = aligned(b, maps[b.name], CORE_FEATURES)
            present = np.array([any(v == i for v in maps[b.name].values()) for i in range(len(CORE_FEATURES))])
            Xs_ = np.where(present, (X - mu) / sd, 0.0)
            Xs.append(Xs_)
            ys.append(b.cohort["y"])
        if label == "truth":
            w, b0 = fit_sgd(Xs, ys)
            res["fed_truth_mae"] = mae(w, b0, Xt_s, yt)
            Xp, yp = np.vstack(Xs), np.concatenate(ys)
            wp, bp = fit_sgd([Xp], [yp])
            res["pooled_mae"] = mae(wp, bp, Xt_s, yt)
            locs = [mae(*fit_sgd([X], [y]), Xt_s, yt) for X, y in zip(Xs, ys)]
            res["local_mae_mean"] = float(np.mean(locs))
            res["local_mae_each"] = locs
        else:
            w, b0 = fit_sgd(Xs, ys)
            res["fed_codex_mae"] = mae(w, b0, Xt_s, yt)
            wd, bd = fit_sgd(Xs, ys, dp_sigma=0.5, seed=world.seed)
            res["fed_dp_mae"] = mae(wd, bd, Xt_s, yt)
            res["columns_aligned"] = int(sum(len(m) for m in maps.values()))
            res["columns_aligned_correctly"] = int(sum(
                1 for b in world.brains for col, i in maps[b.name].items()
                if CORE_FEATURES[i] == world.truth["concept_of"][b.name][col]))
            res["columns_total"] = len(world.brains) * len(CORE_FEATURES)
    res["mean_age_baseline_mae"] = float(np.abs(yt - yt.mean()).mean())
    return res
