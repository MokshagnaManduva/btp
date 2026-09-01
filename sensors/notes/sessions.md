# Capture sessions

## Checklist

1. Moisten the electrodes, put the strap on. Close Polar Flow / Beat on the phone.
2. Get set up *first*: open `python ../app/run_study.py`, pick the participant
   and the warm-up, then leave it alone. The baseline is the 120 s before the
   first trial, so anything you do in that window lands in it.
3. `python record.py --subject <same id you picked in the launcher>`
4. Sit still for two minutes. Hands off the mouse, no talking, breathe
   normally. Get this wrong and the baseline absorbs the arousal you are
   measuring against: on 2026-08-27 it was taken during setup, read 92 bpm, and
   every run came out *calmer* than rest.
5. Back to the launcher: hit Launch and play. Answer "Submit this run?" after
   each run. Change the warm-up dropdown whenever the condition changes -- each
   run is stamped with whatever is selected when it starts. Press `m` in the
   recorder window to mark anything worth noting.
6. Quit FPSci through its menu, then press `q` in the recorder window.
7. `python correlate.py`, then add a line below.
8. Check `session.json`: `errors` empty, `effective_rates_hz.ecg` near 130.
9. Check `analysis/_index/runs.csv`: every run you meant to keep says
   `submitted = yes` and carries the right warm-up label.
10. Check `sessions_hr.csv`: `warmup` filled in on every row, and `dHR`
    positive -- negative means the baseline was not a resting one.

## Log

| Date (UTC) | Recording id | Subject | Duration | Runs | Warm-up | Notes |
|------------|--------------|---------|----------|------|---------|-------|
