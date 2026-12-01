"""Build the tidy analysis tables from the study's own outputs.

Reads only what the harness already produced -- nothing in analysis/ or
sensors/data/ is modified:

    analysis/<scenario>/<person>/runs.csv   aim metrics, one row per run
    study/sittings.csv                      warm-up condition per stretch
    sensors/data/raw/<rec>/{rr,markers}.csv the strap, re-segmented here
    sensors/data/processed/<rec>/summary.json  which databases a recording joins

Physiology is recomputed from raw RR rather than taken from sessions_hr.csv,
because correlate.py was run with two different baseline anchors across the
study (pre-trial for Control/Aim, recording-start for Breathing/Physical).
Under Aim warmup the pre-trial window is the aim routine itself, so those
deltas are against the intervention, not rest. Here every sitting uses the
same rule: rest = the first 120 s of the recording.
"""

from __future__ import annotations

import csv
import glob
import json
import os
import sys
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from scipy import signal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "sensors"))
from polar_h10.hrv import filter_rr, hrv_metrics  # noqa: E402  the project's own HRV

CONDITIONS = ["Control", "Aim warmup", "Breathing", "Physical warmup"]
SHORT = {"Control": "Control", "Aim warmup": "Aim", "Breathing": "Breathing",
         "Physical warmup": "Physical"}
SCENARIOS = ["gridshot", "flicks", "microadjust", "tracking"]
PILOT_CODES = {"P02", "P03"}        # the two participants the revised predictions came from


def _names_for(codes):
    """Participant codes -> the names the harness keys people by (local registry)."""
    path = os.path.join(ROOT, "analysis", "_index", "participants.csv")
    with open(path, newline="", encoding="utf-8") as f:
        return {r["name"] for r in csv.DictReader(f) if r["participant"] in codes}


PILOT = _names_for(PILOT_CODES)
REST_S = 120.0

# Aim metrics carried into the tidy table. sign = +1 if higher is better.
METRICS = {
    "accuracy_pct": +1,
    "kills_per_second": +1,
    "shots_per_second": 0,
    "time_to_first_hit_s": -1,
    "reaction_time_s": -1,
    "angular_error_deg": -1,
    "normalized_error": -1,
    "initial_angular_error_deg": 0,
    "time_on_target_pct": +1,
    "path_efficiency": +1,
    "submovement_count": 0,
    "overshoot_count": 0,
    "peak_angular_velocity_dps": 0,
    "angular_velocity_dps": 0,
    "aim_jitter_dps2": 0,
    "mouse_path_deg": 0,
    "mouse_static_frame_pct": 0,
}


def ts(utc: str) -> float:
    fmt = "%Y-%m-%d %H:%M:%S.%f" if "." in utc else "%Y-%m-%d %H:%M:%S"
    return datetime.strptime(utc, fmt).replace(tzinfo=timezone.utc).timestamp()


# --------------------------------------------------------------------------- runs

def load_runs() -> pd.DataFrame:
    files = [f for f in glob.glob(os.path.join(ROOT, "analysis", "*", "*", "runs.csv"))
             if not os.path.basename(os.path.dirname(os.path.dirname(f))).startswith("_")]
    df = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    df = df[df.submitted == "yes"].copy()
    df["t_start"] = df.start_time.map(ts)
    df["t_end"] = df.end_time.map(ts)
    df["date"] = df.start_time.str[:10]
    return df


def attach_recordings(runs: pd.DataFrame) -> pd.DataFrame:
    """Tag each run with the Polar recording whose span contains it."""
    recs = []
    for d in sorted(glob.glob(os.path.join(ROOT, "sensors", "data", "raw", "2*"))):
        mk = os.path.join(d, "markers.csv")
        if not os.path.exists(mk):
            continue
        rows = list(csv.DictReader(open(mk)))
        recs.append((os.path.basename(d), float(rows[0]["t_unix"]), float(rows[-1]["t_unix"])))
    def find(t0, t1):
        for rid, a, b in recs:
            if a <= t0 and t1 <= b + 5:
                return rid
        return None
    runs["recording"] = [find(a, b) for a, b in zip(runs.t_start, runs.t_end)]
    return runs


def one_per_cell(runs: pd.DataFrame) -> pd.DataFrame:
    """One run per participant x condition x scenario.

    Only P02/Control/gridshot has two: an early attempt at 04:39 outside any
    heart-rate recording, and the 05:03 run inside the recorded sitting. Keep the
    one with a recording, then the later one.
    """
    runs = runs.sort_values(["recording", "t_start"], na_position="first")
    keep = runs.groupby(["name", "warmup", "scenario"]).tail(1)
    dropped = runs.loc[~runs.index.isin(keep.index), ["run_id", "name", "warmup", "scenario"]]
    return keep.sort_values(["name", "t_start"]).reset_index(drop=True), dropped


def add_design(df: pd.DataFrame) -> pd.DataFrame:
    sit = (df.groupby(["name", "warmup"]).agg(t=("t_start", "min"), date=("date", "first"))
             .reset_index().sort_values(["name", "t"]))
    sit["session_index"] = sit.groupby("name").cumcount() + 1
    first = sit.groupby("name").t.transform("min")
    sit["days_since_first"] = (sit.t - first) / 86400.0
    df = df.merge(sit[["name", "warmup", "session_index", "days_since_first"]],
                  on=["name", "warmup"])
    df["cond"] = df.warmup.map(SHORT)
    df["pilot"] = df.name.isin(PILOT)
    # order of the scenario inside its sitting (1 = played first)
    df["scenario_position"] = df.groupby(["name", "warmup"]).t_start.rank().astype(int)
    return df


# ---------------------------------------------------------------------- physiology

def read_rr(rec_dir):
    t, rr = [], []
    with open(os.path.join(rec_dir, "rr.csv")) as f:
        for r in csv.DictReader(f):
            t.append(float(r["t_cumulative_unix"] or r["t_unix"]))
            rr.append(float(r["rr_ms"]))
    return np.array(t), np.array(rr)


def window(t, rr, a, b):
    m = (t >= a) & (t < b)
    return rr[m].tolist(), t[m]


def hrv(t, rr, a, b):
    vals, _ = window(t, rr, a, b)
    return hrv_metrics(vals)


def resp_peak_hz(t, rr, a, b, fs=4.0):
    """Dominant respiratory frequency from the RR tachogram (RSA peak).

    Clean the series with the project's filter, resample evenly at 4 Hz, detrend,
    Welch PSD, peak in 0.05-0.40 Hz. Needs >= 90 s to resolve 0.1 Hz.
    """
    m = (t >= a) & (t < b)
    tt, vv = t[m], rr[m]
    if len(vv) < 60 or (b - a) < 90:
        return None
    kept, _ = filter_rr(vv.tolist())
    keep = np.isin(vv, kept)
    tt, vv = tt[keep], vv[keep]
    grid = np.arange(tt[0], tt[-1], 1 / fs)
    x = signal.detrend(np.interp(grid, tt, vv))
    f, p = signal.welch(x, fs=fs, nperseg=min(len(x), int(fs * 64)), noverlap=None)
    band = (f >= 0.05) & (f <= 0.40)
    return float(f[band][np.argmax(p[band])])


def physiology(cells: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Per-sitting manipulation-check table, and per-run HR columns."""
    sittings, per_run = [], []
    for (name, warmup), g in cells.groupby(["name", "warmup"]):
        rid = g.recording.dropna().unique()
        if len(rid) != 1:
            continue
        d = os.path.join(ROOT, "sensors", "data", "raw", rid[0])
        t, rr = read_rr(d)
        mk = list(csv.DictReader(open(os.path.join(d, "markers.csv"))))
        t0 = float(mk[0]["t_unix"])
        manual = [float(m["t_unix"]) - t0 for m in mk if m["label"] == "manual_marker"]
        play0, play1 = g.t_start.min(), g.t_end.max()
        rest = hrv(t, rr, t0, t0 + REST_S)
        # preparation = from the end of rest to the first trial
        prep_a = t0 + REST_S
        if manual and 100 <= manual[0] <= 260:
            prep_a = t0 + manual[0]
        prep = hrv(t, rr, prep_a, play0)
        play = hrv(t, rr, play0, play1)
        row = dict(name=name, warmup=warmup, cond=SHORT[warmup], recording=rid[0],
                   session_index=int(g.session_index.iloc[0]),
                   rest_hr=rest["hr_mean_bpm"], rest_rmssd=rest["rmssd_ms"],
                   rest_sdnn=rest["sdnn_ms"], rest_beats=rest["n_beats"],
                   prep_s=round(play0 - prep_a, 1),
                   prep_hr=prep["hr_mean_bpm"], prep_hr_max=prep["hr_max_bpm"],
                   prep_rmssd=prep["rmssd_ms"], prep_sdnn=prep["sdnn_ms"],
                   play_hr=play["hr_mean_bpm"], play_rmssd=play["rmssd_ms"],
                   play_sdnn=play["sdnn_ms"],
                   rest_resp_hz=resp_peak_hz(t, rr, t0, t0 + REST_S),
                   n_manual_markers=len(manual))
        row["d_hr_play"] = row["play_hr"] - row["rest_hr"]
        row["d_rmssd_play"] = row["play_rmssd"] - row["rest_rmssd"]
        if warmup == "Breathing":
            # the paced block: 5 min from the end of rest
            b_end = t0 + manual[1] if len(manual) >= 2 and manual[1] - (prep_a - t0) > 200 else prep_a + 300
            b_end = min(b_end, play0)
            pb = hrv(t, rr, prep_a, b_end)
            row.update(paced_resp_hz=resp_peak_hz(t, rr, prep_a, b_end),
                       paced_sdnn=pb["sdnn_ms"], paced_rmssd=pb["rmssd_ms"],
                       paced_hr=pb["hr_mean_bpm"], paced_s=round(b_end - prep_a))
        if warmup == "Physical warmup":
            # time to reach 1.45 x rest HR, from the beat series itself
            kept, _ = filter_rr(rr.tolist())
            mask = np.isin(rr, kept)
            tb, hb = t[mask], 60000.0 / rr[mask]
            m = (tb >= prep_a) & (tb < play0)
            hb_s = pd.Series(hb[m]).rolling(5, min_periods=3).median().values
            target = 1.45 * rest["hr_mean_bpm"]
            hit = np.where(hb_s >= target)[0]
            row.update(target_hr=round(target, 1),
                       march_peak_hr=float(np.nanmax(hb_s)) if len(hb_s) else None,
                       reached_target=bool(len(hit)),
                       time_to_target_s=float(tb[m][hit[0]] - prep_a) if len(hit) else None,
                       peak_pct_above_rest=float(100 * (np.nanmax(hb_s) / rest["hr_mean_bpm"] - 1)))
        sittings.append(row)
        for _, r in g.iterrows():
            w = hrv(t, rr, r.t_start, r.t_end)
            per_run.append(dict(run_id=r.run_id, hr_run=w["hr_mean_bpm"], rmssd_run=w["rmssd_ms"],
                                d_hr_run=None if w["hr_mean_bpm"] is None else w["hr_mean_bpm"] - rest["hr_mean_bpm"],
                                rest_hr=rest["hr_mean_bpm"], rest_rmssd=rest["rmssd_ms"]))
    return pd.DataFrame(sittings), pd.DataFrame(per_run)


def build():
    runs = attach_recordings(load_runs())
    cells, dropped = one_per_cell(runs)
    cells = add_design(cells)
    sit, per_run = physiology(cells)
    cells = cells.merge(per_run, on="run_id", how="left")
    cells = cells.merge(sit[["name", "warmup", "d_hr_play", "play_rmssd"]], on=["name", "warmup"], how="left")
    keep = (["participant", "name", "pilot", "warmup", "cond", "session_index", "days_since_first",
             "scenario", "scenario_position", "run_id", "recording", "start_time"]
            + list(METRICS) + ["hr_run", "rmssd_run", "d_hr_run", "rest_hr", "rest_rmssd",
                               "d_hr_play", "play_rmssd"])
    return cells[keep], sit, dropped


if __name__ == "__main__":
    c, s, d = build()
    print(c.shape, s.shape)
    print(d)
