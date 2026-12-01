"""Simple models and chart series for the evaluation deck.

    .venv/Scripts/python stats/deck_models.py

Reads stats/out (and the corrected hit placements in stats/out/hit_placement_shots.csv
when present) and writes stats/out/deck_models.json, which study/make_eval_deck.py
draws from. Five models:

  1. mixed model   log(chosen score) ~ preparation + assessment + (1 | player)
  2. Fitts' law    flick movement time ~ index of difficulty, per preparation
  3. logistic      P(hit) ~ cardiac phase (one harmonic) + assessment + player + preparation
  4. regression    player's flick score ~ player's torso movement during flicks
  5. placement     share of gridshot hits within r of the target centre, per preparation
plus per-player physiology series (SDNN rest -> paced, heart rate in play).
"""
import glob, json, math, os
import numpy as np, pandas as pd
import statsmodels.formula.api as smf
import statsmodels.api as sm
from scipy import stats

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "stats", "out")
R = {}

runs = pd.read_csv(os.path.join(OUT, "dataset_runs_models.csv"))
CH = json.load(open(os.path.join(OUT, "models.json")))["chosen"]
PREPS = ["Aim", "Breathing", "Physical"]

# ---------------------------------------------------------------- 1. mixed model
d = runs.copy()
d["score"] = [np.log(r[CH[r.scenario]]) for _, r in d.iterrows()]
m = smf.mixedlm("score ~ C(cond, Treatment('Control')) + C(scenario)", d, groups=d["name"]).fit(reml=True)
ci = m.conf_int()
eff = {}
for c in PREPS:
    k = f"C(cond, Treatment('Control'))[T.{c}]"
    eff[c] = dict(pct=100 * (math.exp(m.fe_params[k]) - 1),
                  lo=100 * (math.exp(ci.loc[k, 0]) - 1), hi=100 * (math.exp(ci.loc[k, 1]) - 1),
                  p=float(m.pvalues[k]))
R["mixed"] = dict(effects=eff, n_runs=len(d), n_players=int(d.name.nunique()),
                  chosen=CH, player_sd=float(np.sqrt(m.cov_re.iloc[0, 0])), resid_sd=float(np.sqrt(m.scale)))

# ---------------------------------------------------------------- 2. Fitts' law on flicks
tr = []
for f in glob.glob(os.path.join(ROOT, "analysis", "flicks", "*", "trials.csv")):
    t = pd.read_csv(f)
    tr.append(t[t.run_id.isin(runs.run_id)])
tr = pd.concat(tr).merge(runs[["run_id", "cond"]], on="run_id")
tr = tr.dropna(subset=["initial_angular_error_deg", "time_to_first_hit_s", "mean_target_angular_radius_deg"])
tr["W"] = 2 * tr.mean_target_angular_radius_deg
tr["ID"] = np.log2(tr.initial_angular_error_deg / tr.W + 1)
tr["MT"] = tr.time_to_first_hit_s
tr = tr[(tr.MT > 0.1) & (tr.MT < 3)]
fm = smf.ols("MT ~ ID", tr).fit()
bins = np.quantile(tr.ID, np.linspace(0, 1, 7))
tr["bin"] = np.clip(np.digitize(tr.ID, bins[1:-1]), 0, 5)
fitts = dict(a=float(fm.params["Intercept"]), b=float(fm.params["ID"]), r2=float(fm.rsquared),
             p=float(fm.pvalues["ID"]), n=len(tr), id_range=[float(tr.ID.min()), float(tr.ID.max())])
binned = tr.groupby("bin").agg(ID=("ID", "mean"), MT=("MT", "mean"))
fitts["r2_binned"] = float(np.corrcoef(binned.ID, binned.MT)[0, 1] ** 2)
fitts["by_cond"] = {}
for c in ["Control"] + PREPS:
    s = tr[tr.cond == c]
    mc = smf.ols("MT ~ ID", s).fit()
    b = s.groupby("bin").agg(ID=("ID", "mean"), MT=("MT", "mean"))
    fitts["by_cond"][c] = dict(a=float(mc.params["Intercept"]), b=float(mc.params["ID"]), r2=float(mc.rsquared),
                               n=len(s), mean_MT=float(s.MT.mean()), bins_ID=b.ID.round(3).tolist(),
                               bins_MT=b.MT.round(3).tolist())
# does preparation shift the line? MT ~ ID + cond
mc = smf.ols("MT ~ ID + C(cond, Treatment('Control')) + C(name)", tr).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(tr.name)[0]})
fitts["shift_ms"] = {c: dict(ms=1000 * float(mc.params[f"C(cond, Treatment('Control'))[T.{c}]"]),
                             p=float(mc.pvalues[f"C(cond, Treatment('Control'))[T.{c}]"])) for c in PREPS}
R["fitts"] = fitts

# ---------------------------------------------------------------- 3. logistic, hit ~ cardiac phase
sh = pd.read_csv(os.path.join(OUT, "polar_shots_cardiac.csv")).dropna(subset=["phase"])
sh["c1"], sh["s1"] = np.cos(2 * np.pi * sh.phase), np.sin(2 * np.pi * sh.phase)
grp = pd.factorize(sh.name)[0]
full = smf.glm("hit ~ c1 + s1 + C(scenario) + C(name) + C(cond)", sh, family=sm.families.Binomial()).fit(
    cov_type="cluster", cov_kwds={"groups": grp})
red = smf.glm("hit ~ C(scenario) + C(name) + C(cond)", sh, family=sm.families.Binomial()).fit()
full_ml = smf.glm("hit ~ c1 + s1 + C(scenario) + C(name) + C(cond)", sh, family=sm.families.Binomial()).fit()
lr = 2 * (full_ml.llf - red.llf)
wald = full.wald_test("c1 = 0, s1 = 0", scalar=True)
grid = np.linspace(0, 1, 41)
rng = np.random.default_rng(1)
beta = full.params.values
draws = rng.multivariate_normal(beta, full.cov_params().values, 400)
X0 = full.model.exog.copy()
names = list(full.params.index)
ic, is_ = names.index("c1"), names.index("s1")
curve, lo, hi = [], [], []
for g in grid:
    X = X0.copy()
    X[:, ic], X[:, is_] = math.cos(2 * math.pi * g), math.sin(2 * math.pi * g)
    curve.append(float(np.mean(1 / (1 + np.exp(-X @ beta)))))
    sims = [np.mean(1 / (1 + np.exp(-X @ b))) for b in draws[:200]]
    lo.append(float(np.percentile(sims, 2.5))); hi.append(float(np.percentile(sims, 97.5)))
sh["dec"] = np.minimum((sh.phase * 8).astype(int), 7)
obs = sh.groupby("dec").hit.mean()
R["cardiac"] = dict(grid=grid.round(3).tolist(), p_hit=[round(100 * v, 2) for v in curve],
                    lo=[round(100 * v, 2) for v in lo], hi=[round(100 * v, 2) for v in hi],
                    obs_x=[(i + 0.5) / 8 for i in obs.index], obs=[round(100 * v, 2) for v in obs.values],
                    lr_chi2=float(lr), lr_p=float(stats.chi2.sf(lr, 2)), wald_p=float(wald.pvalue),
                    n=len(sh), peak_phase=float(grid[int(np.argmax(curve))]),
                    swing_pts=float(100 * (max(curve) - min(curve))))

# ---------------------------------------------------------------- 4. torso movement vs flick score
acc = pd.read_csv(os.path.join(OUT, "polar_acc.csv"))
mv = acc[["name", "cond", "move_flicks"]].dropna().merge(
    runs[runs.scenario == "flicks"][["name", "cond", CH["flicks"]]], on=["name", "cond"])
pl = mv.groupby("name").agg(move=("move_flicks", "mean"), score=(CH["flicks"], "mean")).reset_index()
ols = smf.ols("score ~ move", pl).fit()
rho = stats.spearmanr(pl.move, pl.score)
R["torso"] = dict(names=pl.name.tolist(), move=pl.move.round(2).tolist(), score=pl.score.round(3).tolist(),
                  a=float(ols.params["Intercept"]), b=float(ols.params["move"]), r2=float(ols.rsquared),
                  p=float(ols.pvalues["move"]), rho=float(rho[0]), rho_p=float(rho[1]),
                  score_name=CH["flicks"])

# ---------------------------------------------------------------- 5. hit placement distribution
hp = os.path.join(OUT, "hit_placement_shots.csv")
if os.path.exists(hp):
    h = pd.read_csv(hp).merge(runs[["run_id", "name", "cond", "scenario"]], on="run_id")
    rs = np.round(np.arange(0.1, 1.01, 0.1), 2)
    place = {}
    for scen in ["gridshot", "microadjust"]:
        place[scen] = {}
        for c in ["Control"] + PREPS:
            s = h[(h.scenario == scen) & (h.cond == c)]
            per = [s.groupby("name").norm.apply(lambda x: 100 * (x <= r).mean()).mean() for r in rs]
            place[scen][c] = [round(float(v), 1) for v in per]
    R["placement"] = dict(r=rs.tolist(), **place)

# ---------------------------------------------------------------- physiology series
ph = pd.read_csv(os.path.join(OUT, "physiology_sittings.csv"))
b = ph[ph.cond == "Breathing"].dropna(subset=["rest_sdnn", "paced_sdnn"])
R["sdnn"] = dict(names=b.name.tolist(), rest=b.rest_sdnn.round(1).tolist(), paced=b.paced_sdnn.round(1).tolist())
R["hr_play"] = {c: ph[ph.cond == c].d_hr_play.round(2).tolist() for c in ["Control"] + PREPS}
ph["pct_play"] = 100 * (ph.play_hr - ph.rest_hr) / ph.rest_hr
R["hr_play_pct"] = {c: ph[ph.cond == c].pct_play.round(2).tolist() for c in ["Control"] + PREPS}
wp = ph.pivot(index="name", columns="cond", values="pct_play")[["Control", "Physical"]].dropna()
R["hr_play_pct_phys_vs_ctl"] = dict(pts=float((wp.Physical - wp.Control).mean()),
                                    p=float(stats.ttest_rel(wp.Physical, wp.Control).pvalue))

json.dump(R, open(os.path.join(OUT, "deck_models.json"), "w"), indent=1)

print("mixed:", {k: f"{v['pct']:+.1f}% [{v['lo']:+.1f},{v['hi']:+.1f}] p={v['p']:.4f}" for k, v in eff.items()})
print(f"fitts: MT = {fitts['a']:.3f} + {fitts['b']:.3f} ID  R2={fitts['r2']:.3f} (binned {fitts['r2_binned']:.3f}) n={fitts['n']}")
print("  by cond:", {k: f"a={v['a']:.3f} b={v['b']:.3f} MT={v['mean_MT']:.3f}" for k, v in fitts["by_cond"].items()})
print("  shift:", {k: f"{v['ms']:+.0f} ms p={v['p']:.3f}" for k, v in fitts["shift_ms"].items()})
c = R["cardiac"]
print(f"cardiac: LR chi2={c['lr_chi2']:.2f} p={c['lr_p']:.4f} wald p={c['wald_p']:.4f} peak at {c['peak_phase']:.2f} swing {c['swing_pts']:.2f} pts")
t = R["torso"]
print(f"torso ({t['score_name']}): slope {t['b']:.4f}/mg R2={t['r2']:.2f} p={t['p']:.3f} rho={t['rho']:.2f} p={t['rho_p']:.3f}")
if "placement" in R:
    print("placement gridshot:", {k: v[4] for k, v in R["placement"]["gridshot"].items()}, "(% within half radius)")
print("sdnn means", np.mean(R["sdnn"]["rest"]), np.mean(R["sdnn"]["paced"]))
