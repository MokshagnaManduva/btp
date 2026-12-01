"""Inline the analysis outputs into the report page.

    .venv/Scripts/python stats/build_report.py      (after analyze.py)

Reads stats/out/{results.json,dataset_runs.csv,physiology_sittings.csv} and
writes stats/out/report.html from stats/report_template.html. The prose in the
template quotes numbers from this run; the charts are drawn from DATA.
"""
import json
import os

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
R = json.load(open(os.path.join(OUT, "results.json")))
cells = pd.read_csv(os.path.join(OUT, "dataset_runs.csv"))
sit = pd.read_csv(os.path.join(OUT, "physiology_sittings.csv"))
SCEN = ["gridshot", "flicks", "microadjust", "tracking"]

data = {}
# learning curve: every run's accuracy at its session index
data["runs"] = cells[["name", "cond", "session_index", "scenario", "accuracy_pct"]].round(2).to_dict("records")
data["curve"] = {s: cells[cells.scenario == s].groupby("session_index").accuracy_pct.mean().round(2).tolist() for s in SCEN}
# forest: raw paired difference vs Control, and practice-adjusted mixed-model effect
prim = {(r["scenario"], r["cond"]): r for r in R["primary"]}
forest = []
for s in SCEN:
    adj = R["practice"][s]["adjusted_effects"]
    for c in ["Aim", "Breathing", "Physical"]:
        r = prim[(s, c)]
        a = adj[c]
        forest.append(dict(scenario=s, cond=c, mean=r["mean"], lo=r["ci_lo"], hi=r["ci_hi"], p=r["p"],
                           p_holm=r["p_holm"], dz=r["dz"], bf10=r["bf10"], n=r["n"],
                           adj=a["b"], adj_lo=a["b"] - 1.96 * a["se"], adj_hi=a["b"] + 1.96 * a["se"], adj_p=a["p"]))
data["forest"] = forest
data["delta"] = R["delta_matrix"]
data["people"] = sorted(cells.name.unique().tolist())
data["pilot"] = R["design"]["pilot"]
data["order"] = R["design"]["order"]
data["phys"] = sit[["name", "cond", "d_hr_play", "d_hr_play_trait", "rest_hr", "play_hr"]].round(2).to_dict("records")
b = sit[sit.cond == "Breathing"]
data["breath"] = b[["name", "rest_sdnn", "paced_sdnn", "paced_resp_hz"]].round(3).to_dict("records")

H = R["hypotheses"]
score = []
for label in ["H_original", "H_revised"]:
    for s in SCEN:
        a = H[f"{label}|vs_practice_null"][s]
        n_ = H[f"{label}|new_only_vs_practice_null"][s]
        score.append(dict(h=label, scenario=s, pred=H[f"{label}|all"][s]["predicted"],
                          k=a["n_best"], n=a["n"], exp=a["expected"], p=a["p_binom_vs_practice"],
                          k_new=n_["n_best"], n_new=n_["n"], exp_new=n_["expected"], p_new=n_["p_binom_vs_practice"],
                          best=H[f"{label}|all"][s]["best_counts"]))
data["score"] = score
data["specificity"] = {c: dict(speed=v["speed_gain_z"], prec=v["precision_gain_z"], diff=v["mean"], lo=v["ci_lo"],
                               hi=v["ci_hi"], p=v["p"], bf10=v["bf10"]) for c, v in H["task_specificity"].items()}
mot = []
for k, v in R["motor_claims"].items():
    s, m, c, sample = k.split("|")
    if sample == "new_only":
        allv = R["motor_claims"][f"{s}|{m}|{c}|all"]
        mot.append(dict(scenario=s, metric=m, cond=c, mean=v["mean"], p=v["p"], agree=v["agree_with_pilot_direction"],
                        n=v["n"], mean_all=allv["mean"], p_all=allv["p"]))
data["motor"] = mot
data["rel"] = R["reliability"]
data["taskcorr"] = R["task_correlation_spearman"]
data["power"] = R["power"]["rows"]
data["decrement"] = {s: dict(dip=v["dip_by_cond"], aim_vs_ctl=v["dip_vs_control"]["Aim"]["mean"],
                             aim_p=v["dip_vs_control"]["Aim"]["p"]) for s, v in R["warmup_decrement"].items()}
data["coupling"] = {s: dict(hr_b=v["d_hr_run_trait"]["within_b"], hr_p=v["d_hr_run_trait"]["within_p"],
                            rm_b=v["rmssd_run"]["within_b"], rm_p=v["rmssd_run"]["within_p"],
                            quad=v["inverted_u"]["quad_b"], quad_p=v["inverted_u"]["quad_p"])
                    for s, v in R["coupling"].items() if s in SCEN}

html = open(os.path.join(HERE, "report_template.html"), encoding="utf-8").read()
html = html.replace("/*__DATA__*/{}", json.dumps(data, separators=(",", ":")))
with open(os.path.join(OUT, "report.html"), "w", encoding="utf-8") as f:
    f.write(html)
print("wrote", os.path.join(OUT, "report.html"), len(html) // 1024, "KB")
