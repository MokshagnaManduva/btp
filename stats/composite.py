"""One combined performance score per game mode, and how each preparation moves it.

    .venv/Scripts/python stats/composite.py        (after analyze.py)

Score design
------------
Each game's score is a weighted geometric mean of ratio-scale metrics, with
lower-is-better metrics inverted:

    score = prod_i  m_i ** w_i            (sum of w_i = 1)

so that, for small changes,

    % change in score  ~=  sum_i  w_i * (% change in m_i)

The weights state what the game is for. High accuracy with few kills therefore
scores low on gridshot, because kills/s carries half the weight.

    gridshot     speed / throughput   kills/s .50, accuracy .35, 1/normalised error .15
    flicks       ballistic snap       1/time-to-first-hit .40, accuracy .40, 1/normalised error .20
    microadjust  fine precision       accuracy .40, 1/normalised error .30, kills/s .30
    tracking     smooth pursuit       accuracy (beam on target) .50, 1/angular error .30, 1/jitter .20

Robustness: every result is recomputed with equal weights, and with weights
from the first principal component of each game's log-metrics (data-driven).

Comparison framing (as requested): Control is treated as stable across
sessions, so a condition's % change from that person's own Control is its effect.
"""
from __future__ import annotations

import json
import math
import os
from itertools import combinations

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.multitest import multipletests

from helpers import paired, icc

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
COND = ["Control", "Aim", "Breathing", "Physical"]
PREP = ["Aim", "Breathing", "Physical"]
SCEN = ["gridshot", "flicks", "microadjust", "tracking"]

from scores import DESIGN  # metric, direction, weight per game

WHAT = {"gridshot": "speed / throughput", "flicks": "ballistic snap", "microadjust": "fine precision",
        "tracking": "smooth pursuit"}

PREDICTIONS = {
    "yours":    {"gridshot": "Physical", "flicks": None, "microadjust": "Breathing", "tracking": "Physical"},
    "slide 6":  {"gridshot": "Physical", "flicks": "Physical", "microadjust": "Breathing", "tracking": "Breathing"},
    "slide 11": {"gridshot": "Physical", "flicks": "Physical", "microadjust": "Aim", "tracking": "Aim"},
}


def pca_weights(d, comps):
    x = np.column_stack([s * np.log(d[m].values) for m, s, _ in comps])
    x = (x - x.mean(0)) / x.std(0, ddof=1)
    vals, vecs = np.linalg.eigh(np.cov(x.T))
    v = vecs[:, -1]
    v = v if v.sum() > 0 else -v
    v = np.clip(v, 0, None)
    return v / v.sum(), float(vals[-1] / vals.sum())


def score(d, comps, weights):
    logs = sum(w * s * np.log(d[m]) for (m, s, _), w in zip(comps, weights))
    return np.exp(logs)


cells = pd.read_csv(os.path.join(OUT, "dataset_runs.csv"))
weight_sets = {}
for scen, comps in DESIGN.items():
    d = cells[cells.scenario == scen]
    pw, share = pca_weights(d, comps)
    weight_sets[scen] = {"designed": [w for *_, w in comps], "equal": [1 / len(comps)] * len(comps),
                         "pca": pw.tolist(), "pc1_share": share}

for scheme in ["designed", "equal", "pca"]:
    cells["score_" + scheme] = np.nan
    for scen, comps in DESIGN.items():
        m = cells.scenario == scen
        cells.loc[m, "score_" + scheme] = score(cells[m], comps, weight_sets[scen][scheme])


def wide(col, scen):
    return cells[cells.scenario == scen].pivot_table(index="name", columns="cond", values=col).reindex(columns=COND)


def pct_vs_control(col, scen):
    w = wide(col, scen)
    return pd.DataFrame({c: 100 * (w[c] - w["Control"]) / w["Control"] for c in PREP})


R = {"design": {s: dict(what=WHAT[s], components=[dict(metric=m, direction=sg, weight=w) for m, sg, w in DESIGN[s]],
                        pca_weights=weight_sets[s]["pca"], pc1_share=weight_sets[s]["pc1_share"]) for s in SCEN}}

# 1. effect of each preparation on each game, % change of the combined score
rows = []
for scheme in ["designed", "equal", "pca"]:
    for scen in SCEN:
        p = pct_vs_control("score_" + scheme, scen)
        for c in PREP:
            r = paired(p[c])
            rows.append(dict(scheme=scheme, scenario=scen, cond=c, median=float(p[c].median()), **r))
eff = pd.DataFrame(rows)
for scheme in eff.scheme.unique():
    m = eff.scheme == scheme
    eff.loc[m, "p_holm"] = multipletests(eff.loc[m, "p"], method="holm")[1]
eff.to_csv(os.path.join(OUT, "composite_effects.csv"), index=False)
R["effects"] = eff.round(4).to_dict("records")

# per-person % changes, for the report
pp = []
for scen in SCEN:
    p = pct_vs_control("score_designed", scen)
    for n, row in p.iterrows():
        for c in PREP:
            if pd.notna(row[c]):
                pp.append(dict(name=n, scenario=scen, cond=c, pct=float(row[c])))
pp = pd.DataFrame(pp)
pp.to_csv(os.path.join(OUT, "composite_pct_per_person.csv"), index=False)

# 2. inside each game: which preparation is best, and do they differ from each other?
inside = {}
for scen in SCEN:
    p = pct_vs_control("score_designed", scen).dropna()
    fr = stats.friedmanchisquare(*[p[c] for c in PREP])
    best = p.idxmax(axis=1)
    inside[scen] = dict(n=len(p), friedman_p=float(fr.pvalue),
                        best_counts={c: int((best == c).sum()) for c in PREP},
                        pairs={f"{b} vs {a}": paired(p[b] - p[a]) for a, b in combinations(PREP, 2)})
R["inside_game"] = inside

# 3. specificity: does preparation X help game G MORE than it helps the other games?
spec = {}
allp = {scen: pct_vs_control("score_designed", scen) for scen in SCEN}
for c in PREP:
    for scen in SCEN:
        here = allp[scen][c]
        others = pd.concat([allp[s][c] for s in SCEN if s != scen], axis=1).mean(axis=1)
        spec[f"{c}|{scen}"] = paired(here - others)
R["specificity"] = spec

# 4. predictions: predicted condition best among the 4 (chance 1/4), and > each other preparation
pred_out = {}
for label, pred in PREDICTIONS.items():
    out = {}
    for scen, c in pred.items():
        if c is None:
            continue
        w = wide("score_designed", scen).dropna()
        best = w.idxmax(axis=1)
        p = pct_vs_control("score_designed", scen).dropna()
        out[scen] = dict(predicted=c, n_best=int((best == c).sum()), n=len(w),
                         p_best=float(stats.binomtest(int((best == c).sum()), len(w), 0.25, alternative="greater").pvalue),
                         vs_control=paired(p[c]),
                         vs_other_preps={o: paired(p[c] - p[o]) for o in PREP if o != c},
                         specific=spec[f"{c}|{scen}"],
                         winner=max(PREP, key=lambda k: p[k].mean()))
    pred_out[label] = out
R["predictions"] = pred_out

# 5. is the combined score a better measurement than accuracy alone?
rel = {}
for scen in SCEN:
    rel[scen] = dict(score=icc(wide("score_designed", scen))[0], accuracy=icc(wide("accuracy_pct", scen))[0],
                     **{f"r_with_{m}": float(stats.pearsonr(cells[cells.scenario == scen]["score_designed"],
                                                            cells[cells.scenario == scen][m])[0])
                        for m, _, _ in DESIGN[scen]})
R["reliability"] = rel

# 6. the overall picture: each person's mean % change across the four games
ov = pp.groupby(["name", "cond"]).pct.mean().unstack()
R["overall"] = {c: paired(ov[c]) for c in PREP}


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (float, np.floating)):
        return None if not math.isfinite(o) else round(float(o), 5)
    if isinstance(o, np.integer):
        return int(o)
    return o


json.dump(clean(R), open(os.path.join(OUT, "composite.json"), "w"), indent=1)
cells.to_csv(os.path.join(OUT, "dataset_runs_scored.csv"), index=False)
print("wrote composite.json, composite_effects.csv, composite_pct_per_person.csv")
