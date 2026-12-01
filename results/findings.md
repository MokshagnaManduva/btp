# Preparation effects on FPS aim: analysis summary

Record of the full analysis of the warm-up study, done on 2026-11-28 after data
collection paused at 39 sittings. It covers every analysis, its result, and how
to present the findings. Every number here comes from the scripts in `stats/`
and can be regenerated (see the last section).

Interactive report page: [report.html](report.html)
(covers sections 1-9; the later sections are in this document and in `stats/out/`).

---

## 1. The question and the hypotheses

From the review slides (`study/BTP_Review_Sem_v2.pptx`):

- **Question:** does pre-game preparation measurably change aiming performance,
  with each participant as their own control?
- **Conditions:** Control (sit quietly), Aim warmup (short aim routine),
  Breathing (5 min at 6 breaths/min), Physical warmup (march to 45-50% above
  resting HR, hold 5 min, 90 s seated rest).
- **Tasks:** gridshot (speed/throughput), flicks (ballistic snap), microadjust
  (fine precision), tracking (smooth pursuit).
- **Original hypothesis (slide 6), arousal-task match:** raised arousal favours
  speed tasks, so Physical is best for gridshot and flicks. Lowered arousal and
  higher vagal tone favour precision, so Breathing is best for microadjust and tracking.
- **Revised prediction after the pilot (slide 11):** Physical for gridshot and
  flicks, Aim warmup for microadjust and tracking.
- **Predictions stated during this analysis:** Breathing helps microadjust;
  Physical helps gridshot and tracking.

## 2. The data

| | |
|---|---|
| Participants | 10 (P02 and P03 are the pilot; 8 held-out) |
| Sittings | 39 (9 people did all 4 conditions; P09 has no Physical) |
| Runs analysed | 156 (one per participant x condition x task) |
| Heart rate | Polar H10 through every sitting: HR, RR, 130 Hz ECG, 50 Hz accelerometer |

**Order of sittings.** This is the most important fact about the design:

| Session | 1 | 2 | 3 | 4 |
|---|---|---|---|---|
| 7 participants | Control | Aim | Breathing | Physical |
| P07, P08 | Control | Breathing | Aim | Physical |
| P09 | Control | Aim | Breathing | - |

The task order inside every sitting was also fixed: gridshot, flicks,
microadjust, tracking.

**Exclusions and choices:**
- P02's Control gridshot had two submitted runs. The 04:39 run was outside any
  heart-rate recording, so it was dropped for the 05:03 run inside the sitting.
- Runs answered "No" (5) and unanswered runs (2) stay excluded, as the harness routed them.
- Mokshagna's trial sittings were already excluded (commit e9277fb).

## 3. Data problems found, and what was done

1. **Inconsistent heart-rate baselines.** `correlate.py` was run with the
   pre-trial window on Control and Aim sittings and recording-start on Breathing
   and Physical. Under Aim warmup, the pre-trial window falls inside the aim
   routine, so stored HR deltas for those sittings compare play against the
   warm-up rather than rest. **Fix:** all physiology was recomputed from raw RR
   with one rule: rest = the first 120 s of every recording.
2. **Non-resting "rest" readings on Physical days:** P04 104, P08 98,
   P06 95 bpm. These also pushed marching targets to 138-150 bpm. A second
   delta against each person's typical (median) rest is reported alongside.
3. **P09's Control sitting reads about 52 bpm**, against about 83 in his other
   sittings. Checked against the raw ECG (57 R-peaks/min): it is genuine and kept.
4. **Flicks shot data:** `trial_index` is always 0 and `t_rel_s` restarts every
   trial. Trial boundaries were recovered from the clock resets.
5. **The strap's per-beat timestamps** (`t_cumulative_unix`) are reconstructed
   and sit about ±100 ms from the true R-peaks. RR intervals are fine; for
   heartbeat *timing*, R-peaks were detected directly from the ECG.
6. **P02's Aim sitting has a 397 ms clock-fit residual** (all others 2-12 ms).
   Its HR averages are fine; it is excluded from heartbeat-timing tests only.

## 4. Manipulation check: the preparations worked

- **Breathing.** The RR spectrum peak during paced breathing was 0.078-0.109 Hz
  (the 6/min target) in **10 of 10** sittings. SDNN rose from 65 to 107 ms
  (+42 ms, 95% CI 21-63, p = .001, 10 of 10 up). RMSSD rose in 9 of 10 (p = .036).
  P02's numbers reproduce the pilot slide (42.6 -> 98.9 ms vs 42.5 -> 98.9).
- **Physical.** All 9 reached 1.45x rest, in a median 61 s (36-297 s), peaking
  54-94% above rest. During play, HR was +7.6 bpm above that sitting's rest
  (Control +1.7, Aim −0.2, Breathing −2.4); against Control, +5.8 bpm
  (95% CI 2.4-9.1, p = .004). Against typical rest, +13.3 bpm.
- **The arousal lasted** the whole sitting: HR above typical rest was 14.5 bpm in
  the first task and still 11.1 bpm in the fourth.
- Aim warmup and Breathing did not raise HR during play.

## 5. Accuracy against each person's own Control (points)

| Task | Aim | Breathing | Physical |
|---|---|---|---|
| gridshot | +1.5 (p = .58) | +5.3 (p = .024) | +6.9 (p = .009) |
| flicks | +2.9 (p = .26) | +5.5 (p = .035) | +8.6 (p = .023) |
| microadjust | +3.3 (p = .14) | +4.0 (p = .010) | **+6.2 (p = .003, Holm .040)** |
| tracking | +3.8 (p = .12) | +2.2 (p = .27) | +5.1 (p = .028) |

- Physical effect sizes dz = 0.9-1.4. Only Physical on microadjust survives
  Holm correction across the 12 tests.
- **Omnibus:** conditions differ on gridshot, flicks and microadjust accuracy
  (mixed-model LRT p ≤ .002; tracking p = .04).
- **Multiple comparisons:** across 402 pairwise tests (17 metrics x 4 tasks x 6
  condition pairs), 45 reach p < .05 where about 20 would by chance. **None
  survives FDR correction.**

## 6. The central problem: condition order is practice

- Control was always session 1 and Physical always session 4. Variance
  inflation factors: Physical 21, session number 15.
- **Accuracy rises at every session, in every task**, about 2 points per session.
  Pooled, 0.37 SD per session (p < .001). Session 1 sits 0.6 SD below the mean and
  session 4 0.6 SD above it.
- Mean accuracy by session:

| Task | S1 | S2 | S3 | S4 |
|---|---|---|---|---|
| gridshot | 88.2 | 90.5 | 92.8 | 95.4 |
| flicks | 84.5 | 88.3 | 89.0 | 94.6 |
| microadjust | 86.4 | 89.0 | 91.0 | 92.8 |
| tracking | 26.5 | 28.8 | 30.1 | 31.0 |

- **Model comparison (Akaike weights):** the session-only model beats the
  condition model in every task (gridshot 0.60 vs 0.29, flicks 0.54 vs 0.32,
  microadjust 0.89 vs 0.06, tracking 0.66 vs 0.11). Adding condition on top of
  session never helps (p = .31-.94).
- After adjusting for session, the condition effects have standard errors of
  3-8 points and none differs from zero. The design cannot decide between
  "preparation" and "practice"; it can only say practice is enough to explain the rise.

## 7. Hypothesis tests against a fair null

The pilot counted how often the predicted condition was best, with 1 in 4 as
chance. With a practice trend that null is wrong. A practice-only world was
simulated (each person's level plus the fitted session slope, no condition
effects): Physical then comes out "best" 49-60% of the time and Control 3-8%.

| Prediction | Observed | Expected from practice | p | Held-out (8 new) |
|---|---|---|---|---|
| Physical best, gridshot | 6/9 | 4.9 | .35 | 4/7 vs 3.8, p = .60 |
| Physical best, flicks | 6/9 | 5.2 | .42 | 5/7 vs 4.0, p = .37 |
| Breathing best, precision tasks | **0/18** | 4.4 | **.007 (lower tail)** | 0/14, p = .02 |
| Aim best, precision tasks | 7/18 | 2.9 | .017 | 4/14 vs 2.2, p = .17 |

**The interaction test.** Comparing a condition's gain on speed tasks with its
gain on precision tasks cancels the session effect, because each person played
all four tasks in every sitting. It's the test the arousal-task account actually
makes. It comes out flat:

- Physical minus Breathing, speed vs precision: 0.01 SD (95% CI −0.46 to 0.47),
  p = .98, **BF10 = 0.32** (moderate evidence for no interaction).
- No condition shows a task-specific gain (all BF10 0.38-0.55).
- Physical was best on 12/18 speed-task comparisons and 9/18 precision ones (p = .50).
- Learning rates per task (SD/session): gridshot 0.44, flicks 0.42, microadjust
  0.43, tracking 0.22. The click games learn at the same rate, so the contrast is practice-proof there.

**Verdicts:**

| Question | Verdict |
|---|---|
| Preparations produced their states | Supported |
| Preparation improves accuracy | Confounded with practice |
| Arousal-task match | Not supported |
| Breathing best for precision | Contradicted |
| Aim best for precision (revised) | Suggestive, not confirmed in held-out data |
| Physical best for speed (revised) | Not distinguishable from practice |

## 8. Mechanism checks

- **Pilot motor signature** (slide 9: slower, smoother mouse under Physical;
  slide 11: Breathing "calms the hand"). **None of the 8 claims replicates** in
  the held-out participants. Gridshot peak velocity under Physical went *up*
  (+173 °/s). Flicks first-hit time was faster under Physical across everyone
  (p = .027) but not in the held-out group (p = .13).
- **Warm-up decrement inside the run** (slide 11, refs 7-8). No reliable
  early-run dip: gridshot +1.6 points (p = .22), none on flicks or microadjust,
  and tracking gets slightly worse across the run. Aim warmup's gridshot dip
  (+0.3) vs Control's (+1.8) is not significant (p = .66).
- **Heart rate vs accuracy, ignoring conditions.** No within-person link in any
  task (HR p = .44-.96; RMSSD p = .39-.71). No inverted U (the only near-significant
  curve, tracking p = .05, bends the wrong way). Resting RMSSD doesn't predict
  skill between people (ρ −0.09 to 0.30, all p > .4).
- **Speed-accuracy trade-off.** Within a person, more accurate runs had lower fire
  rates (r = −0.37 gridshot, −0.71 flicks), so part of an accuracy gain can be
  more careful shooting. Kills/s also rose under every preparation.

## 9. Measurement quality and individuals

- **Reliability across a person's four sittings (ICC 3,1):** accuracy is weak on
  gridshot (0.20) and flicks (0.18), better on microadjust (0.43), and best on
  tracking (0.72). Kills/s: gridshot 0.53, flicks 0.67.
- **Do the tasks measure different skills?** Between people, gridshot and
  microadjust correlate ρ = 0.87, so they largely measure the same skill.
  Tracking stands apart (ρ = −0.04 with flicks).
- **Who gained most:** people with the lowest Control scores (r = −0.86 gridshot,
  −0.94 flicks). Regression to the mean and the ceiling produce this on their own,
  so it isn't evidence that weaker players benefit more.
- **Power:** with 9 people a paired test detects only dz ≥ 1.07 at 80% power
  (20 people: 0.66; 30: 0.53). Realistic preparation effects (dz 0.3-0.5) need
  roughly 35-90 participants in a counterbalanced design.

## 10. How the comparisons work (within-person)

Every condition comparison is within the person: each person's score under a
condition minus their own Control, then a test on that set of changes. Example,
microadjust, Physical vs Control:

| Person | Control | Physical | Change |
|---|---|---|---|
| P07 | 86.6 | 100.0 | +13.4 |
| P05 | 86.9 | 94.3 | +7.5 |
| P08 | 83.5 | 89.2 | +5.7 |
| P10 | 78.5 | 91.1 | +12.6 |
| P04 | 88.2 | 91.9 | +3.7 |
| P03 | 85.7 | 90.7 | +5.0 |
| P02 | 85.1 | 91.7 | +6.6 |
| P06 | 93.1 | 92.8 | −0.4 |
| P11 | 91.3 | 93.1 | +1.9 |

Mean +6.2 (SD 4.5), paired t p = .003, 8 of 9 improved. Skill differences
between people drop out. Change over time within a person does not: every
Physical change above also contains three sessions of practice.

Mixed models, the speed-vs-precision test and the physiology checks are also
within-person. Resting RMSSD vs skill, task correlations and reliability are
between-person by nature.

## 11. Percent change, assuming Control is stable

Framing requested: treat Control as stable, so condition minus own Control is
the preparation effect, and chance for "best condition" is 1 in 4. Percent change
= (condition − Control) / Control x 100, per person.

**Each person's mean % accuracy change across the four tasks:**

| Preparation | Mean | 95% CI | Improved | p | BF10 |
|---|---|---|---|---|---|
| Physical | **+12.6%** | 6.8 to 18.5 | 8/9 | .001 | 37 |
| Breathing | +7.5% | 2.4 to 12.7 | 7/10 | .009 | 6.5 |
| Aim | +7.2% | 0.2 to 14.1 | 7/10 | .044 | 1.9 |

**Per task (% accuracy change):**

| Task | Aim | Breathing | Physical |
|---|---|---|---|
| gridshot | +2.2% (.51) | +6.4% (.026) | +8.2% (.010) |
| flicks | +4.1% (.18) | +7.3% (.030) | +10.9% (.023) |
| microadjust | +3.9% (.13) | +4.7% (.011) | +7.4% (.004, Holm .046) |
| tracking | +18.6% (.045) | +11.8% (.13) | +24.1% (.012) |

- Kills/s rose 7-13% under all three preparations on gridshot and flicks (p ≤ .024).
  Angular error didn't change anywhere.
- Between preparations: on gridshot, Physical and Breathing beat Aim; on flicks,
  Physical beats Aim and Breathing. No differences on microadjust or tracking.
- Under the 1-in-4 null: Physical best on gridshot 6/9 and flicks 6/9 (p = .01
  each). Aim on precision not supported (3/9, 4/9). Breathing on precision 0/18.
- The interaction is still null in % terms (Physical's precision gain +15.7% vs
  speed +9.6%, p = .20).
- Caveat: tracking percentages are inflated by its low base (about 29% on target).

## 12. Combined score per game

A combined score that rewards speed and accuracy together (high accuracy with
few kills must score low). Each is a weighted geometric mean of ratio-scale
metrics, with lower-is-better metrics inverted, so the % change in the score is
roughly the weighted sum of the components' % changes.

| Game | What it tests | Components (weight) |
|---|---|---|
| gridshot | speed / throughput | kills/s .50, accuracy .35, precision .15 |
| flicks | ballistic snap | fast first hit .40, accuracy .40, precision .20 |
| microadjust | fine precision | accuracy .40, precision .30, kills/s .30 |
| tracking | smooth pursuit | time on target .50, closeness .30, smoothness .20 |

**Results (designed weights), % change vs own Control:**

| Game | Aim | Breathing | Physical |
|---|---|---|---|
| gridshot | +7.0% (.025) | +6.4% (.011) | **+8.0% (.002, Holm .025)**, 9/9 |
| flicks | +3.0% (.030) | +3.9% (.012) | **+7.1% (.003, Holm .035)** |
| microadjust | +3.7% (.040) | +2.9% (.07) | +4.3% (.041) |
| tracking | +18.5% (.050) | +15.0% (.046) | +16.7% (.034) |

- Overall: Aim +8.1%, Breathing +7.0%, Physical +9.0%. Close, because the aim
  routine mostly made people faster (gridshot kills/s +13%).
- Inside each game the three preparations don't differ (Friedman p = .06-.90);
  the only pairwise win is Physical over Aim on flicks (p = .025).
- Breathing helps microadjust *less* than it helps the other games (p = .012),
  the opposite of the prediction.
- Physical is top on gridshot, flicks and microadjust under designed, equal and
  data-derived weights.

## 13. Scoring-model comparison and the chosen models

31 candidate models (6-9 per game): accuracy, kills/s, game-style (kills/s x
accuracy; flicks: accuracy / time to first hit), designed-weight, equal-weight,
data-weighted (PCA), z-composite, Fitts' throughput (ISO 9241-9, bits/s, misses
included via effective width), plus time on target and closeness for tracking.

**Selection rule, fixed before looking at condition results:** highest
consistency across a person's sittings (ICC 3,1), ICC 2,1 breaking near-ties.
Only speed-and-accuracy models were eligible on the click games.

| Game | Chosen | ICC | Runner-up | Accuracy alone |
|---|---|---|---|---|
| gridshot | game-style | 0.51 | PCA 0.49 | 0.20 |
| flicks | Fitts' throughput | 0.47 | game-style 0.47 (tie) | 0.18 |
| microadjust | data-weighted (PCA) | 0.51 | game-style 0.50 | 0.43 |
| tracking | time on target | 0.75 | accuracy 0.72 | 0.72 |

**Results with the chosen models (% change vs Control):**

| Game | Aim | Breathing | Physical | Preparations differ? |
|---|---|---|---|---|
| gridshot | +16.5% (.028) | +15.9% (.011) | **+20.2% (.001, Holm .009, BF 55)**, 9/9 | No (.72) |
| flicks | +7.9% (.31) | +5.6% (.45) | **+23.6% (.026)**, 8/9 | Physical > Breathing (+17.6%, .013) |
| microadjust | +5.3% (.024) | +4.7% (.015) | +7.4% (.008) | No (.64) |
| tracking | +20.6% (.020) | +13.6% (.10) | **+25.7% (.009)** | No (.37) |

- Robustness: Physical gives the largest gain in **19 of 24** model x game
  combinations. Nearly every model shows every preparation as positive.
- Exception: Fitts' throughput on gridshot. Aim improved movement efficiency
  (+7.2%, p = .027) while Physical didn't (−1.8%). Physical gained by hitting more,
  not by moving more efficiently.
- Your predictions under the chosen models: Physical-gridshot gives the strongest
  result in the study but isn't significantly ahead of the others. Physical-flicks
  is supported (best for 7/9, beats Breathing). Physical-tracking has the largest
  gain but isn't ahead of Aim. Breathing-microadjust is not supported (smallest gain).
  No preparation is specific to one game; the only specific pattern is that
  Physical helps microadjust *less* than other games (p = .017).

## 14. The other Polar H10 streams

**Data quality.** Electrode contact 99.8-100% in all 39 sittings, ECG
129.8-130.1 Hz, accelerometer 50.3-50.5 Hz, no recorder errors. ECG beat count
matches the strap's (median ratio 1.00). Clock fit median 2.3 ms, except P02's Aim sitting (397 ms).

**Heartbeat timing and hitting** (10,032 shots, R-peaks detected from ECG):

| Part of the heartbeat | Hit rate |
|---|---|
| 1st quarter (just after the beat) | 91.3% |
| 2nd quarter | 90.8% |
| 3rd quarter | 90.3% |
| 4th quarter | 89.1% |

- Shots within 300 ms after a beat hit 1.7 points more often (8/10 people,
  p = .008); flicks +3.3 points (p = .015).
- Nobody times clicks to the heartbeat (shots evenly spread across the cycle in all 10).
- The crosshair moves about 4-5% faster in the second half of each heartbeat (p = .04 overall).
- Physical warmup doesn't change the effect (p = .71).
- This carries slide reference [5] (cardiac cycle and biathlon shooting) over to
  mouse aiming. **Exploratory:** small effect, several tests, needs replication.

**Accelerometer:**
- Players whose torso moves more while playing score lower on flicks
  (ρ = −0.76, p = .011), with a trend on gridshot (ρ = −0.59, p = .07). Between
  people only, so it reads as technique or skill, not a state.
- Everyone sits stiller (p = .028) and leans forward about 11-17° when playing.
- Preparations don't change torso movement at rest or in play.
- Marching effort varied six-fold (157-978 mg), because the protocol fixes the HR
  target, not the effort. Effort vs HR rise not significant (p = .14).
- Breathing rate from chest motion recovered the paced 6/min in 7/10 Breathing
  sittings but doesn't agree with the RR method at rest (ρ = 0.12), so it isn't
  used outside paced breathing.

## 15. Is it significant? (summary)

- **Clearly significant:** the physiology (Breathing HRV p = .001; Physical play HR p = .004).
- **Significant only if Control is assumed stable:** accuracy and combined-score
  gains over Control (best: Physical gridshot +20%, Holm p = .009; overall
  Physical +12.6% accuracy, p = .001).
- **Not significant once practice is accounted for:** any condition effect
  (p = .31-.94).
- **Hypotheses:** the arousal-task interaction is null (BF10 0.32). Breathing for
  precision is rejected. Aim for precision is suggestive only.
- **Heart rate predicting performance:** no.
- **New, exploratory:** heartbeat-timing effect on hits (p = .008); torso
  stillness vs flicks skill (p = .011).

## 16. What to present

**You can claim:**
1. The setup works: synchronised aim platform and chest strap, validated join, clean recordings.
2. The preparations produced their intended physiological states (strongest result).
3. Accuracy and combined scores improved over Control under every preparation,
   most under Physical warmup.
4. The arousal-task-match hypothesis was not supported: gains were general, not
   task-specific; Breathing never favoured precision tasks.
5. Arousal level did not predict aim performance.

**You cannot claim:**
- That preparation caused the improvement (fixed order = practice confound).
  Say it yourself, early.
- The pilot motor-signature findings (did not replicate).
- The revised Aim-for-precision prediction as confirmed.

**Suggested slide flow:** question and design; what was collected; manipulation
check; accuracy vs Control; the learning curve and the order confound; the
practice-proof interaction test; heart rate vs performance; strap extras
(heartbeat timing, stillness); next steps.

**One-line summary:**
> "The preparations reliably changed physiology, and performance improved over
> Control, most after physical warm-up. Because conditions ran in a fixed order,
> the improvement can't yet be separated from practice. The task-specific arousal
> hypothesis was not supported, and I have a concrete design fix."

**Have ready when asked:** tracking percentages are large because its base is
low; every "% vs Control" result assumes Control is stable across sessions.

## 17. Recommended next steps

1. **One extra Control sitting per person** (about 6 minutes each with the existing
   launcher). Control 1 -> Control 5 measures each person's practice gain directly,
   and Physical (session 4) vs Control 5 becomes a comparison in which practice
   works against Physical.
2. **Counterbalance new participants with a Williams Latin square** (4 orders;
   recruit in multiples of 4).
3. **One or two familiarisation sittings** before the conditions start;
   accuracy was still rising about 2 points per session at session 4.
4. **Pre-register one outcome per task, chosen for reliability:** game-style score
   for gridshot, Fitts' throughput or game-style for flicks, data-weighted score
   for microadjust, time on target for tracking.
5. **Tighten the baseline:** re-run `correlate.py --baseline-anchor recording-start`
   on the Aim sittings; re-take rest when it reads well above the person's usual
   rate; consider standardising marching effort, not only the HR target.

## 18. Files and how to rerun

All analysis code is in `stats/`. It reads `analysis/`, `study/` and
`sensors/data/` (and the FPSci databases read-only) and writes only to `stats/out/`.

```
python -m venv .venv
.venv/Scripts/python -m pip install -r stats/requirements.txt
.venv/Scripts/python stats/analyze.py        # sections A-M: everything in 2-11
.venv/Scripts/python stats/composite.py      # section 12
.venv/Scripts/python stats/models.py         # section 13
.venv/Scripts/python stats/polar.py          # section 14
.venv/Scripts/python stats/build_report.py   # the report page
```

| Output in `stats/out/` | Contents |
|---|---|
| `dataset_runs.csv`, `physiology_sittings.csv` | the tidy dataset and per-sitting physiology |
| `primary_accuracy_vs_control.csv`, `omnibus.csv`, `all_pairwise.csv` | sections 5-6 |
| `results.json` | every number in sections 2-11 |
| `pct_change_vs_control.csv`, `pct_change_per_person.csv` | section 11 |
| `composite_effects.csv`, `composite_pct_per_person.csv` | section 12 |
| `model_quality.csv`, `model_effects_all.csv`, `models.json` | section 13 |
| `polar_*.csv`, `polar.json` | section 14 |
| `report.html` | the report page |

Score weights live in `stats/scores.py`; change them there and rerun
`composite.py` and `models.py`.
