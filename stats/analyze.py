"""Full analysis of the warm-up study.

    .venv/Scripts/python stats/analyze.py

Writes stats/out/*.csv and stats/out/results.json. Reads nothing it writes, and
changes nothing outside stats/out/. See stats/README.md for what each part
tests and why.
"""

from __future__ import annotations

import json
import math
import os
import warnings
from itertools import combinations

import numpy as np
import pandas as pd
from scipy import stats, integrate
import statsmodels.formula.api as smf
from statsmodels.stats.multitest import multipletests

from load import build, CONDITIONS, SHORT, SCENARIOS, METRICS, PILOT

warnings.filterwarnings("ignore")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
os.makedirs(OUT, exist_ok=True)
R = {}                                          # everything that goes in results.json
from helpers import (COND, RNG, jzs_bf10, boot_ci, paired, n_for_power, mde, wide, icc, lmm, lrt, fmt_p)  # noqa: E402

# ==================================================================== the data

cells, sit, dropped = build()
# a robust "typical rest" per person, for sittings whose own rest was not restful
trait_rest = sit.groupby("name").rest_hr.median().rename("trait_rest_hr")
sit = sit.merge(trait_rest, on="name")
sit["d_hr_play_trait"] = sit.play_hr - sit.trait_rest_hr
cells = cells.merge(trait_rest, on="name")
cells["d_hr_run_trait"] = cells.hr_run - cells.trait_rest_hr
cells.to_csv(os.path.join(OUT, "dataset_runs.csv"), index=False)
sit.to_csv(os.path.join(OUT, "physiology_sittings.csv"), index=False)

order = cells.drop_duplicates(["name", "cond"]).pivot(index="name", columns="session_index", values="cond")
dates = (cells.drop_duplicates(["name", "cond"]).assign(d=lambda x: x.start_time.str[:10])
         .pivot(index="name", columns="session_index", values="d"))
gaps = cells.drop_duplicates(["name", "cond"]).sort_values(["name", "session_index"])
gaps = gaps.groupby("name").days_since_first.apply(lambda s: s.diff().dropna().round(1).tolist())
R["design"] = dict(
    n_participants=int(cells.name.nunique()),
    n_sittings=int(cells.drop_duplicates(["name", "cond"]).shape[0]),
    n_runs=int(len(cells)),
    complete=sorted(order.dropna().index.tolist()),
    incomplete={n: [c for c in COND if c not in order.loc[n].values] for n in order.index if order.loc[n].isna().any()},
    pilot=sorted(PILOT),
    order={n: order.loc[n].dropna().tolist() for n in order.index},
    dates={n: dates.loc[n].dropna().tolist() for n in dates.index},
    gaps_days=gaps.to_dict(),
    dropped_duplicate_runs=dropped.run_id.tolist(),
    scenario_order="gridshot -> flicks -> microadjust -> tracking in every sitting",
    position_of_condition=cells.drop_duplicates(["name", "cond"]).groupby("cond").session_index
        .agg(lambda s: dict(s.value_counts().sort_index())).to_dict(),
)


# ===================================================== A. manipulation check

mc = {}
b = sit[sit.cond == "Breathing"]
mc["breathing"] = dict(
    n=len(b),
    paced_peak_hz=b.paced_resp_hz.round(3).tolist(),
    paced_peak_in_0_08_0_11=int(b.paced_resp_hz.between(0.075, 0.115).sum()),
    rest_peak_hz_median=float(b.rest_resp_hz.median()),
    sdnn_rest_to_paced=paired(b.paced_sdnn - b.rest_sdnn),
    rmssd_rest_to_paced=paired(b.paced_rmssd - b.rest_rmssd),
    sdnn_ratio_median=float((b.paced_sdnn / b.rest_sdnn).median()),
    rows=b[["name", "rest_resp_hz", "paced_resp_hz", "rest_sdnn", "paced_sdnn", "rest_rmssd", "paced_rmssd"]]
        .round(3).to_dict("records"),
)
p = sit[sit.cond == "Physical"]
mc["physical"] = dict(
    n=len(p), all_reached_target=bool(p.reached_target.all()),
    time_to_target_s=p.set_index("name").time_to_target_s.round(0).to_dict(),
    time_to_target_median=float(p.time_to_target_s.median()),
    peak_pct_above_rest=p.set_index("name").peak_pct_above_rest.round(1).to_dict(),
    rows=p[["name", "rest_hr", "trait_rest_hr", "target_hr", "march_peak_hr", "time_to_target_s",
            "play_hr", "d_hr_play", "d_hr_play_trait"]].round(1).to_dict("records"),
)
# heart rate during play, by condition, against the same person's Control
play = sit.pivot(index="name", columns="cond", values="d_hr_play")
play_t = sit.pivot(index="name", columns="cond", values="d_hr_play_trait")
rm = sit.pivot(index="name", columns="cond", values="play_rmssd")
mc["play_dhr_by_cond"] = {c: dict(mean=float(play[c].mean()), sd=float(play[c].std()),
                                  mean_trait=float(play_t[c].mean())) for c in COND}
mc["play_dhr_vs_control"] = {c: paired(play[c] - play["Control"]) for c in COND[1:]}
mc["play_dhr_trait_vs_control"] = {c: paired(play_t[c] - play_t["Control"]) for c in COND[1:]}
mc["play_rmssd_vs_control"] = {c: paired(rm[c] - rm["Control"]) for c in COND[1:]}
mc["play_rmssd_by_cond"] = {c: float(rm[c].mean()) for c in COND}
# the old correlate.py anchors, for the record
mc["note_baseline_anchor"] = ("correlate.py was run with pre-trial anchors on Control/Aim and recording-start "
                              "on Breathing/Physical. Under Aim warmup the pre-trial window is the aim routine. "
                              "All physiology here is recomputed with rest = first 120 s of every recording.")
# within-sitting decay of the physical arousal: HR above trait rest by scenario position
dec = cells[cells.cond == "Physical"].groupby("scenario_position").d_hr_run_trait.agg(["mean", "sd" if False else "std", "count"])
mc["physical_hr_by_position"] = dec.round(2).reset_index().to_dict("records")
dec_all = cells.groupby(["cond", "scenario_position"]).d_hr_run_trait.mean().unstack().round(2)
mc["dhr_trait_by_cond_position"] = dec_all.to_dict("index")
R["manipulation"] = mc


# ============================================================ B. primary outcome
# accuracy, each condition against the same person's Control, per scenario

rows = []
for scen in SCENARIOS:
    w = wide(cells, "accuracy_pct", scen)
    for c in COND[1:]:
        r = paired(w[c] - w["Control"])
        rows.append(dict(scenario=scen, cond=c, metric="accuracy_pct", **r))
prim = pd.DataFrame(rows)
prim["p_holm"] = multipletests(prim.p, method="holm")[1]
prim["p_fdr"] = multipletests(prim.p, method="fdr_bh")[1]
prim.to_csv(os.path.join(OUT, "primary_accuracy_vs_control.csv"), index=False)
R["primary"] = prim.round(4).to_dict("records")

# per-condition means and within-person-corrected SEs (Morey 2008)
desc = []
for scen in SCENARIOS:
    for metric in METRICS:
        w = wide(cells, metric, scen).dropna()
        if w.empty:
            continue
        k = w.shape[1]
        norm = w.sub(w.mean(1), axis=0) + w.values.mean()
        corr = math.sqrt(k / (k - 1))
        for c in w.columns:
            desc.append(dict(scenario=scen, metric=metric, cond=c,
                             mean=float(wide(cells, metric, scen)[c].mean()),
                             sd=float(wide(cells, metric, scen)[c].std()),
                             n=int(wide(cells, metric, scen)[c].notna().sum()),
                             mean_complete=float(w[c].mean()),
                             se_within=float(norm[c].std(ddof=1) / math.sqrt(len(w)) * corr)))
desc = pd.DataFrame(desc)
desc.to_csv(os.path.join(OUT, "descriptives.csv"), index=False)
R["descriptives"] = desc.round(4).to_dict("records")

# omnibus: Friedman on complete cases, and a mixed-model LRT on everyone
omni = []
for scen in SCENARIOS:
    for metric in ["accuracy_pct", "kills_per_second", "time_to_first_hit_s", "angular_error_deg",
                   "time_on_target_pct", "peak_angular_velocity_dps", "aim_jitter_dps2"]:
        d = cells[cells.scenario == scen].dropna(subset=[metric]).copy()
        if d[metric].std() == 0:
            continue
        d[metric] = (d[metric] - d[metric].mean()) / d[metric].std()   # scale-free LRT
        w = wide(cells, metric, scen).dropna()
        fr = stats.friedmanchisquare(*[w[c] for c in w.columns])
        kendall_w = fr.statistic / (len(w) * (w.shape[1] - 1))
        full = lmm(f"{metric} ~ C(cond, Treatment('Control'))", d)
        null = lmm(f"{metric} ~ 1", d)
        chi, df_, pl = lrt(full, null)
        omni.append(dict(scenario=scen, metric=metric, friedman_chi2=fr.statistic, friedman_p=fr.pvalue,
                         kendall_w=kendall_w, n_complete=len(w), lmm_chi2=chi, lmm_df=df_, lmm_p=pl))
omni = pd.DataFrame(omni)
omni["lmm_p_fdr"] = multipletests(omni.lmm_p, method="fdr_bh")[1]
omni.to_csv(os.path.join(OUT, "omnibus.csv"), index=False)
R["omnibus"] = omni.round(4).to_dict("records")


# ============================================ C. every metric, every condition

rows = []
for scen in SCENARIOS:
    for metric, sign in METRICS.items():
        w = wide(cells, metric, scen)
        if w.stack().std() == 0:
            continue
        for a, bb in combinations(COND, 2):
            r = paired(w[bb] - w[a])
            rows.append(dict(scenario=scen, metric=metric, sign=sign, a=a, b=bb, **r))
allc = pd.DataFrame(rows)
allc["p_fdr"] = multipletests(allc.p, method="fdr_bh")[1]
allc.to_csv(os.path.join(OUT, "all_pairwise.csv"), index=False)
R["pairwise_n_tests"] = len(allc)
R["pairwise_n_p05"] = int((allc.p < 0.05).sum())
R["pairwise_expected_by_chance"] = round(0.05 * len(allc), 1)
R["pairwise_n_fdr05"] = int((allc.p_fdr < 0.05).sum())
R["pairwise_fdr_survivors"] = allc[allc.p_fdr < 0.05].round(4).to_dict("records")
R["pairwise_top"] = allc.sort_values("p").head(15).round(4).to_dict("records")


# ===================================================== D. the hypotheses
# H_orig: Physical best on gridshot & flicks, Breathing best on microadjust & tracking
# H_rev : Physical best on gridshot & flicks, Aim best on microadjust & tracking (revised after pilot)

PRED = {"H_original": {"gridshot": "Physical", "flicks": "Physical", "microadjust": "Breathing", "tracking": "Breathing"},
        "H_revised": {"gridshot": "Physical", "flicks": "Physical", "microadjust": "Aim", "tracking": "Aim"}}


def best_condition(df, scen, metric="accuracy_pct"):
    w = wide(df, metric, scen).dropna()
    return w.idxmax(axis=1)


hyp = {}
for label, pred in PRED.items():
    for sample, df in [("all", cells), ("new_only", cells[~cells.pilot])]:
        out = {}
        hits = trials = 0
        for scen, c in pred.items():
            best = best_condition(df, scen)
            k, n = int((best == c).sum()), len(best)
            hits, trials = hits + k, trials + n
            w = wide(df, "accuracy_pct", scen).dropna()
            others = w.drop(columns=c).mean(1)
            out[scen] = dict(predicted=c, n=n, n_best=k,
                             best_counts=best.value_counts().to_dict(),
                             p_binom=stats.binomtest(k, n, 0.25, alternative="greater").pvalue,
                             vs_others=paired(w[c] - others),
                             vs_control=paired(w[c] - w["Control"]))
        out["pooled"] = dict(n_best=hits, n=trials,
                             p_binom=stats.binomtest(hits, trials, 0.25, alternative="greater").pvalue)
        hyp[f"{label}|{sample}"] = out


# the interaction the arousal-task account actually predicts:
# (Physical - Breathing) larger on speed tasks than on precision tasks
z = cells.copy()
z["acc_z"] = z.groupby("scenario").accuracy_pct.transform(lambda s: (s - s.mean()) / s.std())
zz = z.pivot_table(index="name", columns=["scenario", "cond"], values="acc_z")
def pb(scen):
    return zz[(scen, "Physical")] - zz[(scen, "Breathing")]
speed = (pb("gridshot") + pb("flicks")) / 2
prec = (pb("microadjust") + pb("tracking")) / 2
hyp["interaction_PminusB_speed_vs_precision"] = dict(**paired(speed - prec), note="z-scored accuracy; positive = as predicted")
hyp["interaction_new_only"] = paired((speed - prec).drop(index=list(PILOT), errors="ignore"))
# mixed-model version: cond x task type
z["task"] = np.where(z.scenario.isin(["gridshot", "flicks"]), "speed", "precision")
full = lmm("acc_z ~ C(cond, Treatment('Control')) * C(task) + session_index", z)
null = lmm("acc_z ~ C(cond, Treatment('Control')) + C(task) + session_index", z)
hyp["interaction_lmm"] = dict(zip(["chi2", "df", "p"], lrt(full, null)))

# every condition: is its gain over Control bigger on speed tasks than precision tasks?
# Practice cancels out of this contrast unless the tasks learn at different rates.
def task_gain(c, tasks):
    return sum(zz[(s, c)] - zz[(s, "Control")] for s in tasks) / len(tasks)
hyp["task_specificity"] = {c: dict(speed_gain_z=float(task_gain(c, ["gridshot", "flicks"]).mean()),
                                   precision_gain_z=float(task_gain(c, ["microadjust", "tracking"]).mean()),
                                   **paired(task_gain(c, ["gridshot", "flicks"]) - task_gain(c, ["microadjust", "tracking"])))
                           for c in COND[1:]}
# learning rate per task, in z units: if these differ, the contrast above is not practice-proof
hyp["learning_slope_z"] = {s: float(lmm("acc_z ~ session_index", z[z.scenario == s]).fe_params["session_index"])
                           for s in SCENARIOS}
# how often Physical comes out best, speed tasks vs precision tasks
pbest = {s: int((best_condition(cells, s) == "Physical").sum()) for s in SCENARIOS}
ns = {s: len(best_condition(cells, s)) for s in SCENARIOS}
sp = pbest["gridshot"] + pbest["flicks"]; pr_ = pbest["microadjust"] + pbest["tracking"]
nsp = ns["gridshot"] + ns["flicks"]; npr = ns["microadjust"] + ns["tracking"]
hyp["physical_best_speed_vs_precision"] = dict(speed=f"{sp}/{nsp}", precision=f"{pr_}/{npr}",
                                               fisher_p=float(stats.fisher_exact([[sp, nsp - sp], [pr_, npr - pr_]])[1]))


# a fair null for "the predicted condition came out best": simulate a world with
# NO condition effects, only each person's level plus the fitted practice slope.
def practice_null(n_sim=20000):
    out = {}
    for scen in SCENARIOS:
        d = cells[cells.scenario == scen]
        m = lmm("accuracy_pct ~ session_index", d)
        slope, sig = float(m.fe_params["session_index"]), math.sqrt(m.scale)
        people = order.dropna().index
        # session index of each condition, per complete participant
        si = np.array([[order.loc[p].tolist().index(c) + 1 for c in COND] for p in people], float)
        y = slope * si[None, :, :] + RNG.normal(0, sig, (n_sim, len(people), len(COND)))
        b = y.argmax(axis=2)
        out[scen] = {c: float((b == i).mean()) for i, c in enumerate(COND)}
        out[scen]["slope"] = slope
        out[scen]["resid_sd"] = sig
    return out
null_p = practice_null()
hyp["practice_null_p_best"] = null_p
for label, pred in PRED.items():
    res = {}
    for scen, c in pred.items():
        k = hyp[f"{label}|all"][scen]["n_best"]
        n = hyp[f"{label}|all"][scen]["n"]
        p0 = null_p[scen][c]
        res[scen] = dict(n_best=k, n=n, p_null=p0, expected=p0 * n,
                         p_binom_vs_practice=float(stats.binomtest(k, n, p0, alternative="greater").pvalue))
    hyp[f"{label}|vs_practice_null"] = res
    # same test on the held-out participants only (not used to write the revision)
    res_new, k_prec, n_prec, e_prec = {}, 0, 0, 0.0
    for scen, c in pred.items():
        k = hyp[f"{label}|new_only"][scen]["n_best"]
        n = hyp[f"{label}|new_only"][scen]["n"]
        p0 = null_p[scen][c]
        res_new[scen] = dict(n_best=k, n=n, p_null=p0, expected=p0 * n,
                             p_binom_vs_practice=float(stats.binomtest(k, n, p0, alternative="greater").pvalue))
        if scen in ("microadjust", "tracking"):
            k_prec, n_prec, e_prec = k_prec + k, n_prec + n, e_prec + p0 * n
    res_new["precision_pooled"] = dict(n_best=k_prec, n=n_prec, expected=e_prec,
                                       p_binom_vs_practice=float(stats.binomtest(k_prec, n_prec, e_prec / n_prec,
                                                                                 alternative="greater").pvalue),
                                       p_lower=float(stats.binomtest(k_prec, n_prec, e_prec / n_prec,
                                                                     alternative="less").pvalue))
    hyp[f"{label}|new_only_vs_practice_null"] = res_new
    ka = sum(res[s]["n_best"] for s in ("microadjust", "tracking"))
    na = sum(res[s]["n"] for s in ("microadjust", "tracking"))
    ea = sum(res[s]["expected"] for s in ("microadjust", "tracking"))
    hyp[f"{label}|vs_practice_null"]["precision_pooled"] = dict(
        n_best=ka, n=na, expected=ea,
        p_binom_vs_practice=float(stats.binomtest(ka, na, ea / na, alternative="greater").pvalue),
        p_lower=float(stats.binomtest(ka, na, ea / na, alternative="less").pvalue))
R["hypotheses"] = hyp


# =================================== E. practice: the confound in the design
# Control is always session 1 and Physical always session 4. Everything that
# separates condition from practice comes from the two people (P07, P08)
# who did Breathing before Aim.

prac = {}
d0 = cells.copy()
d0["acc_z"] = z.acc_z
for scen in SCENARIOS + ["all"]:
    d = d0 if scen == "all" else d0[d0.scenario == scen]
    y = "acc_z" if scen == "all" else "accuracy_pct"
    extra = " + C(scenario)" if scen == "all" else ""
    m_null = lmm(f"{y} ~ 1{extra}", d)
    m_sess = lmm(f"{y} ~ session_index{extra}", d)
    m_cond = lmm(f"{y} ~ C(cond, Treatment('Control')){extra}", d)
    m_both = lmm(f"{y} ~ session_index + C(cond, Treatment('Control')){extra}", d)
    prac[scen] = dict(
        aic=dict(null=m_null.aic, session=m_sess.aic, condition=m_cond.aic, both=m_both.aic),
        session_slope=float(m_sess.fe_params["session_index"]),
        session_slope_p=float(m_sess.pvalues["session_index"]),
        session_vs_null=lrt(m_sess, m_null),
        condition_vs_null=lrt(m_cond, m_null),
        condition_given_session=lrt(m_both, m_sess),
        adjusted_effects={k.split("T.")[-1].rstrip("]"): dict(b=float(v), se=float(m_both.bse[k]), p=float(m_both.pvalues[k]))
                          for k, v in m_both.fe_params.items() if "cond" in k},
        raw_effects={k.split("T.")[-1].rstrip("]"): dict(b=float(v), se=float(m_cond.bse[k]), p=float(m_cond.pvalues[k]))
                     for k, v in m_cond.fe_params.items() if "cond" in k},
    )
# how collinear session and condition are
X = pd.get_dummies(d0.drop_duplicates(["name", "cond"]).cond)[["Aim", "Breathing", "Physical"]].astype(float)
X["session_index"] = d0.drop_duplicates(["name", "cond"]).session_index.values
X["const"] = 1.0
from statsmodels.stats.outliers_influence import variance_inflation_factor as vif
prac["vif"] = {c: float(vif(X.values, i)) for i, c in enumerate(X.columns) if c != "const"}

# AB/BA crossover inside sessions 2-3: separates the Aim-vs-Breathing contrast from one session of practice
cross = {}
for scen in SCENARIOS + ["all"]:
    d = d0 if scen == "all" else d0[d0.scenario == scen]
    y = "acc_z" if scen == "all" else "accuracy_pct"
    w = d[d.cond.isin(["Aim", "Breathing"])].pivot_table(index="name", columns="session_index", values=y)
    first = d[(d.cond == "Aim")].drop_duplicates("name").set_index("name").session_index
    w = w.dropna()
    dd = w[3] - w[2]
    ab = dd[first.reindex(w.index) == 2]   # Aim then Breathing: d = B - A + practice
    ba = dd[first.reindex(w.index) == 3]   # Breathing then Aim: d = A - B + practice
    cross[scen] = dict(n_ab=len(ab), n_ba=len(ba), practice_per_session=float((ab.mean() + ba.mean()) / 2),
                       breathing_minus_aim=float((ab.mean() - ba.mean()) / 2),
                       ab_mean=float(ab.mean()), ba_mean=float(ba.mean()))
prac["crossover_sessions_2_3"] = cross

# learning curve: accuracy by session index
lc = d0.groupby(["scenario", "session_index"]).accuracy_pct.agg(["mean", "std", "count"]).reset_index()
prac["learning_curve"] = lc.round(3).to_dict("records")
lcz = d0.groupby("session_index").acc_z.mean()
prac["learning_curve_z"] = lcz.round(3).to_dict()
# a practice-only expectation for Physical vs Control: three sessions of the Aim/Breathing-free slope
R["practice"] = prac


# ============================== F. motor signature (pilot slide 9, slide 11 claims)

motor = {}
claims = [("gridshot", "peak_angular_velocity_dps", "Physical", -1),
          ("gridshot", "aim_jitter_dps2", "Physical", -1),
          ("flicks", "peak_angular_velocity_dps", "Physical", -1),
          ("flicks", "aim_jitter_dps2", "Physical", -1),
          ("flicks", "time_to_first_hit_s", "Physical", -1),
          ("gridshot", "peak_angular_velocity_dps", "Breathing", -1),
          ("gridshot", "mouse_path_deg", "Breathing", -1),
          ("gridshot", "mouse_static_frame_pct", "Breathing", +1)]
for scen, metric, c, direction in claims:
    for sample, df in [("new_only", cells[~cells.pilot]), ("all", cells)]:
        w = wide(df, metric, scen)
        r = paired(w[c] - w["Control"])
        r["agree_with_pilot_direction"] = int(((w[c] - w["Control"]).dropna() * direction > 0).sum())
        motor[f"{scen}|{metric}|{c}|{sample}"] = r
R["motor_claims"] = motor


# =================================== G. speed-accuracy trade-off per condition

sat = {}
for scen in ["gridshot", "flicks", "microadjust"]:
    d = cells[cells.scenario == scen].copy()
    d["acc_c"] = d.accuracy_pct - d.groupby("name").accuracy_pct.transform("mean")
    d["sps_c"] = d.shots_per_second - d.groupby("name").shots_per_second.transform("mean")
    r, pr = stats.pearsonr(d.acc_c, d.sps_c)
    sat[scen] = dict(within_r_acc_vs_rate=float(r), p=float(pr),
                     by_cond={c: dict(d_acc=float(d[d.cond == c].acc_c.mean()), d_rate=float(d[d.cond == c].sps_c.mean()))
                              for c in COND})
    # does kills/s (the integrated score) move the same way accuracy does?
    wk = wide(cells, "kills_per_second", scen)
    sat[scen]["kps_vs_control"] = {c: paired(wk[c] - wk["Control"]) for c in COND[1:]}
R["speed_accuracy"] = sat


# ======================= H. physiology and performance, independent of condition

coup = {}
for scen in SCENARIOS:
    d = cells[cells.scenario == scen].dropna(subset=["d_hr_run_trait", "rmssd_run"]).copy()
    for v in ["d_hr_run_trait", "rmssd_run"]:
        d[v + "_w"] = d[v] - d.groupby("name")[v].transform("mean")
        d[v + "_b"] = d.groupby("name")[v].transform("mean")
    res = {}
    for v in ["d_hr_run_trait", "rmssd_run"]:
        m = lmm(f"accuracy_pct ~ {v}_w + {v}_b + session_index", d)
        res[v] = dict(within_b=float(m.fe_params[v + "_w"]), within_p=float(m.pvalues[v + "_w"]),
                      between_b=float(m.fe_params[v + "_b"]), between_p=float(m.pvalues[v + "_b"]))
    # Yerkes-Dodson: is accuracy an inverted U in arousal (within person)?
    d["x"] = d["d_hr_run_trait_w"] / 10.0
    m1 = lmm("accuracy_pct ~ x + session_index", d)
    m2 = lmm("accuracy_pct ~ x + I(x**2) + session_index", d)
    res["inverted_u"] = dict(quad_b=float(m2.fe_params["I(x ** 2)"]), quad_p=float(m2.pvalues["I(x ** 2)"]),
                             lrt=lrt(m2, m1), note="x = within-person HR above typical rest, per 10 bpm; quad<0 is an inverted U")
    coup[scen] = res
# trait vagal tone vs skill, between people (Molinero-Martin et al. analogue)
pm = cells.groupby(["name", "scenario"]).accuracy_pct.mean().unstack()
vt = sit.groupby("name").rest_rmssd.median()
coup["trait_rmssd_vs_mean_accuracy"] = {s: dict(zip(["r", "p"], map(float, stats.spearmanr(vt, pm[s].reindex(vt.index)))))
                                       for s in SCENARIOS}
R["coupling"] = coup


# =============================== I. what the four tasks measure, and reliability

rel = {}
for scen in SCENARIOS:
    for metric in ["accuracy_pct", "kills_per_second", "angular_error_deg", "time_to_first_hit_s"]:
        w = wide(cells, metric, scen)
        if w.stack().std() == 0:
            continue
        i3, i2, n = icc(w)
        rel[f"{scen}|{metric}"] = dict(icc3=i3, icc2=i2, n=n)
R["reliability"] = rel
# between-person correlation of skill across tasks
R["task_correlation_spearman"] = pm.corr(method="spearman").round(3).to_dict()
R["task_correlation_pearson"] = pm.corr().round(3).to_dict()
# variance decomposition (accuracy): between-person vs within-person
vd = {}
for scen in SCENARIOS:
    m = lmm("accuracy_pct ~ 1", cells[cells.scenario == scen])
    vb, vw = float(m.cov_re.iloc[0, 0]), float(m.scale)
    vd[scen] = dict(var_between=vb, var_within=vw, share_between=vb / (vb + vw))
R["variance_decomposition"] = vd


# ============================================================ J. power

pw = []
for r in R["primary"]:
    pw.append(dict(scenario=r["scenario"], cond=r["cond"], dz=r["dz"], n=r["n"],
                   n_for_80pct=n_for_power(r["dz"])))
R["power"] = dict(rows=pw, mde_dz_n9=mde(9), mde_dz_n10=mde(10), mde_dz_n20=mde(20), mde_dz_n30=mde(30))
pd.DataFrame(pw).to_csv(os.path.join(OUT, "power.csv"), index=False)


# ===================== K. regression to the mean / who benefits (baseline skill)

who = {}
for scen in SCENARIOS:
    w = wide(cells, "accuracy_pct", scen).dropna()
    gain = w[["Aim", "Breathing", "Physical"]].mean(1) - w["Control"]
    r, p = stats.pearsonr(w["Control"], gain)
    who[scen] = dict(r_control_vs_gain=float(r), p=float(p), n=len(w),
                     note="negative r is expected from regression to the mean alone")
R["who_benefits"] = who

# per-person condition ranks, for the heatmap
ranks = {}
for scen in SCENARIOS:
    w = wide(cells, "accuracy_pct", scen)
    ranks[scen] = {n: {c: (None if pd.isna(v) else float(v)) for c, v in row.items()} for n, row in w.iterrows()}
R["accuracy_matrix"] = ranks
R["delta_matrix"] = {scen: {n: {c: (None if pd.isna(row[c]) else float(row[c] - row["Control"])) for c in COND[1:]}
                            for n, row in wide(cells, "accuracy_pct", scen).iterrows()} for scen in SCENARIOS}


# ===================== L. warm-up decrement inside each run (slide 11 mechanism)
# Adams (1961), Nacson & Schmidt (1971): performance dips at the start of a bout
# and recovers once the task-specific activity set is reinstated. If the aim
# routine works that way, the early-run dip should shrink under Aim warmup.
# Within-run, so across-session practice moves both halves together.

def early_late():
    rows = []
    for scen in SCENARIOS:
        for f in glob.glob(os.path.join(ROOT_DIR, "analysis", scen, "*", "shots.csv")):
            s = pd.read_csv(f, usecols=["row_id", "run_id", "t_rel_s", "is_hit", "angular_error_deg"])
            s = s[s.run_id.isin(cells.run_id)]
            for rid, g in s.groupby("run_id"):
                g = g.sort_values("row_id")
                if scen == "flicks":
                    # t_rel_s restarts every trial; trial_index is always 0 in flicks
                    trial = (g.t_rel_s.diff() < 0).cumsum()
                    early = g[trial < 5]
                    late = g[trial >= 5]
                else:
                    t0 = g.t_rel_s.min()
                    early = g[g.t_rel_s < t0 + 15]
                    late = g[g.t_rel_s >= t0 + 15]
                rows.append(dict(run_id=rid, scenario=scen,
                                 acc_early=100 * early.is_hit.mean(), acc_late=100 * late.is_hit.mean(),
                                 err_early=early.angular_error_deg.median(), err_late=late.angular_error_deg.median()))
    el = pd.DataFrame(rows).merge(cells[["run_id", "name", "cond", "session_index"]], on="run_id")
    el["dip"] = el.acc_late - el.acc_early          # positive = early-run decrement
    return el


import glob
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
el = early_late()
el.to_csv(os.path.join(OUT, "early_late.csv"), index=False)
dec = {}
for scen in SCENARIOS:
    w = el[el.scenario == scen].pivot_table(index="name", columns="cond", values="dip")
    we = el[el.scenario == scen].pivot_table(index="name", columns="cond", values="acc_early")
    dec[scen] = dict(dip_by_cond={c: float(w[c].mean()) for c in COND},
                     dip_overall=paired(el[el.scenario == scen].groupby("name").dip.mean()),
                     dip_vs_control={c: paired(w[c] - w["Control"]) for c in COND[1:]},
                     early_acc_vs_control={c: paired(we[c] - we["Control"]) for c in COND[1:]})
R["warmup_decrement"] = dec


# ====== M. percent change from own Control, assuming no practice effect
# Requested framing: Control is taken as stable across sessions (a repeated
# Control would score the same), so condition - Control is the preparation
# effect itself. Expressed as % of the person's own Control score, which also
# puts the four tasks on one scale (tracking accuracy is ~29%, the rest ~90%).
# Chance for "best condition" is then 1 in 4.

PCT_METRICS = {"accuracy_pct": +1, "kills_per_second": +1, "time_to_first_hit_s": -1, "angular_error_deg": -1}
pct_rows, pct_long = [], []
for scen in SCENARIOS:
    for metric, sign in PCT_METRICS.items():
        w = wide(cells, metric, scen)
        if w.stack().std() == 0:
            continue
        for c in COND[1:]:
            pc = 100 * (w[c] - w["Control"]) / w["Control"]
            imp = sign * pc                                  # positive = better, whatever the metric
            r = paired(imp)
            pct_rows.append(dict(scenario=scen, metric=metric, cond=c, **r,
                                 median=float(imp.median()), min=float(imp.min()), max=float(imp.max())))
            for n_, v in imp.dropna().items():
                pct_long.append(dict(name=n_, scenario=scen, metric=metric, cond=c, pct_improvement=float(v)))
pct = pd.DataFrame(pct_rows)
prim_mask = pct.metric == "accuracy_pct"
pct.loc[prim_mask, "p_holm"] = multipletests(pct.loc[prim_mask, "p"], method="holm")[1]
pct["p_fdr"] = multipletests(pct.p, method="fdr_bh")[1]
pct.to_csv(os.path.join(OUT, "pct_change_vs_control.csv"), index=False)
pl = pd.DataFrame(pct_long)
pl.to_csv(os.path.join(OUT, "pct_change_per_person.csv"), index=False)

M_ = {"rows": pct.round(4).to_dict("records")}
acc = pl[pl.metric == "accuracy_pct"]
# compare the three preparations with each other, in % terms, per scenario
cmp_ = {}
for scen in SCENARIOS:
    w = acc[acc.scenario == scen].pivot(index="name", columns="cond", values="pct_improvement").dropna()
    fr = stats.friedmanchisquare(*[w[c] for c in ["Aim", "Breathing", "Physical"]])
    cmp_[scen] = dict(friedman_chi2=fr.statistic, friedman_p=fr.pvalue, n=len(w),
                      pairs={f"{b}-{a}": paired(w[b] - w[a]) for a, b in combinations(["Aim", "Breathing", "Physical"], 2)})
M_["between_preparations"] = cmp_
# each person's mean % improvement across the four tasks, per condition
per_person = acc.groupby(["name", "cond"]).pct_improvement.mean().unstack()
M_["per_person_mean_pct"] = per_person.round(2).to_dict("index")
M_["overall_by_cond"] = {c: paired(per_person[c]) for c in ["Aim", "Breathing", "Physical"]}
# hypotheses with chance = 1/4 (no-practice assumption)
hy = {}
for label, pred in PRED.items():
    for sample, df in [("all", cells), ("new_only", cells[~cells.pilot])]:
        k = n = 0
        per = {}
        for scen, c in pred.items():
            best = best_condition(df, scen)
            kk, nn = int((best == c).sum()), len(best)
            per[scen] = dict(n_best=kk, n=nn, p=stats.binomtest(kk, nn, 0.25, alternative="greater").pvalue)
            k, n = k + kk, n + nn
        per["pooled"] = dict(n_best=k, n=n, p=stats.binomtest(k, n, 0.25, alternative="greater").pvalue)
        hy[f"{label}|{sample}"] = per
# the speed vs precision interaction in % units
pp = acc.pivot_table(index="name", columns=["scenario", "cond"], values="pct_improvement")
for c in ["Aim", "Breathing", "Physical"]:
    sp_ = (pp[("gridshot", c)] + pp[("flicks", c)]) / 2
    pr2 = (pp[("microadjust", c)] + pp[("tracking", c)]) / 2
    hy[f"speed_minus_precision|{c}"] = dict(speed=float(sp_.mean()), precision=float(pr2.mean()), **paired(sp_ - pr2))
M_["hypotheses_chance_null"] = hy
R["pct_change"] = M_


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else round(float(o), 5)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


with open(os.path.join(OUT, "results.json"), "w") as f:
    json.dump(clean(R), f, indent=1)
print("wrote", OUT)
