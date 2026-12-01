"""Everything else the Polar H10 recorded: raw ECG, the chest accelerometer,
contact quality -- and what they say about the study.

    .venv/Scripts/python stats/polar.py      (after analyze.py)

Reads sensors/data/raw/* and the FPSci databases read-only. Writes
stats/out/polar_*.csv and stats/out/polar.json.

Parts
  1. data quality      contact, artifact rejection, ECG/ACC sample rates
  2. ECG R-peaks       detected here from 130 Hz ECG; validated against the
                       strap's RR intervals. The strap's per-beat timestamps are
                       reconstructed and drift +-100 ms, so all cardiac TIMING
                       below uses ECG R-peaks.
  3. accelerometer     torso stillness (rest / preparation / play), the
                       marching dose (cadence, intensity), torso posture, and
                       respiration from chest motion -- validated against the
                       paced-breathing block before it is trusted anywhere else.
  4. cardiac phase     where in the heartbeat each shot was fired, and whether
                       that predicts a hit (biathlon analogue, slide ref [5]).
  5. pulse in the aim  crosshair speed across the cardiac cycle: does each
                       heartbeat leave a mark in the aim trace?
"""
from __future__ import annotations

import csv
import glob
import json
import math
import os
import sqlite3
import warnings
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from scipy import signal, stats
import statsmodels.formula.api as smf

from helpers import paired

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "out")
RAW = os.path.join(ROOT, "sensors", "data", "raw")
COND = ["Control", "Aim", "Breathing", "Physical"]

cells = pd.read_csv(os.path.join(OUT, "dataset_runs.csv"))
sit = pd.read_csv(os.path.join(OUT, "physiology_sittings.csv"))
R = {}


def ts(s):
    s = str(s)
    fmt = "%Y-%m-%d %H:%M:%S.%f" if "." in s else "%Y-%m-%d %H:%M:%S"
    return datetime.strptime(s, fmt).replace(tzinfo=timezone.utc).timestamp()


# ------------------------------------------------------------------ 2. ECG

def r_peaks(rec):
    e = pd.read_csv(os.path.join(RAW, rec, "ecg.csv"), usecols=["t_unix", "ecg_uv"])
    t, x, fs = e.t_unix.values, e.ecg_uv.values.astype(float), 130.0
    b, a = signal.butter(3, [8 / (fs / 2), 30 / (fs / 2)], "band")
    y = signal.filtfilt(b, a, x)
    env = np.convolve(y ** 2, np.ones(8) / 8, "same")
    pk, _ = signal.find_peaks(env, distance=int(0.3 * fs), height=np.percentile(env, 90) * 0.3)
    out = []
    for p in pk:
        lo, hi = max(p - 6, 0), min(p + 6, len(y) - 1)
        q = lo + int(np.argmax(np.abs(y[lo:hi])))
        if 0 < q < len(y) - 1:                         # parabolic refinement of the peak time
            y0, y1, y2 = abs(y[q - 1]), abs(y[q]), abs(y[q + 1])
            den = y0 - 2 * y1 + y2
            frac = 0.5 * (y0 - y2) / den if den != 0 else 0.0
            out.append(t[q] + frac * (t[q + 1] - t[q]))
    rt = np.unique(np.round(np.array(out), 4))
    # drop physiologically impossible gaps (ectopic / missed) from use as cycle bounds
    return rt


def ecg_validation(rec, rt):
    r = pd.read_csv(os.path.join(RAW, rec, "rr.csv"))
    span = rt[-1] - rt[0]
    rr_e = np.diff(rt) * 1000
    return dict(ecg_beats=len(rt), strap_beats=len(r), beats_ratio=len(rt) / len(r),
                ecg_median_rr=float(np.median(rr_e)), strap_median_rr=float(r.rr_ms.median()),
                ecg_hr=60 * len(rt) / span)


# ---------------------------------------------------------- 3. accelerometer

def load_acc(rec):
    A = pd.read_csv(os.path.join(RAW, rec, "acc.csv"), usecols=["t_unix", "acc_x_mg", "acc_y_mg", "acc_z_mg"])
    return A.t_unix.values, A[["acc_x_mg", "acc_y_mg", "acc_z_mg"]].values.astype(float)


def movement_index(ta, X, a0, b0):
    """RMS of the dynamic (0.5-15 Hz) acceleration magnitude, in mg."""
    m = (ta >= a0) & (ta < b0)
    if m.sum() < 200:
        return None
    b, a = signal.butter(2, [0.5 / 25, 15 / 25], "band")
    dyn = signal.filtfilt(b, a, X[m], axis=0)
    return float(np.sqrt((dyn ** 2).sum(1).mean()))


def tilt_deg(ta, X, a0, b0, ref):
    """Angle between the mean gravity vector in this window and in the reference window."""
    m = (ta >= a0) & (ta < b0)
    if m.sum() < 50:
        return None
    g = X[m].mean(0)
    c = g @ ref / (np.linalg.norm(g) * np.linalg.norm(ref))
    return float(np.degrees(np.arccos(np.clip(c, -1, 1))))


def acc_resp(ta, X, a0, b0, band=(0.08, 0.6)):
    """Breaths/min from chest motion: first principal axis, 0.05-0.7 Hz, Welch peak."""
    m = (ta >= a0) & (ta < b0)
    if m.sum() < 50 * 60:
        return None
    Z = X[m] - X[m].mean(0)
    _, _, vt = np.linalg.svd(Z, full_matrices=False)
    s = signal.detrend(Z @ vt[0])
    b, a = signal.butter(2, [0.05 / 25, 0.7 / 25], "band")
    s = signal.filtfilt(b, a, s)
    f, p = signal.welch(s, fs=50, nperseg=min(len(s), 50 * 64))
    k = (f >= band[0]) & (f <= band[1])
    return float(f[k][np.argmax(p[k])] * 60)


def cadence(ta, X, a0, b0):
    """Steps/min while marching: dominant 0.8-3.5 Hz component of |a|."""
    m = (ta >= a0) & (ta < b0)
    if m.sum() < 50 * 30:
        return None
    mag = np.linalg.norm(X[m], axis=1)
    mag = signal.detrend(mag)
    f, p = signal.welch(mag, fs=50, nperseg=50 * 16)
    k = (f >= 0.8) & (f <= 3.5)
    return float(f[k][np.argmax(p[k])] * 60)


# --------------------------------------------------------- FPSci, read-only

def db_events(db):
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    rows = c.execute("select time, event, position_az, position_el from Player_Action "
                     "where state='trialTask' order by time").fetchall()
    c.close()
    return rows


def run_db(run_id):
    p = os.path.join(ROOT, "FPSci-bin", "results", run_id + ".db")
    return p if os.path.exists(p) else None


def phase_of(times, rt):
    """Cardiac phase (0-1, R to R) and ms since the last R, for each time."""
    i = np.searchsorted(rt, times) - 1
    ok = (i >= 0) & (i < len(rt) - 1)
    ph = np.full(len(times), np.nan)
    ms = np.full(len(times), np.nan)
    cyc = np.full(len(times), np.nan)
    ii = i[ok]
    L = rt[ii + 1] - rt[ii]
    good = (L > 0.3) & (L < 1.6)                   # an artifact-free cycle
    idx = np.where(ok)[0][good]
    ph[idx] = (times[idx] - rt[ii[good]]) / L[good]
    ms[idx] = (times[idx] - rt[ii[good]]) * 1000
    cyc[idx] = L[good] * 1000
    return ph, ms, cyc


# ====================================================================== run

qual, ecgv, accrows, shots, aimph = [], [], [], [], []
for rec in sorted(sit.recording.unique()):
    d = os.path.join(RAW, rec)
    s = sit[sit.recording == rec].iloc[0]
    sj = json.load(open(os.path.join(d, "session.json")))
    hr = pd.read_csv(os.path.join(d, "hr.csv"))
    mk = list(csv.DictReader(open(os.path.join(d, "markers.csv"))))
    t0 = float(mk[0]["t_unix"])
    manual = [float(m["t_unix"]) for m in mk if m["label"] == "manual_marker"]
    runs = cells[(cells.name == s["name"]) & (cells.cond == s.cond)]
    # the play window, from the first to the last gameplay frame in the databases
    ev_all = {}
    for _, r in runs.iterrows():
        db = run_db(r.run_id)
        if db:
            ev_all[r.run_id] = db_events(db)
    ends = [ts(ev[-1][0]) for ev in ev_all.values() if ev]
    starts = [ts(ev[0][0]) for ev in ev_all.values() if ev]
    play0, play1 = min(starts), max(ends)
    prep0 = t0 + 120
    if manual and 100 <= manual[0] - t0 <= 260:
        prep0 = manual[0]

    # 1. quality
    qual.append(dict(recording=rec, name=s["name"], cond=s.cond,
                     contact_ok_pct=float(100 * (hr.contact == "ok").mean()),
                     ecg_hz=sj["effective_rates_hz"]["ecg"], acc_hz=sj["effective_rates_hz"]["acc"],
                     rest_rejected_pct=None, clock_residual_ms=sj["clock_fit"]["residual_ms"],
                     errors=len(sj.get("errors", []))))

    # 2. ECG
    rt = r_peaks(rec)
    v = ecg_validation(rec, rt)
    v.update(recording=rec, name=s["name"], cond=s.cond)
    ecgv.append(v)

    # 3. accelerometer
    ta, X = load_acc(rec)
    ref = X[(ta >= t0) & (ta < t0 + 120)].mean(0)
    row = dict(recording=rec, name=s["name"], cond=s.cond, session_index=int(s.session_index),
               move_rest=movement_index(ta, X, t0 + 10, t0 + 120),
               move_prep=movement_index(ta, X, prep0, play0),
               move_play=movement_index(ta, X, play0, play1),
               tilt_play_vs_rest=tilt_deg(ta, X, play0, play1, ref),
               resp_rest=acc_resp(ta, X, t0, t0 + 120),
               resp_play=acc_resp(ta, X, play0, play1))
    if s.cond == "Breathing":
        row["resp_paced"] = acc_resp(ta, X, prep0, min(prep0 + 300, play0), band=(0.05, 0.6))
        row["rr_paced_hz"] = s.paced_resp_hz
    if s.cond == "Physical":
        m_end = manual[2] if len(manual) >= 3 else prep0 + 360
        row["march_cadence_spm"] = cadence(ta, X, prep0, m_end)
        row["march_move_mg"] = movement_index(ta, X, prep0, m_end)
        row["march_s"] = m_end - prep0
    for _, r in runs.iterrows():
        ev = ev_all.get(r.run_id)
        if ev:
            row["move_" + r.scenario] = movement_index(ta, X, ts(ev[0][0]), ts(ev[-1][0]))
    accrows.append(row)

    # 4. shots in cardiac time  (click games; tracking 'hit/miss' are beam frames)
    # Cardiac timing needs the strap clock mapped to within a few ms; one
    # recording (P02, Aim) has a 397 ms fit residual and is left out here.
    timing_ok = sj["clock_fit"]["residual_ms"] <= 50
    for _, r in runs.iterrows():
        ev = ev_all.get(r.run_id)
        if not ev or not timing_ok:
            continue
        if r.scenario != "tracking":
            sh = [(ts(t), e) for t, e, *_ in ev if e in ("destroy", "hit", "miss")]
            if not sh:
                continue
            tt = np.array([x[0] for x in sh])
            hit = np.array([x[1] in ("destroy", "hit") for x in sh], int)
            ph, ms, cyc = phase_of(tt, rt)
            for k in range(len(tt)):
                shots.append(dict(name=r["name"], cond=r.cond, scenario=r.scenario, run_id=r.run_id,
                                  session_index=r.session_index, hit=hit[k], phase=ph[k], ms_since_r=ms[k],
                                  cycle_ms=cyc[k], shot_index=k))
        # 5. crosshair speed across the cardiac cycle (every game; tracking and microadjust matter most)
        fr = [(ts(t), az, el) for t, e, az, el in ev if e == "aim" and az is not None]
        if len(fr) < 1000:
            continue
        ft = np.array([f[0] for f in fr])
        az = np.radians([f[1] for f in fr]); el = np.radians([f[2] for f in fr])
        cang = np.sin(el[:-1]) * np.sin(el[1:]) + np.cos(el[:-1]) * np.cos(el[1:]) * np.cos(az[1:] - az[:-1])
        dang = np.degrees(np.arccos(np.clip(cang, -1, 1)))
        dt = np.diff(ft)
        ok = dt > 0
        spd = np.full(len(dang), np.nan)
        spd[ok] = dang[ok] / dt[ok]
        tm = ft[1:]
        ph, _, _ = phase_of(tm, rt)
        good = np.isfinite(ph) & np.isfinite(spd)
        if good.sum() < 500:
            continue
        bins = np.minimum((ph[good] * 10).astype(int), 9)
        sp = spd[good]
        med = np.nanmedian(sp)
        prof = [float(np.mean(sp[bins == b])) / float(np.mean(sp)) for b in range(10)]
        # share of frames moving (> 0) per bin, robust to big sweeps
        mov = [float(np.mean(sp[bins == b] > 0)) for b in range(10)]
        aimph.append(dict(name=r["name"], cond=r.cond, scenario=r.scenario, run_id=r.run_id,
                          **{f"spd_b{b}": prof[b] for b in range(10)}, **{f"mov_b{b}": mov[b] for b in range(10)}))
    print("done", rec, s["name"], s.cond, len(rt), "R-peaks")

qual = pd.DataFrame(qual); ecgv = pd.DataFrame(ecgv); acc = pd.DataFrame(accrows)
shots = pd.DataFrame(shots); aimph = pd.DataFrame(aimph)
for name, df in [("quality", qual), ("ecg_validation", ecgv), ("acc", acc), ("shots_cardiac", shots),
                 ("aim_cardiac", aimph)]:
    df.to_csv(os.path.join(OUT, f"polar_{name}.csv"), index=False)

# ================================================================= analyses

R["quality"] = dict(contact_ok_median=float(qual.contact_ok_pct.median()),
                    contact_ok_min=float(qual.contact_ok_pct.min()),
                    ecg_hz_range=[float(qual.ecg_hz.min()), float(qual.ecg_hz.max())],
                    acc_hz_range=[float(qual.acc_hz.min()), float(qual.acc_hz.max())],
                    clock_residual_ms_median=float(qual.clock_residual_ms.median()),
                    clock_residual_ms_max=float(qual.clock_residual_ms.max()),
                    recordings_with_errors=int((qual.errors > 0).sum()), n=len(qual))
R["ecg"] = dict(beats_ratio_median=float(ecgv.beats_ratio.median()),
                beats_ratio_range=[float(ecgv.beats_ratio.min()), float(ecgv.beats_ratio.max())],
                median_rr_diff_ms=float((ecgv.ecg_median_rr - ecgv.strap_median_rr).abs().median()),
                worst=ecgv.loc[(ecgv.beats_ratio - 1).abs().idxmax()][["name", "cond", "beats_ratio"]].to_dict())

# accelerometer respiration: does it recover the paced 6/min?
b = acc[acc.cond == "Breathing"]
R["acc_resp_validation"] = dict(paced_bpm=b.resp_paced.round(2).tolist(),
                                within_1_of_6=int(((b.resp_paced - 6).abs() <= 1.0).sum()), n=len(b),
                                rr_derived_paced_bpm=(b.rr_paced_hz * 60).round(2).tolist())
# agreement with the RR-derived rest rate (both methods, same window)
m_ = acc.merge(sit[["name", "cond", "rest_resp_hz"]], on=["name", "cond"])
rr_rest = m_.rest_resp_hz * 60
R["acc_resp_rest_vs_rr"] = dict(spearman=float(stats.spearmanr(m_.resp_rest, rr_rest, nan_policy="omit")[0]),
                                median_abs_diff_bpm=float((m_.resp_rest - rr_rest).abs().median()))


def by_cond(df, col):
    w = df.pivot_table(index="name", columns="cond", values=col)
    out = {c: dict(mean=float(w[c].mean()), sd=float(w[c].std())) for c in COND if c in w}
    out["vs_control"] = {c: paired(w[c] - w["Control"]) for c in COND[1:] if c in w}
    return out


R["movement"] = {k: by_cond(acc, k) for k in ["move_rest", "move_play", "tilt_play_vs_rest", "resp_play"]}
R["movement"]["rest_vs_play"] = paired(acc.move_play - acc.move_rest)
p = acc[acc.cond == "Physical"]
R["march"] = dict(cadence_spm=p.set_index("name").march_cadence_spm.round(1).to_dict(),
                  cadence_median=float(p.march_cadence_spm.median()),
                  move_mg=p.set_index("name").march_move_mg.round(1).to_dict(),
                  move_vs_rest_ratio=float((p.march_move_mg / p.move_rest).median()))
# dose-response: does marching harder raise HR more?
pp = p.merge(sit[["name", "cond", "march_peak_hr", "peak_pct_above_rest", "d_hr_play_trait"]], on=["name", "cond"])
R["march"]["move_vs_peak_pct_spearman"] = list(map(float, stats.spearmanr(pp.march_move_mg, pp.peak_pct_above_rest)))
R["march"]["cadence_vs_peak_pct_spearman"] = list(map(float, stats.spearmanr(pp.march_cadence_spm, pp.peak_pct_above_rest)))

# torso movement during a run vs that run's performance (within person)
sc = pd.read_csv(os.path.join(OUT, "dataset_runs_models.csv"))
CH = json.load(open(os.path.join(OUT, "models.json")))["chosen"]
mv = []
for _, r in acc.iterrows():
    for s_ in ["gridshot", "flicks", "microadjust", "tracking"]:
        if pd.notna(r.get("move_" + s_)):
            mv.append(dict(name=r["name"], cond=r.cond, scenario=s_, move=r["move_" + s_]))
mv = pd.DataFrame(mv)
mv = mv.merge(sc[["name", "cond", "scenario", "session_index"] + sorted(set(CH.values()))],
              on=["name", "cond", "scenario"])
coup = {}
for s_ in ["gridshot", "flicks", "microadjust", "tracking"]:
    d = mv[mv.scenario == s_].copy()
    d["score"] = np.log(d[CH[s_]])
    d["move_w"] = d.move - d.groupby("name").move.transform("mean")
    d["move_b"] = d.groupby("name").move.transform("mean")
    m = smf.mixedlm("score ~ move_w + move_b + session_index", d, groups=d["name"]).fit(reml=False)
    coup[s_] = dict(within_pct_per_mg=float(100 * (math.exp(m.fe_params["move_w"]) - 1)), within_p=float(m.pvalues["move_w"]),
                    between_pct_per_mg=float(100 * (math.exp(m.fe_params["move_b"]) - 1)), between_p=float(m.pvalues["move_b"]),
                    move_mean_mg=float(d.move.mean()))
R["torso_vs_score"] = coup

# 4. cardiac phase of shots
sh = shots.dropna(subset=["phase"]).copy()
sh["q"] = np.minimum((sh.phase * 4).astype(int), 3)
sh["systole"] = (sh.ms_since_r < 300).astype(int)
cp = {}
for s_ in ["all", "gridshot", "flicks", "microadjust"]:
    d = sh if s_ == "all" else sh[sh.scenario == s_]
    # per person hit rate by quarter of the cycle
    hq = d.groupby(["name", "q"]).hit.mean().unstack()
    fr = stats.friedmanchisquare(*[hq[c] for c in hq.columns]) if hq.notna().all().all() else None
    # Rayleigh test of shot timing per person: are clicks locked to a cardiac phase?
    ray = {}
    for n_, g in d.groupby("name"):
        ang = 2 * np.pi * g.phase.values
        Rbar = np.abs(np.mean(np.exp(1j * ang)))
        nn = len(ang)
        z = nn * Rbar ** 2
        ray[n_] = dict(n=nn, R=float(Rbar), p=float(math.exp(-z) * (1 + (2 * z - z * z) / (4 * nn))))
    # systole vs diastole, within person
    hs = d.groupby(["name", "systole"]).hit.mean().unstack()
    form = "hit ~ C(q) + C(name)" + (" + C(scenario)" if s_ == "all" else "")
    lg = smf.logit(form, d).fit(disp=0)
    lg0 = smf.logit(form.replace("C(q) + ", ""), d).fit(disp=0)
    lr = 2 * (lg.llf - lg0.llf)
    cp[s_] = dict(n_shots=len(d), hit_by_quarter={int(k): float(v) for k, v in d.groupby("q").hit.mean().items()},
                  share_by_quarter={int(k): float(v) for k, v in d.q.value_counts(normalize=True).sort_index().items()},
                  friedman_p=None if fr is None else float(fr.pvalue),
                  logit_lrt=dict(chi2=float(lr), df=3, p=float(stats.chi2.sf(lr, 3))),
                  systole_minus_diastole=paired(100 * (hs[1] - hs[0])),
                  rayleigh_n_sig=int(sum(v["p"] < 0.05 for v in ray.values())), rayleigh=ray)
R["cardiac_phase_shots"] = cp
# does cardiac phase matter more at high heart rate (Physical), as in biathlon?
d = sh.copy()
d["phys"] = (d.cond == "Physical").astype(int)
lg = smf.logit("hit ~ systole * phys + C(name) + C(scenario)", d).fit(disp=0)
R["cardiac_phase_x_physical"] = dict(b=float(lg.params["systole:phys"]), p=float(lg.pvalues["systole:phys"]),
                                     systole_b=float(lg.params["systole"]), systole_p=float(lg.pvalues["systole"]))

# 5. the pulse in the aim
ap = {}
for s_ in ["all", "gridshot", "flicks", "microadjust", "tracking"]:
    d = aimph if s_ == "all" else aimph[aimph.scenario == s_]
    pm = d.groupby("name")[[f"spd_b{b}" for b in range(10)]].mean()
    fr = stats.friedmanchisquare(*[pm[c] for c in pm.columns])
    prof = pm.mean().values
    ap[s_] = dict(n_runs=len(d), profile=[float(x) for x in prof], peak_bin=int(np.argmax(prof)),
                  peak_minus_trough_pct=float(100 * (prof.max() - prof.min())), friedman_p=float(fr.pvalue),
                  early_vs_late=paired(100 * (pm[["spd_b1", "spd_b2", "spd_b3"]].mean(1) - pm[["spd_b6", "spd_b7", "spd_b8"]].mean(1))))
R["aim_cardiac"] = ap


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


json.dump(clean(R), open(os.path.join(OUT, "polar.json"), "w"), indent=1)
print("wrote polar.json")
