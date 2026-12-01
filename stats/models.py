"""Compare candidate scoring models per game, pick one on measurement quality,
then test the preparations with it -- and with every other model, for robustness.

    .venv/Scripts/python stats/models.py        (after analyze.py and composite.py)

Selection is deliberately blind to the conditions. Models are ranked on how
consistently they rank the same people across their four sittings (ICC 3,1)
and how noisy one person's score is (SEM as % of the mean). Which preparation
"wins" under a model plays no part in choosing it. Only models that reward speed
AND accuracy are eligible on the three click games, because that is the job:
high accuracy with few kills must not score well.

Candidate models
  accuracy        hits / shots (baseline, not eligible on click games)
  kills/s         throughput alone (baseline, not eligible)
  game-style      kills/s x accuracy  (Aim Labs-like: speed with a miss penalty)
                  flicks: accuracy / time-to-first-hit
  weighted        designed weighted geometric score   (composite.py)
  equal           equal-weight geometric score
  pca             data-weighted geometric score
  z-composite     mean of standardised, sign-aligned components (SD units)
  fitts           effective throughput, bits/s (ISO 9241-9): log2(Ae/We + 1) / MT,
                  We = 4.133 x per-axis SD of the endpoint error, misses included
                  (click games only)
  tracking adds   time on target, 1 / angular error
"""
from __future__ import annotations

import glob
import warnings
warnings.filterwarnings("ignore")
import json
import math
import os
from itertools import combinations

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.multitest import multipletests

from helpers import paired, icc, lmm

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "out")
COND = ["Control", "Aim", "Breathing", "Physical"]
PREP = ["Aim", "Breathing", "Physical"]
SCEN = ["gridshot", "flicks", "microadjust", "tracking"]

cells = pd.read_csv(os.path.join(OUT, "dataset_runs_scored.csv"))
from scores import DESIGN  # noqa: E402  same components as the weighted score


# ------------------------------------------------------------- Fitts' throughput

def sph_angle(az1, el1, az2, el2):
    a1, e1, a2, e2 = map(np.radians, (az1, el1, az2, el2))
    c = np.sin(e1) * np.sin(e2) + np.cos(e1) * np.cos(e2) * np.cos(a1 - a2)
    return np.degrees(np.arccos(np.clip(c, -1, 1)))


def we_from_radial(err):
    """Effective width from radial endpoint errors: for an isotropic bivariate
    normal, each axis has variance E[r^2]/2, and We = 4.133 x that SD."""
    err = np.asarray(err, float)
    return 4.133 * math.sqrt(np.mean(err ** 2) / 2)


def throughput():
    out = {}
    for scen in ["gridshot", "microadjust"]:
        for f in glob.glob(os.path.join(ROOT, "analysis", scen, "*", "shots.csv")):
            s = pd.read_csv(f)
            s = s[s.run_id.isin(cells.run_id)].sort_values(["run_id", "row_id"])
            for rid, g in s.groupby("run_id"):
                a = sph_angle(g.aim_az_deg.shift(), g.aim_el_deg.shift(), g.aim_az_deg, g.aim_el_deg)
                mt = g.inter_shot_interval_s
                ok = mt.notna() & (mt > 0) & a.notna()
                we = we_from_radial(g.angular_error_deg.dropna())
                out[rid] = math.log2(a[ok].mean() / we + 1) / mt[ok].mean()
    for f in glob.glob(os.path.join(ROOT, "analysis", "flicks", "*", "trials.csv")):
        t = pd.read_csv(f)
        t = t[t.run_id.isin(cells.run_id)]
        sh = pd.read_csv(f.replace("trials.csv", "shots.csv"))
        for rid, g in t.groupby("run_id"):
            g = g.dropna(subset=["initial_angular_error_deg", "time_to_first_hit_s"])
            we = we_from_radial(sh[sh.run_id == rid].angular_error_deg.dropna())
            out[rid] = math.log2(g.initial_angular_error_deg.mean() / we + 1) / g.time_to_first_hit_s.mean()
    return out


tp = throughput()
cells["fitts"] = cells.run_id.map(tp)

# ------------------------------------------------------------- the candidate set

cells["acc"] = cells.accuracy_pct
cells["kps"] = cells.kills_per_second
cells["inv_ttfh"] = 1 / cells.time_to_first_hit_s
cells["tot"] = cells.time_on_target_pct
cells["inv_err"] = 1 / cells.angular_error_deg
cells["game_style"] = np.where(cells.scenario == "flicks",
                               (cells.accuracy_pct / 100) / cells.time_to_first_hit_s,
                               cells.kills_per_second * cells.accuracy_pct / 100)
cells["weighted"] = cells.score_designed
cells["equal"] = cells.score_equal
cells["pca"] = cells.score_pca
cells["zcomp"] = np.nan
for scen, comps in DESIGN.items():
    m = cells.scenario == scen
    z = [sg * (np.log(cells.loc[m, k]) - np.log(cells.loc[m, k]).mean()) / np.log(cells.loc[m, k]).std()
         for k, sg, _ in comps]
    cells.loc[m, "zcomp"] = sum(z) / len(z)

CANDIDATES = {
    "gridshot":    ["acc", "kps", "game_style", "weighted", "equal", "pca", "zcomp", "fitts"],
    "flicks":      ["acc", "kps", "inv_ttfh", "game_style", "weighted", "equal", "pca", "zcomp", "fitts"],
    "microadjust": ["acc", "kps", "game_style", "weighted", "equal", "pca", "zcomp", "fitts"],
    "tracking":    ["acc", "tot", "inv_err", "weighted", "equal", "pca", "zcomp"],
}
LABEL = {"acc": "accuracy", "kps": "kills/s", "inv_ttfh": "speed of first hit", "tot": "time on target",
         "inv_err": "closeness (1/error)", "game_style": "game-style", "weighted": "weighted (designed)",
         "equal": "equal-weight", "pca": "data-weighted (PCA)", "zcomp": "z-composite", "fitts": "Fitts throughput"}
SPEED_AND_ACC = {"game_style", "weighted", "equal", "pca", "zcomp", "fitts"}
RATIO = lambda m: m != "zcomp"  # noqa: E731


def wide(col, scen):
    return cells[cells.scenario == scen].pivot_table(index="name", columns="cond", values=col).reindex(columns=COND)


def sem_pct(w):
    x = w.dropna().values
    n, k = x.shape
    gm = x.mean()
    resid = x - x.mean(1, keepdims=True) - x.mean(0, keepdims=True) + gm
    mse = (resid ** 2).sum() / ((n - 1) * (k - 1))
    return 100 * math.sqrt(mse) / abs(gm)


# --------------------------------------------------- 1. measurement quality only

quality = []
for scen, cands in CANDIDATES.items():
    for m in cands:
        w = wide(m, scen)
        i3, i2, n = icc(w)
        eligible = (m in SPEED_AND_ACC) if scen != "tracking" else (m != "inv_err")
        quality.append(dict(scenario=scen, model=m, label=LABEL[m], icc3=i3, icc2=i2,
                            sem_pct=sem_pct(w) if RATIO(m) else None, eligible=eligible))
quality = pd.DataFrame(quality)
# rank: ICC(3,1) first; ICC(2,1) breaks near-ties
quality["rank"] = quality.groupby("scenario").icc3.rank(ascending=False, method="first")
chosen = {}
for scen in SCEN:
    q = quality[(quality.scenario == scen) & quality.eligible].sort_values(["icc3", "icc2"], ascending=False)
    chosen[scen] = q.iloc[0].model
quality["chosen"] = [chosen[s] == m for s, m in zip(quality.scenario, quality.model)]
quality.to_csv(os.path.join(OUT, "model_quality.csv"), index=False)

# ---------------------------------- 2. preparation effects under EVERY model

eff = []
for scen, cands in CANDIDATES.items():
    for m in cands:
        w = wide(m, scen)
        for c in PREP:
            if RATIO(m):
                d = 100 * (w[c] - w["Control"]) / w["Control"]
                unit = "%"
            else:
                d = w[c] - w["Control"]
                unit = "SD"
            r = paired(d)
            eff.append(dict(scenario=scen, model=m, label=LABEL[m], cond=c, unit=unit, chosen=chosen[scen] == m, **r))
eff = pd.DataFrame(eff)
eff.to_csv(os.path.join(OUT, "model_effects_all.csv"), index=False)

# ------------------------------------- 3. the chosen model, in full

best = {}
sel_rows = eff[eff.chosen].copy()
sel_rows["p_holm"] = multipletests(sel_rows.p, method="holm")[1]
for scen in SCEN:
    m = chosen[scen]
    w = wide(m, scen)
    pct = pd.DataFrame({c: 100 * (w[c] - w["Control"]) / w["Control"] for c in PREP})
    d = cells[cells.scenario == scen].copy()
    d["log_score"] = np.log(d[m]) if RATIO(m) else d[m]
    mm = lmm("log_score ~ C(cond, Treatment('Control'))", d)
    mixed = {k.split("T.")[-1].rstrip("]"): dict(pct=float(100 * (math.exp(v) - 1)) if RATIO(m) else float(v),
                                                  p=float(mm.pvalues[k]))
             for k, v in mm.fe_params.items() if "cond" in k}
    comp = pct.dropna()
    fr = stats.friedmanchisquare(*[comp[c] for c in PREP])
    winners = comp.idxmax(axis=1)
    best[scen] = dict(
        model=m, label=LABEL[m],
        effects={c: dict(**sel_rows[(sel_rows.scenario == scen) & (sel_rows.cond == c)].iloc[0][
            ["n", "mean", "ci_lo", "ci_hi", "dz", "p", "p_wilcoxon", "p_holm", "bf10", "n_pos", "n_neg"]].to_dict(),
                         mixed_pct=mixed[c]["pct"], mixed_p=mixed[c]["p"]) for c in PREP},
        between_preps=dict(friedman_p=float(fr.pvalue), best_counts={c: int((winners == c).sum()) for c in PREP},
                           pairs={f"{b} vs {a}": paired(comp[b] - comp[a]) for a, b in combinations(PREP, 2)}),
        per_person={n: {c: (None if pd.isna(v) else float(v)) for c, v in row.items()} for n, row in pct.iterrows()},
    )
# does one preparation help one game more than the others? (chosen models)
pcts = {s: pd.DataFrame({c: 100 * (wide(chosen[s], s)[c] - wide(chosen[s], s)["Control"]) /
                         wide(chosen[s], s)["Control"] for c in PREP}) for s in SCEN}
spec = {}
for c in PREP:
    for s in SCEN:
        others = pd.concat([pcts[o][c] for o in SCEN if o != s], axis=1).mean(axis=1)
        spec[f"{c}|{s}"] = paired(pcts[s][c] - others)

# ------------------------------------------- 4. robustness across all models
robust = {}
for scen in SCEN:
    e = eff[(eff.scenario == scen) & eff.model.isin(quality[(quality.scenario == scen) & quality.eligible].model)]
    for c in PREP:
        x = e[e.cond == c]
        robust[f"{scen}|{c}"] = dict(n_models=len(x), n_positive=int((x["mean"] > 0).sum()),
                                     n_p05=int((x.p < 0.05).sum()), p_range=[float(x.p.min()), float(x.p.max())])
    # which preparation tops the game, per model
    tops = e.loc[e.groupby("model")["dz"].idxmax(), ["model", "cond"]]
    robust[f"{scen}|top"] = tops.set_index("model").cond.to_dict()


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (float, np.floating)):
        return None if not math.isfinite(o) else round(float(o), 5)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


json.dump(clean(dict(quality=quality.to_dict("records"), chosen=chosen, best=best, specificity=spec,
                     robustness=robust)), open(os.path.join(OUT, "models.json"), "w"), indent=1)
cells.to_csv(os.path.join(OUT, "dataset_runs_models.csv"), index=False)
print("chosen:", chosen)
