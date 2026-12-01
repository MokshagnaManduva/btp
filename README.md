# btp

Does a warm-up change how well you aim, and can a heart-rate strap see it?

## Results

**→ Full final report: [BTP_Final_Report.pdf](BTP_Final_Report.pdf)** (14 pages:
methods, data quality, every result with figures and tables, limitations and next steps)

10 participants, 39 sittings, 156 analysed runs. A Polar H10 recorded HR, RR,
130 Hz ECG and a 50 Hz accelerometer through every sitting, time-joined to every
shot. Each person did four preparations (Control, Aim warm-up, paced Breathing,
Physical warm-up) and was compared with their own Control.

- **The preparations produced their intended body states.** Paced breathing
  raised HRV in 10 of 10 sittings (SDNN 65 → 107 ms, p = .001). Physical warm-up
  kept heart rate 5.8 bpm above Control throughout play (p = .004).
- **Aim scores rose over Control under every preparation, most after Physical**:
  gridshot +20% (Holm p = .009, BF₁₀ 55, 9 of 9 people).
- **That rise can't yet be credited to the preparations.** Control always came
  first and Physical last, and a practice-only model fits better than a
  preparation model in all four tasks. The fix is a fifth Control sitting and
  counterbalanced orders.
- **The arousal–task-match hypothesis was not supported.** The practice-proof
  within-sitting test was null (BF₁₀ 0.32).
- **Heart rate did not predict performance**, within or between people.
- **Exploratory, from the raw sensor streams:** shots early in the cardiac cycle
  hit more often (p = .008, 10,032 shots, R-peaks detected from the ECG), and
  players with less torso movement had higher flick throughput (ρ = −0.76, p = .011).

Participants appear only by code (P02–P11). The analysis code and every
result table are on the
[`mouse-trace`](https://github.com/MokshagnaManduva/btp/tree/mouse-trace) branch.

Two halves that never talk to each other while recording. FPSci records aim
performance, a Polar H10 records heart rate and ECG, and both stamp every row
with UTC in the same format — so joining them is a time comparison and nothing
more. No sync step, no markers to line up, no shared clock to maintain.

Afterwards they share one thing: the aim-metric engine in `app/fpsci_metrics`.
Both the exporter and the heart-rate join derive performance through it, so no
number is computed twice.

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
study/         sittings.csv -- which warm-up was in force, and when
analysis/      derived CSVs, per scenario and per person
sensors/       Polar H10 capture and the heart-rate join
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
which destroyed this file once.

## Where the numbers end up

```
analysis/
  gridshot/mokshagna/
    runs.csv        one row per run -- the headline table
    trials.csv
    shots.csv       per shot: aim, nearest target, angular error
    targets.csv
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

- **[docs/rewrite-plan.html](docs/rewrite-plan.html)** — why the harness looks
  like this. Read this before changing how data is collected.
- **[app/README.md](app/README.md)** — the harness, and three traps that will
  otherwise bite you.
- **[sensors/README.md](sensors/README.md)** — capture, and what each stream is.
- **[sensors/docs/](sensors/docs/)** — data format, the BLE protocol, and the join.

## Tests

```
python app/tests/run_all.py                    the harness
python sensors/tests/test_protocol.py          decoding, clock, HRV
python sensors/tests/test_end_to_end.py        a synthetic session, joined
python sensors/tests/test_multi_db.py          one sitting, several databases
python sensors/tests/test_shared_metrics.py    both consumers agree exactly
```

None of them touch Bluetooth, and none need recorded data -- they generate
what they need when `FPSci-bin/results` is empty. They run on a clean checkout.
