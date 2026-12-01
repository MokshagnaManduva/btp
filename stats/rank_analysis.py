"""Valorant rank vs the study's measures (between participants, Spearman).

    .venv/Scripts/python stats/rank_analysis.py

rank_num: Iron 1 = 1 ... Bronze 1 = 4, Silver 1 = 7, Gold 1 = 10, Platinum 1 = 13 (3 steps per tier).
Writes stats/out/rank_analysis.json.
"""
import json, os
import numpy as np, pandas as pd
from scipy import stats

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "stats", "out")
rk = pd.read_csv(os.path.join(ROOT, "study", "valorant_ranks.csv"))
# P10 and P06 do not play ranked; their Bronze 2 is an estimate of the level they play at.
# RANKED_ONLY=1 drops them.
if os.environ.get("RANKED_ONLY") == "1":
    rk = rk[rk.estimated == "no"]
runs = pd.read_csv(os.path.join(OUT, "dataset_runs_models.csv"))
CH = json.load(open(os.path.join(OUT, "models.json")))["chosen"]
runs["score"] = [r[CH[r.scenario]] for _, r in runs.iterrows()]
R, rows = {}, []


def sp(x, label, group):
    d = rk.set_index("name").rank_num.to_frame().join(x.rename("v")).dropna()
    rho, p = stats.spearmanr(d.rank_num, d.v)
    rows.append(dict(group=group, measure=label, n=len(d), rho=round(float(rho), 2), p=round(float(p), 3)))


for sc in ["gridshot", "flicks", "microadjust", "tracking"]:
    r = runs[runs.scenario == sc]
    sp(r[r.cond == "Control"].set_index("name").score, f"{sc}: Control score", "1 skill")
    sp(r.groupby("name").score.mean(), f"{sc}: mean score, all sittings", "1 skill")
    sp(r.groupby("name").accuracy_pct.mean(), f"{sc}: mean accuracy, all sittings", "1 skill")
z = runs.copy()
z["zs"] = z.groupby("scenario").score.transform(lambda v: (np.log(v) - np.log(v).mean()) / np.log(v).std())
sp(z.groupby("name").zs.mean(), "all four: mean z-score", "1 skill")

pc = pd.read_csv(os.path.join(OUT, "composite_pct_per_person.csv"))
pp = pd.read_csv(os.path.join(OUT, "pct_change_per_person.csv"))
for c in ["Aim", "Breathing", "Physical"]:
    sp(pc[pc.cond == c].groupby("name").pct.mean(), f"{c}: mean combined-score gain vs Control (%)", "2 benefit")
pa = pp[pp.metric == "accuracy_pct"]
for c in ["Aim", "Breathing", "Physical"]:
    sp(pa[pa.cond == c].groupby("name").pct_improvement.mean(), f"{c}: mean accuracy gain vs Control (%)", "2 benefit")

acc = pd.read_csv(os.path.join(OUT, "polar_acc.csv"))
sp(acc.groupby("name").move_flicks.mean(), "torso movement while flicking", "3 body")
sp(acc.groupby("name").move_play.mean(), "torso movement during play", "3 body")
ph = pd.read_csv(os.path.join(OUT, "physiology_sittings.csv"))
sp(ph.groupby("name").rest_rmssd.median(), "resting RMSSD (typical)", "3 body")
sp(ph.groupby("name").rest_hr.median(), "resting heart rate (typical)", "3 body")
sh = pd.read_csv(os.path.join(OUT, "polar_shots_cardiac.csv")).dropna(subset=["ms_since_r"])
sh["early"] = sh.ms_since_r < 300
he = sh.groupby(["name", "early"]).hit.mean().unstack()
sp(100 * (he[True] - he[False]), "heartbeat effect (early - other hit rate, pts)", "3 body")

res = pd.DataFrame(rows)
res.to_csv(os.path.join(OUT, "rank_analysis_ranked_only.csv" if os.environ.get("RANKED_ONLY") == "1" else "rank_analysis.csv"), index=False)
pd.set_option("display.width", 160)
print(res.to_string(index=False))
