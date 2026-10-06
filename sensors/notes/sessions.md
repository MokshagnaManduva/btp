# Capture sessions

## Checklist

1. Moisten the electrodes, put the strap on. Close Polar Flow / Beat on the phone.
2. Get set up *first*: open `python ../app/run_study.py`, pick the participant
   and the warm-up, then leave it alone. The resting baseline is the first two
   minutes the strap records, so anything you do in that window lands in it.
3. `python record.py --subject <same id you picked in the launcher>`
4. Sit still for two minutes. Hands off the mouse, no talking, breathe
   normally. Get this wrong and the baseline absorbs the arousal you are
   measuring against: on 2026-08-27 it was taken during setup, read 92 bpm, and
   every run came out *calmer* than rest.
5. **Breathing only.** Press `m` to close the resting window, then breathe at
   6 breaths per minute for five minutes: a 10 s cycle, 5 s in and 5 s out.
   Press `m` again when the five minutes are up, then launch straight away --
   the effect decays. The two markers are what make rest, breathing and play
   separable afterwards.
6. **Physical warmup only.** The target is 45-50% above this participant's own
   resting rate *today*, so you cannot work it out in advance: read the resting
   HR off the status line during the second minute, multiply by 1.45 and 1.50,
   and write the pair down before you press `m`. Then have them march. The status line prints
   `HR ### bpm` once a second -- watch it, and press `m` the moment it reaches
   the target. March on for five more minutes, press `m` at the end, then 90
   seconds sitting, `m` again, and launch. Four markers, and the second one is
   the only record of how long they took to get there, which is a number worth
   having.

   A resting baseline that is not actually resting now costs twice over: it
   skews the comparison *and* it sets the wrong target. Pranjal's 2026-09-13
   baseline read 107 bpm, which at this band puts the target above 155 -- a
   vigorous session for a reason that has nothing to do with the protocol. If
   the resting number looks wrong, settle them and re-take it rather than
   marching to a target built on it.
7. Back to the launcher: hit Launch and play. Answer "Submit this run?" after
   each run. Change the warm-up dropdown whenever the condition changes -- each
   run is stamped with whatever is selected when it starts. Press `m` in the
   recorder window to mark anything worth noting.
8. Quit FPSci through its menu, then press `q` in the recorder window.
9. `python correlate.py`, then add a line below. Add
   `--baseline-anchor recording-start` for any condition whose preparation sits
   between the rest and the first trial -- Breathing and Physical warmup both
   do. The default window ends at the first trial, which under those protocols
   is the intervention rather than rest: paced breathing puts RMSSD at its RSA
   maximum, and marching puts heart rate near its target. Either one anchored
   on the trial compares every run against the treatment.
10. Check `session.json`: `errors` empty, `effective_rates_hz.ecg` near 130.
11. Check `analysis/_index/runs.csv`: every run you meant to keep says
    `submitted = yes` and carries the right warm-up label.
12. Check `summary.json`: `baseline.start_utc` is the head of the recording
    whenever you passed `recording-start`, and `baseline.anchor` records which
    window was used.
13. Check `sessions_hr.csv`: `warmup` filled in on every row. On Control and
    Aim warmup `dHR` should be positive; negative means the baseline was not a
    resting one. On Physical warmup expect it positive and large, and on
    Breathing expect it near zero -- the sign only diagnoses a bad baseline in
    the conditions that do not deliberately move heart rate.

## Log

| Date (UTC) | Recording id | Subject | Duration | Runs | Warm-up | Notes |
|------------|--------------|---------|----------|------|---------|-------|
