# btp

Does a warm-up change how well you aim, and can a heart-rate strap see it?

**→ Read the findings: [BTP_Final_Report.pdf](BTP_Final_Report.pdf) (full report) · [REPORT.md](REPORT.md) (summary)**

Two halves that never talk to each other while recording. FPSci records aim
performance, a Polar H10 records heart rate and ECG, and both stamp every row
with UTC in the same format — so joining them is a time comparison and nothing
more. No sync step, no markers to line up, no shared clock to maintain.

Afterwards they share one thing: the aim-metric engine in `app/fpsci_metrics`.
Both the exporter and the heart-rate join derive performance through it, so no
number is computed twice.

## Results

10 participants, 39 sittings, 156 analysed runs; a Polar H10 recorded HR, RR,
130 Hz ECG and 50 Hz accelerometer through every sitting. Each person did all
four preparations (Control, Aim warmup, Breathing at 6 breaths/min, Physical
warm-up to 45-50% above resting HR) and was compared against their own Control.

- **The preparations produced the intended body states.** Paced breathing put
  the RR-spectrum peak at the 6/min target in 10 of 10 sittings and raised SDNN
  from 65 to 107 ms (p = .001). Physical warm-up kept play HR 5.8 bpm above
  Control (p = .004), and it stayed raised through all four tasks.
- **Performance rose over Control under every preparation, most under
  Physical:** +20% on gridshot (Holm p = .009, BF10 55, 9 of 9 people), +24% on
  flicks, +26% on tracking, using per-game scores chosen for test-retest
  reliability before looking at condition effects.
- **That rise cannot yet be credited to the preparations.** Control was always
  the first sitting and Physical the last, so condition is confounded with
  practice (VIF 21). A session-number-only model fits better than a
  condition model in all four tasks. The design fix is a fifth Control sitting
  plus Williams-square counterbalancing.
- **The arousal-task-match hypothesis was not supported.** The test is
  practice-proof because it compares tasks within a sitting. It came out null
  (BF10 0.32), and Breathing was never the best preparation on precision tasks.
- **Heart rate did not predict performance**, between or within people.
- **Exploratory signals from the strap:** hit rate varies with where in the
  cardiac cycle the shot lands (p = .008, 10,032 shots, R-peaks detected from
  the raw ECG), and torso stillness during flicks tracks flick skill (p = .011).

Report with figures: [REPORT.md](REPORT.md). Every test in detail:
[results/findings.md](results/findings.md). The interactive
report is [results/stats/report.html](results/stats/report.html) (download and
open it). Every table and model output is in [results/stats/](results/stats/),
and the code that produced it is in [stats/](stats/README.md).

Participants appear only by code (P02-P11), as the consent form promises.
`python stats/publish.py` writes `results/` from the local outputs and refuses
to finish if any name survives.

## Run a session

```
python app/run_study.py
```

Pick the participant, pick the warm-up, hit Launch. Play, answer **Submit this
run?** after each run, and quit FPSci through its menu when you are done. Each
run exports itself a few seconds after it finishes.

With the heart-rate strap, start the recorder first and give it two quiet
minutes for a resting baseline:

```
cd sensors
python record.py --subject <the id you pick in the launcher>
# ... play the session ...
python correlate.py
```

## Layout

```
app/           the harness: launcher, exporter, metric engine, tests
FPSci-bin/     the game (stock FirstPersonScience.exe) and its config
  results/     raw, one database per run, never modified
study/         sittings.csv (local only), consent forms, deck generators
analysis/      derived CSVs, per scenario and per person
sensors/       Polar H10 capture and the heart-rate join
stats/         the statistical analysis; outputs to stats/out (local only)
results/       the published, pseudonymised results and write-up
docs/          the rewrite plan, and a snapshot of the pre-rewrite config
FPSci/         FPSci source, for reference and the original parser
```

Two rules hold everywhere: **raw data is never modified**, and **anything
derived can be deleted and rebuilt** from a script. `analysis/` and
`sensors/data/processed/` are both disposable; `FPSci-bin/results/`,
`sensors/data/raw/` and `study/` are not.

`study/sittings.csv` is the odd one out and the most easily lost: it is the
only record of which warm-up condition was running, it is written by the
launcher rather than measured, and nothing can reconstruct it from the
databases. It sits outside `analysis/` because `--rebuild` deletes that tree --
which destroyed this file once. It records participants by name, so it is no
longer committed (the repository is public): **back it up separately.** A
pseudonymised copy is published as `results/sittings.csv`.

## Where the numbers end up

```
analysis/
  gridshot/mokshagna/
    runs.csv        one row per run -- the headline table
    trials.csv
    shots.csv       per shot: aim, nearest target, angular error
    targets.csv
    mouse/          per-frame input trace, one file per run

  _discarded/       runs the player answered "No" to
  _pending/         runs whose submit answer could not be read
  _index/
    runs.csv        the ledger: every run, where it went, headline metrics
    participants.csv
```

A run answered "No" is not deleted. Its raw database and its derived rows both
survive, just out of the way of the analysis tables.

## The four scenarios

Modelled on Aim Labs tasks, defined in `FPSci-bin/experimentconfig.Any`:

| id | task | shape |
|----|------|-------|
| `gridshot` | Gridshot Ultimate | 3 static targets, respawning, 60 s |
| `flicks` | Spidershot | pairs of targets across the whole screen, 3 s shot clock |
| `microadjust` | Microshot | 3 small static targets, precision, 60 s |
| `tracking` | Spheretrack | one moving target, hold-to-beam, 60 s |

## Docs

- **[results/findings.md](results/findings.md)** — every analysis, its result,
  and what can and cannot be claimed.
- **[stats/README.md](stats/README.md)** — the analysis pipeline and how to rerun it.
- **[docs/rewrite-plan.html](docs/rewrite-plan.html)** — why the harness looks
  like this. Read this before changing how data is collected.
- **[app/README.md](app/README.md)** — the harness, and three traps that will
  otherwise bite you.
- **[sensors/README.md](sensors/README.md)** — capture, and what each stream is.
- **[sensors/docs/](sensors/docs/)** — data format, the BLE protocol, and the join.

## Tests

```
python app/tests/run_all.py                    the harness (5 suites)
python sensors/tests/test_protocol.py          decoding, clock, HRV
python sensors/tests/test_end_to_end.py        a synthetic session, joined
python sensors/tests/test_multi_db.py          one sitting, several databases
python sensors/tests/test_shared_metrics.py    both consumers agree exactly
```

None of them touch Bluetooth, and none need recorded data -- they generate
what they need when `FPSci-bin/results` is empty. They run on a clean checkout.
