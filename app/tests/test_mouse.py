#!/usr/bin/env python3
"""The per-frame mouse trace: is it there, is it physically right, is it free?

    python app/tests/test_mouse.py

Three things matter. The trace has to reach a file in the right folder. The
derived physical movement has to be arithmetically correct, because millimetres
and counts are a reconstruction and a wrong sensitivity would be invisible in
the numbers. And asking for it must not change any other table -- the trace is
additive, not a rewrite.

No pytest needed -- run it directly.
"""

from __future__ import annotations

import csv
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(HERE)
for _p in (APP, HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import export                                          # noqa: E402
import synthetic                                       # noqa: E402
from fpsci_metrics import analyse, mouse               # noqa: E402

MM_PER_INCH = 25.4

_failures = []


def check(ok, label, detail=""):
    print("  [%s] %s%s" % ("PASS" if ok else "FAIL", label,
                           "  " + detail if detail else ""))
    if not ok:
        _failures.append(label)


def test_sensitivity_maths():
    print("\nsensitivity is read and applied correctly")

    # The reference setup: 30 cm per 360 degrees, 800 DPI.
    deg_per_mm, dpi = mouse.sensitivity(
        {"cmp360": 30.0, "mouse_dpi": 800.0, "mouse_deg_per_mm": 1.2})
    check(abs(deg_per_mm - 1.2) < 1e-9,
          "30 cm/360 resolves to 1.2 deg/mm", "got %.6f" % deg_per_mm)
    check(dpi == 800.0, "dpi is carried through")

    # cmp360 wins over the configured value, because FPSci computes it from
    # the sensitivity actually in force.
    d2, _ = mouse.sensitivity(
        {"cmp360": 60.0, "mouse_dpi": 800.0, "mouse_deg_per_mm": 1.2})
    check(abs(d2 - 0.6) < 1e-9, "cmp360 takes precedence over deg_per_mm",
          "got %.6f, expected 0.6" % d2)

    # Fallback when cmp360 is missing.
    d3, _ = mouse.sensitivity({"mouse_dpi": 800.0, "mouse_deg_per_mm": 2.0})
    check(d3 == 2.0, "falls back to mouse_deg_per_mm")

    check(mouse.sensitivity(None) == (None, None), "no user row is not a crash")
    check(mouse.sensitivity({}) == (None, None), "an empty user row is not a crash")


def test_trace_physics():
    print("\nderived movement is arithmetically right")
    tmp = tempfile.mkdtemp(prefix="fpsci_mouse_")
    try:
        db = os.path.join(tmp, "gridshot_M_1.db")
        synthetic.make_run(db, scenario="gridshot", duration_s=6)
        result = analyse([db], with_mouse=True)
        rows = result.mouse
        for res in result.databases:
            res.close()

        check(len(rows) > 100, "a trace was produced", "%d samples" % len(rows))

        moving = [r for r in rows if r["d_deg"] and r["d_deg"] > 0]
        check(moving, "some samples show movement", "%d moving" % len(moving))

        # mm = degrees / (deg per mm); counts = mm * dpi / 25.4.
        # The synthetic user is the reference setup: 1.2 deg/mm, 800 dpi.
        bad_mm = [r for r in moving
                  if abs(r["mouse_mm"] - r["d_deg"] / 1.2) > 1e-9]
        check(not bad_mm, "millimetres match degrees / (deg per mm)",
              "%d wrong" % len(bad_mm))

        bad_counts = [r for r in moving
                      if abs(r["mouse_counts"]
                             - r["mouse_mm"] * 800.0 / MM_PER_INCH) > 1e-6]
        check(not bad_counts, "counts match mm * dpi / 25.4",
              "%d wrong" % len(bad_counts))

        bad_speed = [r for r in moving
                     if r["dt_s"] and abs(r["speed_dps"]
                                          - r["d_deg"] / r["dt_s"]) > 1e-6]
        check(not bad_speed, "speed matches degrees / dt", "%d wrong" % len(bad_speed))

        first = rows[0]
        check(first["d_deg"] is None and first["mouse_mm"] is None,
              "the first sample has no movement to report, and says so")

        # Totals must agree with the samples they came from.
        run = result.runs[0]
        total = sum(r["d_deg"] for r in rows if r["d_deg"])
        check(abs(run["mouse_path_deg"] - total) < 1e-6,
              "the run total is the sum of its samples",
              "%.4f vs %.4f" % (run["mouse_path_deg"], total))
        check(abs(run["mouse_path_cm"] - run["mouse_path_mm"] / 10.0) < 1e-9,
              "cm and mm agree")
        check(run["mouse_samples"] == len(rows), "sample count matches")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_additive_only():
    print("\nasking for the trace changes nothing else")
    tmp = tempfile.mkdtemp(prefix="fpsci_mouse_add_")
    try:
        db = os.path.join(tmp, "gridshot_M_1.db")
        synthetic.make_run(db, scenario="gridshot", duration_s=6)

        plain = analyse([db])
        for res in plain.databases:
            res.close()
        withm = analyse([db], with_mouse=True)
        for res in withm.databases:
            res.close()

        check(plain.mouse == [], "no trace unless asked for")

        # Every column the plain run had must be untouched by the mouse pass.
        a, b = plain.runs[0], withm.runs[0]
        drifted = [k for k in a if a[k] != b.get(k)]
        check(not drifted, "every existing run column is unchanged",
              ", ".join(drifted[:4]) if drifted else "%d columns" % len(a))

        added = sorted(set(b) - set(a))
        check(all(k.startswith("mouse_") for k in added),
              "the only new columns are the mouse ones", ", ".join(added))

        ta, tb = plain.trials[0], withm.trials[0]
        drifted_t = [k for k in ta if ta[k] != tb.get(k)]
        check(not drifted_t, "every existing trial column is unchanged",
              ", ".join(drifted_t[:4]))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_exported_to_its_own_folder():
    print("\nthe trace is exported to a folder of its own")
    tmp = tempfile.mkdtemp(prefix="fpsci_mouse_exp_")
    try:
        results = os.path.join(tmp, "results")
        analysis = os.path.join(tmp, "analysis")
        os.makedirs(results)
        synthetic.make_run(os.path.join(results, "gridshot_S_1.db"),
                           scenario="gridshot", subject="Synth", duration_s=5)

        export.run_export(results, analysis, log=lambda _m: None)

        folder = os.path.join(analysis, "gridshot", "synth", export.MOUSE_DIR)
        check(os.path.isdir(folder), "a mouse/ folder was created",
              os.path.relpath(folder, analysis))
        files = os.listdir(folder) if os.path.isdir(folder) else []
        check(files == ["gridshot_S_1.csv"], "one file per run, named by run id",
              str(files))

        if files:
            with open(os.path.join(folder, files[0]), newline="",
                      encoding="utf-8") as f:
                reader = csv.DictReader(f)
                header = reader.fieldnames
                rows = list(reader)
            check(tuple(header) == export.MOUSE_COLUMNS,
                  "columns are the declared set, in order")
            check(len(rows) > 100, "the file holds the samples",
                  "%d rows" % len(rows))
            check("run_id" not in header,
                  "the run id is not repeated on every row -- it is the filename")

        led = export.read_csv(os.path.join(analysis, export.INDEX_DIR, "runs.csv"))
        check(led and int(led[0]["mouse_samples"]) == len(rows),
              "the ledger records how many samples the run has",
              led[0].get("mouse_samples") if led else "no ledger")

        # A second export must not duplicate or strand the trace.
        export.run_export(results, analysis, rebuild=True, log=lambda _m: None)
        again = os.listdir(folder) if os.path.isdir(folder) else []
        check(again == files, "a rebuild reproduces exactly the same files",
              str(again))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    print("mouse trace")
    test_sensitivity_maths()
    test_trace_physics()
    test_additive_only()
    test_exported_to_its_own_folder()
    print()
    if _failures:
        print("%d check(s) failed." % len(_failures))
        return 1
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
