"""Aim-performance metrics from FPSci result databases.

The metric code here is a refactor of FPSci/scripts/analysis/fpsci_parse.py --
same geometry, same numbers, no CLI and no output layer. Where that script was
a program, this is a library the exporter calls:

    from fpsci_metrics import analyse

    result = analyse("FPSci-bin/results")
    for run in result.runs:
        print(run["scenario"], run["accuracy_pct"])

``analyse`` deliberately does not decide where anything is written. Routing
rows into per-scenario, per-person files is the exporter's job.
"""

from __future__ import annotations

import os
import sqlite3
import sys

from .aggregate import aggregate_sessions, build_runs
from . import mouse
from .csvio import write_csv
from .questions import clean_answer, submit_state
from .results import Results, collect_dbs
from .sessions import attach_warmup, index_sessions
from .trial import analyse_trial

__all__ = [
    "analyse", "MetricSet", "Results", "collect_dbs", "write_csv",
    "clean_answer", "submit_state", "mouse",
]


class MetricSet:
    """Everything derived from one call to :func:`analyse`.

    ``runs`` is the headline table: exactly one row per run, comparable across
    scenarios. ``sessions`` also carries runs with no completed trials, so an
    abandoned run stays visible instead of silently vanishing.

    ``mouse`` is the per-frame input trace and is empty unless ``with_mouse``
    was asked for. It is one to two orders of magnitude larger than everything
    else combined, so nothing pays for it by default.
    """

    __slots__ = ("runs", "trials", "shots", "targets", "sessions", "mouse",
                 "databases")

    def __init__(self, runs, trials, shots, targets, sessions, databases,
                 mouse=None):
        self.runs = runs
        self.trials = trials
        self.shots = shots
        self.targets = targets
        self.sessions = sessions
        self.mouse = mouse if mouse is not None else []
        self.databases = databases

    def __repr__(self):
        base = ("MetricSet(runs=%d, trials=%d, shots=%d, targets=%d, "
                "sessions=%d, databases=%d"
                % (len(self.runs), len(self.trials), len(self.shots),
                   len(self.targets), len(self.sessions), len(self.databases)))
        if self.mouse:
            base += ", mouse=%d" % len(self.mouse)
        return base + ")"


def load(paths, on_error=None):
    """Open and read every database, skipping ones that cannot be used.

    Loading is a separate pass from analysis because session numbering spans
    all databases: a subject's Nth run is only knowable once every file is in
    hand.
    """
    report = on_error or (lambda msg: print(msg, file=sys.stderr))
    loaded = []
    for path in paths:
        try:
            res = Results(path)
            res.load()
        except sqlite3.Error as e:
            report(f"  !! {os.path.basename(path)}: {e}")
            continue
        if not res.has("Trials"):
            report(f"  -- {os.path.basename(path)}: no Trials table, skipping")
            continue
        loaded.append(res)
    return loaded


def analyse(target, on_error=None, with_mouse=False):
    """Derive every metric table from a database, or a directory of them.

    ``target`` may be a path to one .db, a directory containing them, or an
    already-collected list of paths.

    ``with_mouse`` additionally builds the per-frame input trace and folds its
    totals into each run row. Off by default: the trace is tens of thousands of
    rows per run, and only the exporter wants it.
    """
    if isinstance(target, (list, tuple)):
        paths = list(target)
    else:
        paths = collect_dbs(target)

    loaded = load(paths, on_error=on_error)
    if not loaded:
        return MetricSet([], [], [], [], [], [])

    insts = index_sessions(loaded)
    attach_warmup(insts, loaded)

    all_trials, all_shots, all_targets, all_sessions = [], [], [], []
    all_mouse = []
    for res in loaded:
        tm = []
        user_row = res.users[0] if getattr(res, "users", None) else None
        for tr in res.trials:
            m = analyse_trial(res, tr, all_shots, all_targets, insts)
            if not m:
                continue
            tm.append(m)
            if with_mouse:
                identity = {"trial_id": m.get("trial_id"),
                            "trial_index": m.get("trial_index")}
                rows = mouse.trace(res, tr, user_row, identity)
                m.update(mouse.summarise(rows))
                all_mouse.extend(rows)
        all_trials.extend(tm)
        all_sessions.extend(aggregate_sessions(res, tm, insts))

    runs = build_runs(all_trials)
    if with_mouse:
        mouse.fold_runs(runs, all_trials)

    return MetricSet(runs, all_trials, all_shots, all_targets, all_sessions,
                     loaded, mouse=all_mouse)
