"""The per-frame mouse trace: what the hand actually did, sample by sample.

Everything else in this package answers "how did the run go". This answers
"how did the crosshair get there", which is the raw input record and by far the
largest thing FPSci logs -- 16k to 26k samples in a single 60 s run.

FPSci does not log mouse counts. It logs where the player was aiming, as
azimuth and elevation, once per rendered frame. Physical mouse travel is
recovered from that: the angle between consecutive samples divided by the
player's sensitivity gives millimetres, and DPI turns millimetres into counts.

    mm     = angular movement (deg) / (deg per mm)
    counts = mm * dpi / 25.4

Sensitivity comes from the ``Users`` row FPSci writes at session start.
``cmp360`` (centimetres of mouse travel per 360 degree turn) is preferred
because FPSci computes it from the sensitivity actually in force; the
configured ``mouse_deg_per_mm`` is the fallback. On the reference setup the two
agree exactly: 30 cm/360 is 0.833 mm/deg is 1.2 deg/mm.

A caveat worth stating plainly: this is a reconstruction, not a capture. It is
sampled at the frame rate, so movement finer than one frame is invisible, and
at ~470 fps the render rate outruns a 1000 Hz mouse only some of the time. It
is the true aim trajectory; it is an estimate of the hand.
"""

from __future__ import annotations

from .geometry import angsep_deg, parse_time

MM_PER_INCH = 25.4


def sensitivity(user_row):
    """(degrees per mm, dpi) for a player, or (None, None) if not logged."""
    if not user_row:
        return None, None

    def num(key):
        try:
            v = user_row.get(key)
            return float(v) if v not in (None, "") else None
        except (TypeError, ValueError):
            return None

    dpi = num("mouse_dpi")
    cm360 = num("cmp360")
    if cm360 and cm360 > 0:
        # 360 degrees per (cm360 * 10) mm.
        return 360.0 / (cm360 * 10.0), dpi
    return num("mouse_deg_per_mm"), dpi


def trace(res, trial, user_row, identity=None):
    """Per-frame samples for one trial, with movement derived between them.

    Returns [] when the trial has no usable window. Shot events are kept inline
    rather than filtered out, so a plot of the trajectory can mark where the
    player fired without joining another table.
    """
    t0 = parse_time(trial.get("start_time"))
    t1 = parse_time(trial.get("end_time"))
    if t0 is None or t1 is None:
        return []

    deg_per_mm, dpi = sensitivity(user_row)
    counts_per_mm = (dpi / MM_PER_INCH) if dpi else None

    rows = []
    prev_t = prev_az = prev_el = None
    for a in res.actions_between(t0, t1):
        az, el = a.get("position_az"), a.get("position_el")
        if az is None or el is None:
            continue
        t = a["_t"]

        d_deg = dt = speed = mm = counts = None
        if prev_t is not None:
            dt = t - prev_t
            d_deg = angsep_deg(prev_az, prev_el, az, el)
            if dt > 0:
                speed = d_deg / dt
            if deg_per_mm:
                mm = d_deg / deg_per_mm
                if counts_per_mm:
                    counts = mm * counts_per_mm

        row = dict(identity or {})
        row.update({
            "t_rel_s": t - t0,
            "dt_s": dt,
            "state": a.get("state"),
            "event": a.get("event") if a.get("event") != "aim" else "",
            "target_id": a.get("target_id") or "",
            "az_deg": az,
            "el_deg": el,
            "d_az_deg": None if prev_az is None else az - prev_az,
            "d_el_deg": None if prev_el is None else el - prev_el,
            "d_deg": d_deg,
            "speed_dps": speed,
            "mouse_mm": mm,
            "mouse_counts": counts,
        })
        rows.append(row)
        prev_t, prev_az, prev_el = t, az, el

    return rows


#: Per-run rollup: how to combine each per-trial total.
RUN_ROLLUP = (
    ("mouse_samples", "sum"),
    ("mouse_path_deg", "sum"),
    ("mouse_path_mm", "sum"),
    ("mouse_path_cm", "sum"),
    ("mouse_peak_dps", "max"),
    ("mouse_static_frame_pct", "mean"),
)


def fold_runs(runs, trials):
    """Carry the per-trial mouse totals up onto the run rows.

    Done here rather than in ``aggregate.RUN_SPEC`` on purpose. That module is
    a verbatim extract of the original parser and the golden test diffs against
    it byte-for-byte, so adding columns there would break the proof that the
    refactor changed nothing. Folding from outside keeps the mouse trace
    strictly additive: ask for it and the columns appear, do not and the output
    is unchanged.
    """
    def key(row):
        return (row.get("db"), row.get("subject_id"),
                row.get("session_number"), row.get("session_id"))

    by_run = {}
    for t in trials:
        by_run.setdefault(key(t), []).append(t)

    for run in runs:
        members = by_run.get(key(run), [])
        for name, how in RUN_ROLLUP:
            values = [m[name] for m in members
                      if isinstance(m.get(name), (int, float))]
            if not values:
                continue
            if how == "sum":
                run[name] = sum(values)
            elif how == "max":
                run[name] = max(values)
            else:
                run[name] = sum(values) / len(values)
    return runs


def summarise(rows):
    """Totals worth carrying up to the run row, from a finished trace."""
    moves = [r["d_deg"] for r in rows if isinstance(r.get("d_deg"), (int, float))]
    mms = [r["mouse_mm"] for r in rows if isinstance(r.get("mouse_mm"), (int, float))]
    speeds = [r["speed_dps"] for r in rows
              if isinstance(r.get("speed_dps"), (int, float))]
    still = sum(1 for d in moves if d == 0.0)
    return {
        "mouse_samples": len(rows),
        "mouse_path_deg": sum(moves) if moves else None,
        "mouse_path_mm": sum(mms) if mms else None,
        "mouse_path_cm": (sum(mms) / 10.0) if mms else None,
        "mouse_peak_dps": max(speeds) if speeds else None,
        # At an unlocked frame rate the render loop outruns the mouse, so a
        # large share of frames repeat the previous reading exactly. Reporting
        # it keeps anyone from reading those zeros as the player holding still.
        "mouse_static_frame_pct": (100.0 * still / len(moves)) if moves else None,
    }
