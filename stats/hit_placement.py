"""Where inside the target each hit landed, gridshot + microadjust.

shots.csv measures every shot against the nearest target *at the shot's
timestamp*. In respawning scenarios the killed target has already jumped to its
new spot by then (same target_id), so hit errors there are meaningless. Here the
hit target's position is taken from its last trajectory sample *before* the shot.
"""
import bisect, math, os, sys
import numpy as np, pandas as pd
from scipy import stats

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))
from fpsci_metrics.results import Results
from fpsci_metrics.geometry import vec_to_azel, angsep_deg  # noqa

runs = pd.read_csv(os.path.join(ROOT, "stats", "out", "dataset_runs.csv"))
runs = runs[runs.scenario.isin(["gridshot", "microadjust"])][["run_id", "name", "cond", "scenario"]]

rows = []
for rid in runs.run_id:
    res = Results(os.path.join(ROOT, "FPSci-bin", "results", rid + ".db"))
    res.load()
    for a in res.actions:
        if a.get("state") != "trialTask" or a.get("event") not in ("hit", "destroy"):
            continue
        tr = res.tracks.get(a.get("target_id"))
        if tr is None:
            continue
        t = a["_t"]
        i = bisect.bisect_left(tr.times, t) - 1          # last sample strictly before the shot
        if i < 0 or t - tr.times[i] > 0.05:
            continue
        p = tr.pos[i]
        cam = (a.get("position_x"), a.get("position_y"), a.get("position_z"))
        if None in p or None in cam:
            continue
        dx, dy, dz = p[0] - cam[0], p[1] - cam[1], p[2] - cam[2]
        d = math.sqrt(dx * dx + dy * dy + dz * dz)
        taz, tel = vec_to_azel(dx, dy, dz)
        e = angsep_deg(a["position_az"], a["position_el"], taz, tel)
        r = res.angular_radius(res.target_size_m(tr.target_id), d)
        rows.append(dict(run_id=rid, err_deg=e, rad_deg=r, norm=e / r))
    res.close()

h = pd.DataFrame(rows)
h.to_csv(os.path.join(ROOT, "stats", "out", "hit_placement_shots.csv"), index=False)
print("hits matched:", len(h), " inside target (norm<=1.05):", round((h.norm <= 1.05).mean() * 100, 1), "%")
print(h.groupby(h.run_id.str.split("_").str[0]).norm.describe().round(3))

per_run = h.groupby("run_id").agg(
    off_centre=("norm", lambda x: 100 * x.median()),
    err_deg=("err_deg", "median"),
    inner_half=("norm", lambda x: 100 * (x <= 0.5).mean()),
    bullseye=("norm", lambda x: 100 * (x <= 0.25).mean()),
).reset_index().merge(runs, on="run_id")
p = per_run.groupby(["scenario", "name", "cond"]).mean(numeric_only=True).reset_index()
p.to_csv(os.path.join(ROOT, "stats", "out", "hit_placement_person.csv"), index=False)

METRICS = [("off_centre", "Median hit distance from centre (% radius)", -1),
           ("err_deg", "Median hit distance from centre (deg)", -1),
           ("inner_half", "Hits in inner half of radius (%)", +1),
           ("bullseye", "Hits in inner quarter of radius (%)", +1)]
for scen in ["gridshot", "microadjust"]:
    q = p[p.scenario == scen]
    print(f"\n=== {scen}")
    for m, lab, sign in METRICS:
        w = q.pivot(index="name", columns="cond", values=m)
        line = f"{lab:46s} Ctl {w['Control'].mean():6.2f} |"
        for c in ["Aim", "Breathing", "Physical"]:
            if c not in w:
                continue
            x = w[["Control", c]].dropna()
            diff = x[c] - x["Control"]
            better = int(((sign * diff) > 0).sum())
            t = stats.ttest_rel(x[c], x["Control"]).pvalue
            wil = stats.wilcoxon(x[c], x["Control"]).pvalue
            dz = diff.mean() / diff.std(ddof=1)
            line += f" {c[:5]} {x[c].mean():6.2f} ({100*diff.mean()/x['Control'].mean():+5.1f}%, {better}/{len(x)}, p={t:.3f}/{wil:.3f}, dz={dz:+.2f}) |"
        print(line)
