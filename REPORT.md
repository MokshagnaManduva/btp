# Does a warm-up change how well you aim? A wearable-sensor study

**M. Mokshagna** · B.Tech Project, IIIT Sri City · Principal investigator: Dr. Anish Chand Turlapaty
Data collected Sep–Nov 2026 · 10 participants · 39 sittings · 156 analysed runs

---

## Summary

Ten FPS players each did four sittings on separate days. Before each sitting they
did one preparation: sitting quietly (**Control**), a short **Aim** routine,
paced **Breathing** at 6 breaths/min, or a **Physical** warm-up (marching to
45–50% above resting heart rate). They then played four aim tasks. A Polar H10
chest strap recorded heart rate, beat-to-beat (RR) intervals, raw 130 Hz ECG and
a 50 Hz accelerometer through every sitting, time-aligned to every shot.

1. **The preparations worked on the body.** Paced breathing raised
   heart-rate variability in 10 of 10 sittings (SDNN 65 → 107 ms, p = .001).
   Physical warm-up kept heart rate 5.8 bpm above Control throughout play (p = .004).
2. **Aim scores rose over Control under every preparation, most after Physical:**
   +20% on gridshot (Holm-corrected p = .009, Bayes factor 55, 9 of 9 people).
3. **The study cannot yet credit that rise to the preparations.** Control was
   always the first sitting and Physical the last, and accuracy rises by about
   2 points a session from practice alone. A practice-only model explains the data
   better than a preparation model in all four tasks.
4. **The main hypothesis was not supported.** It said arousal helps speed tasks
   and calm helps precision tasks. That test compares tasks within a sitting, so
   practice cannot fake it, and it came out null (BF₁₀ = 0.32). Breathing was never
   the best preparation for precision.
5. **Heart rate did not predict performance**, between or within people.
6. **Two exploratory signals came from the strap.** Shots fired just after a
   heartbeat hit more often (p = .008, 10,032 shots). Players whose torso moved
   less during play scored higher on flicks (ρ = −0.76, p = .011).

---

## 1. Question and hypotheses

Does pre-game preparation measurably change aiming performance, with each
participant as their own control? The arousal–task-match hypothesis made specific
predictions. Raised arousal (Physical) should help the speed tasks, gridshot and
flicks. Lowered arousal and higher vagal tone (Breathing) should help the
precision tasks, microadjust and tracking.

## 2. Setup

```
 FPSci (NVIDIA research aim platform)        Polar H10 chest strap (BLE)
 4 scenarios, per-frame mouse trace          HR, RR, 130 Hz ECG, 50 Hz accelerometer
            │                                             │
            └──── every row stamped in UTC, same format ──┘
                               │
                 time join (no sync markers needed)
                               │
       shared aim-metric engine  →  tidy dataset  →  stats/
```

| Task | Modelled on | Tests |
|---|---|---|
| gridshot | Gridshot Ultimate | speed and throughput: 3 respawning targets, 60 s |
| flicks | Spidershot | ballistic snaps across the screen, 3 s shot clock |
| microadjust | Microshot | fine precision on small targets, 60 s |
| tracking | Spheretrack | smooth pursuit of one moving target, 60 s |

Each sitting followed the same steps:

1. **Rest:** two minutes of seated rest, used as the baseline.
2. **Preparation:**
   - Breathing: 5 minutes paced at 0.1 Hz.
   - Physical: march until heart rate reaches 1.45× that day's rest, hold for 5 minutes, then sit for 90 s.
   - Aim: the short aim routine.
   - Control: sit quietly.
3. **Play:** the four tasks, always in the same order.

**Signal processing**, all recomputed from raw data under one rule for every sitting:

- RR artefact filtering, then time-domain HRV (SDNN, RMSSD).
- Respiratory frequency taken from the spectral peak of the RR series (resampled to 4 Hz, Welch, 0.05–0.40 Hz).
- R-peaks detected directly in the 130 Hz ECG for heartbeat timing. The strap's own beat timestamps are about ±100 ms off.
- The ECG beat count matched the strap's (median ratio 1.00).
- Strap-to-PC clock fit: median residual 2.3 ms.
- Electrode contact was 99.8–100% in all 39 sittings.

## 3. The preparations produced the intended states

![Breathing raised HRV in every sitting; only Physical kept heart rate up during play](results/figures/manipulation_check.png)

- **Breathing:** the RR spectrum peaked at the 6/min target (0.078–0.109 Hz) in
  10 of 10 sittings. SDNN rose by 42 ms (95% CI 21–63). RMSSD rose in 9 of 10.
- **Physical:**
  - All 9 participants who did it reached the target, in a median of 61 s, peaking 54–94% above rest.
  - During play, heart rate stayed 5.8 bpm above Control (95% CI 2.4–9.1).
  - It was still 11 bpm above typical rest by the fourth task.
- Aim warm-up and Breathing did not raise heart rate during play.

## 4. Performance against each person's own Control

Each task has many possible scores. For each task I chose the score that was
most consistent within a person across sittings (ICC). The choice was fixed
before looking at any condition effects, with 31 candidates in total, including
Fitts' throughput (ISO 9241-9).

![Change versus Control per task and preparation, with 95% confidence intervals](results/figures/change_vs_control.png)

| Task (score) | Aim | Breathing | Physical |
|---|---|---|---|
| gridshot (game-style) | +16.5% (p = .028) | +15.9% (.011) | **+20.2% (.001, Holm .009, BF 55)** |
| flicks (Fitts' throughput) | +7.9% (.31) | +5.6% (.45) | **+23.6% (.026)** |
| microadjust (data-weighted) | +5.3% (.024) | +4.7% (.015) | +7.4% (.008) |
| tracking (time on target) | +20.6% (.020) | +13.6% (.10) | **+25.7% (.009)** |

Physical gave the largest gain in 19 of 24 combinations of score and task. Most
of the gain on the click tasks came from more kills per second (+7–13%), not from
smaller aiming error.

## 5. Why those gains can't be credited to the preparations yet

![Accuracy rises every session regardless of preparation](results/figures/practice_curve.png)

Every participant started with Control and ended with Physical. Only two swapped
the middle pair. Condition and session number are therefore nearly collinear
(variance inflation factor 21), and accuracy rises at every session in every
task.

- **Model comparison (Akaike weights):** a session-only model beats a condition
  model in every task (gridshot 0.60 vs 0.29, microadjust 0.89 vs 0.06).
- **Adding condition on top of session** never improves the fit (p = .31–.94).

The honest reading: practice alone is enough to explain the rise. The data
cannot rule a preparation effect in or out.

## 6. The hypothesis test practice cannot fake

Each person played all four tasks in every sitting. So comparing a
preparation's gain on speed tasks with its gain on precision tasks cancels the
session effect. This contrast is the one the arousal–task hypothesis actually
predicts.

| Test | Result |
|---|---|
| Physical − Breathing, speed vs precision | 0.01 SD (95% CI −0.46 to 0.47), p = .98, **BF₁₀ = 0.32** |
| Any preparation task-specific? | No (all BF₁₀ 0.38–0.55) |
| Breathing best on a precision task | **0 of 18** person-task pairs (practice-only simulation expects 4.4; p = .007) |
| Heart rate vs accuracy, within person | no link in any task (p = .44–.96), no inverted U |

**Verdict:** the gains were general, not matched to task type. Breathing never
favoured precision.

## 7. Exploratory findings from the raw sensor streams

**Heartbeat timing and hitting** (R-peaks detected in the ECG, 10,032 shots):

| Part of the cardiac cycle | Hit rate |
|---|---|
| 1st quarter (just after the beat) | 91.3% |
| 2nd quarter | 90.8% |
| 3rd quarter | 90.3% |
| 4th quarter | 89.1% |

- Shots within 300 ms of a beat hit 1.7 points more often (8 of 10 people, p = .008).
- Nobody timed their clicks to the heartbeat: shots were spread evenly across the cycle.
- This mirrors cardiac-cycle effects reported in rifle and biathlon shooting.

**Accelerometer:**

- Players whose torso moved more while playing scored lower on flicks (ρ = −0.76, p = .011).
- Everyone sat stiller and leaned forward 11–17° when playing.
- Breathing rate estimated from chest motion recovered the paced 6/min in 7 of 10 sittings.

Both findings are exploratory: small effects, several tests, and they need replication.

## 8. Limitations

- **Fixed condition order** confounds preparation with practice (section 5).
- **Ten participants.** A paired test here detects only large effects (dz ≥ 1.07
  at 80% power). Realistic effects (dz 0.3–0.5) need roughly 35–90 people in a
  counterbalanced design.
- **Accuracy alone is unreliable** on gridshot and flicks (ICC 0.18–0.20), which
  is why reliability-selected scores are used.
- **Who gained most:** people with low Control scores gained most, but regression
  to the mean and the 100% ceiling produce that pattern on their own.

## 9. Next steps

1. **A fifth Control sitting per person** (~6 min). It measures each person's
   practice gain directly and makes Physical vs Control a comparison where
   practice works *against* Physical.
2. **Williams Latin-square counterbalancing** for new participants, recruited in
   multiples of 4.
3. **One or two familiarisation sittings** first. Accuracy was still climbing at session 4.
4. **Pre-register one reliable outcome per task.**

## Reproduce

All code is in this repository. Participant names never leave the researcher's
machine: the outputs below are published under codes (P02–P11).

```
python -m venv .venv && .venv/Scripts/python -m pip install -r stats/requirements.txt
.venv/Scripts/python stats/analyze.py        # every test, sections A-M
.venv/Scripts/python stats/composite.py      # combined scores
.venv/Scripts/python stats/models.py         # scoring-model selection
.venv/Scripts/python stats/polar.py          # ECG, accelerometer, cardiac timing
.venv/Scripts/python stats/build_report.py   # interactive HTML report
.venv/Scripts/python stats/publish.py        # pseudonymised copy -> results/
.venv/Scripts/python stats/report_figures.py # the figures above
```

- **Full analysis write-up**, covering every test including those not summarised here: [results/findings.md](results/findings.md)
- **Every output table** (CSV/JSON): [results/stats/](results/stats/)
- **Interactive report**: [results/stats/report.html](results/stats/report.html) (download and open in a browser)
- **The harness and sensor pipeline**: [README.md](README.md)
