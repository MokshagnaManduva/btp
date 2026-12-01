"""Figures for REPORT.md, drawn from the published (pseudonymised) results.

    .venv/Scripts/python stats/report_figures.py

Reads results/stats/ only, so it can never put a name in a figure, and writes
PNGs to results/figures/. Run it after stats/publish.py.
"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "results", "stats")
OUT = os.path.join(ROOT, "results", "figures")
os.makedirs(OUT, exist_ok=True)

# Categorical slots 1-3 of the reference palette (validated all-pairs, light);
# Control is the neutral baseline, so it is gray rather than a hue.
COLOR = {"Control": "#8c8c8c", "Aim": "#257de0", "Breathing": "#f47230",
         "Physical": "#00b894"}
PREPS = ["Aim", "Breathing", "Physical"]
GAMES = ["gridshot", "flicks", "microadjust", "tracking"]
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "text.color": INK,
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "axes.titlesize": 11,
    "axes.titleweight": "bold", "axes.titlelocation": "left",
    "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.8, "axes.axisbelow": True,
    "figure.facecolor": "white", "axes.facecolor": "white",
    "savefig.facecolor": "white", "savefig.dpi": 160,
})


def save(fig, name):
    fig.savefig(os.path.join(OUT, name), bbox_inches="tight", pad_inches=0.2)
    plt.close(fig)
    print("  results/figures/" + name)


def ci95(x):
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    from scipy import stats
    h = stats.t.ppf(0.975, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x))
    return x.mean(), x.mean() - h, x.mean() + h


# ---------------------------------------------------------------- 1. manipulation
phys = pd.read_csv(os.path.join(SRC, "physiology_sittings.csv"))
fig, (a, b) = plt.subplots(1, 2, figsize=(10, 4.2), gridspec_kw={"wspace": 0.35})

br = phys[phys.cond == "Breathing"].dropna(subset=["paced_sdnn"]).sort_values("paced_sdnn")
y = np.arange(len(br))
a.hlines(y, br.rest_sdnn, br.paced_sdnn, color=GRID, lw=2)
a.scatter(br.rest_sdnn, y, s=46, color=COLOR["Control"], zorder=3,
          edgecolor="white", lw=2, label="Seated rest")
a.scatter(br.paced_sdnn, y, s=46, color=COLOR["Breathing"], zorder=3,
          edgecolor="white", lw=2, label="Paced breathing, 6/min")
a.set_yticks(y, br.name)
a.grid(axis="y", visible=False)
a.set_xlabel("Heart-rate variability, SDNN (ms)")
a.set_title("Breathing raised HRV in 10 of 10 sittings")
a.legend(frameon=False, ncol=2, fontsize=9, loc="upper left", bbox_to_anchor=(-0.02, -0.13))

order = ["Control", "Aim", "Breathing", "Physical"]
rng = np.random.default_rng(1)
for i, c in enumerate(order):
    v = phys.loc[phys.cond == c, "d_hr_play"].dropna()
    m, lo, hi = ci95(v)
    b.scatter(i + rng.uniform(-0.12, 0.12, len(v)), v, s=18, color=COLOR[c],
              alpha=0.45, edgecolor="none")
    b.errorbar(i + 0.28, m, yerr=[[m - lo], [hi - m]], fmt="o", ms=8,
               color=COLOR[c], mec="white", mew=2, capsize=0, lw=2)
    b.annotate(("%+.1f" % m).replace("-", "−"), (i + 0.42, m), va="center", fontsize=9, color=INK)
b.axhline(0, color=INK2, lw=1)
b.set_xticks(range(4), order)
b.grid(axis="x", visible=False)
b.set_ylabel("Heart rate during play minus rest (bpm)")
b.set_title("Only Physical warm-up kept heart rate up in play")
save(fig, "manipulation_check.png")

# ---------------------------------------------------------------- 2. vs Control
eff = pd.read_csv(os.path.join(SRC, "model_effects_all.csv"))
chosen = json.load(open(os.path.join(SRC, "models.json")))["chosen"]
eff = eff[[r.model == chosen[r.scenario] for r in eff.itertuples()]]
labels = {r.scenario: r.label for r in eff.itertuples()}

fig, ax = plt.subplots(figsize=(10, 4.4))
w = 0.24
for j, c in enumerate(PREPS):
    d = eff[eff.cond == c].set_index("scenario").reindex(GAMES)
    x = np.arange(len(GAMES)) + (j - 1) * w
    ax.errorbar(x, d["mean"], yerr=[d["mean"] - d.ci_lo, d.ci_hi - d["mean"]],
                fmt="o", ms=8, color=COLOR[c], mec="white", mew=2, lw=2,
                capsize=0, label=c)
    for xi, m in zip(x, d["mean"]):
        ax.annotate("%+.0f%%" % m, (xi, m), xytext=(7, 0),
                    textcoords="offset points", va="center", fontsize=8.5, color=INK)
ax.axhline(0, color=INK2, lw=1)
ax.set_xticks(range(len(GAMES)),
              ["%s\n(%s)" % (g, labels[g]) for g in GAMES])
ax.grid(axis="x", visible=False)
ax.set_ylabel("Change vs own Control (%), mean and 95% CI")
ax.set_title("Every preparation beat Control, Physical by most — but see the order confound")
ax.legend(frameon=False, ncol=3, loc="upper left", bbox_to_anchor=(0, -0.16))
save(fig, "change_vs_control.png")

# ---------------------------------------------------------------- 3. practice
runs = pd.read_csv(os.path.join(SRC, "dataset_runs.csv"))
acc = runs.groupby(["scenario", "session_index"]).accuracy_pct.mean().unstack()
gain = acc.sub(acc[1], axis=0).reindex(GAMES)
fig, ax = plt.subplots(figsize=(8, 4.4))
for g, row in gain.iterrows():
    ax.plot(row.index, row.values, color=INK2, lw=2, marker="o", ms=6,
            mec="white", mew=1.5)
    ax.annotate(g, (4, row.values[-1]), xytext=(8, 0), textcoords="offset points",
                va="center", fontsize=9.5, color=INK)
ax.set_xticks([1, 2, 3, 4], ["Session 1\nControl", "Session 2\nAim*",
                             "Session 3\nBreathing*", "Session 4\nPhysical"])
ax.set_xlim(0.8, 4.6)
ax.grid(axis="x", visible=False)
ax.set_ylabel("Accuracy gained since session 1 (points)")
ax.set_title("Accuracy climbs every session, whatever the preparation")
ax.text(0, -0.22, "*Two of ten participants did Breathing in session 2 and Aim in session 3; one has no session 4.",
        transform=ax.transAxes, fontsize=8.5, color=INK2)
save(fig, "practice_curve.png")

# ---------------------------------------------------------------- 4. cardiac phase
pol = json.load(open(os.path.join(SRC, "polar.json")))
cp = pol["cardiac_phase_shots"]["all"]
q = [cp["hit_by_quarter"][str(i)] * 100 for i in range(4)]
fig, ax = plt.subplots(figsize=(7, 3.6))
ax.plot(range(4), q, color=COLOR["Aim"], lw=2, marker="o", ms=9, mec="white", mew=2)
for i, v in enumerate(q):
    ax.annotate("%.1f%%" % v, (i, v), xytext=(0, 10), textcoords="offset points",
                ha="center", fontsize=9.5, color=INK)
ax.set_xticks(range(4), ["1st quarter\n(just after beat)", "2nd quarter",
                         "3rd quarter", "4th quarter\n(before next beat)"])
ax.set_ylim(88, 92.5)
ax.grid(axis="x", visible=False)
ax.set_ylabel("Hit rate (%)")
ax.set_title("Shots hit more often early in the heartbeat (%s shots)"
             % format(cp["n_shots"], ","))
ax.text(0, -0.3, "Axis does not start at zero. Exploratory; R-peaks detected from the raw 130 Hz ECG.",
        transform=ax.transAxes, fontsize=8.5, color=INK2)
save(fig, "cardiac_phase.png")

# ---------------------------------------------------------------- 5. torso stillness
acc_ = pd.read_csv(os.path.join(SRC, "polar_acc.csv"))
runs_m = pd.read_csv(os.path.join(SRC, "dataset_runs_models.csv"))
move = acc_.groupby("name").move_flicks.mean()
score = runs_m[runs_m.scenario == "flicks"].groupby("name")[chosen["flicks"]].mean()
d = pd.concat([move, score], axis=1, keys=["move", "score"]).dropna()
from scipy import stats as _st  # noqa: E402
rho, p = _st.spearmanr(d.move, d.score)
fig, ax = plt.subplots(figsize=(7, 4.2))
ax.scatter(d.move, d.score, s=60, color=COLOR["Aim"], edgecolor="white", lw=2, zorder=3)
for n, r in d.iterrows():
    ax.annotate(n, (r.move, r.score), xytext=(6, -13 if n == "P08" else 4),
                textcoords="offset points",
                fontsize=8.5, color=INK2)
k = np.polyfit(d.move, d.score, 1)
xs = np.linspace(d.move.min(), d.move.max(), 10)
ax.plot(xs, np.polyval(k, xs), color=INK2, lw=1.2, ls="--")
ax.set_xlabel("Torso movement during flicks (mg, chest accelerometer)")
ax.set_ylabel("Flicks score (Fitts' throughput, bits/s)")
ax.set_title(("Players who move less flick better (Spearman ρ = %.2f, p = %.3f)"
              % (rho, p)).replace("-", "−"))
save(fig, "torso_vs_flicks.png")
