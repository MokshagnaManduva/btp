# stats

The analysis of the collected study: does pre-game preparation change aim, and
is the change separable from practice?

```
python -m venv .venv && .venv/Scripts/python -m pip install -r stats/requirements.txt
.venv/Scripts/python stats/analyze.py         # all tests -> stats/out/*.csv, results.json
.venv/Scripts/python stats/build_report.py    # -> stats/out/report.html
.venv/Scripts/python stats/publish.py         # -> results/, names replaced by codes
```

It reads `analysis/`, `study/` and `sensors/data/` and writes only to
`stats/out/`, which is disposable like every other derived tree. `stats/out/`
keys people by name, so it is not committed; `publish.py` copies it to
`results/` with every name and folder slug replaced by the participant code
from `analysis/_index/participants.csv`, and refuses to finish if any name
survives. `results/` is what the repository carries.

| file | what |
|------|------|
| `load.py` | one row per participant x condition x scenario; physiology recomputed from raw RR |
| `analyze.py` | every test, in sections A-L (see below) |
| `helpers.py` | shared tests: paired summary, JZS Bayes factor, ICC, mixed models |
| `scores.py` | the per-game combined-score definitions (edit weights here) |
| `composite.py` | combined score per game, % change vs own Control, three weightings |
| `models.py` | 6-9 candidate scoring models per game (incl. Fitts throughput), chosen on ICC alone, then tested |
| `polar.py` | raw ECG (own R-peak detection), accelerometer, contact quality; shots and aim in cardiac time |
| `hit_placement.py` | where inside the target each gridshot/microadjust hit landed |
| `rank_analysis.py` | Valorant rank vs the study's measures (between people, Spearman) |
| `deck_models.py` | five simple models and chart series for the evaluation deck |
| `build_report.py` + `report_template.html` | the results page |
| `publish.py` | pseudonymised copy of the outputs into `results/` |
| `report_figures.py` | the figures in `REPORT.md`, drawn from `results/` only |
| `build_pdf_report.py` | the full report, `BTP_Final_Report.pdf`, from `results/` only |

Run order: `analyze.py`, `composite.py`, `models.py`, `polar.py`,
`hit_placement.py`, `rank_analysis.py`, `deck_models.py`, `build_report.py`,
`publish.py`, `report_figures.py`, `build_pdf_report.py`.

## What `analyze.py` does

- **A. Manipulation check.** Rest = first 120 s of every recording, one rule for
  all sittings. Breathing: RR-spectrum peak and SDNN/RMSSD, rest -> paced block.
  Physical: time to 1.45x rest, peak HR, HR in play. Play HR vs Control.
- **B. Primary.** Accuracy, each condition vs own Control, per scenario: paired t,
  Wilcoxon, bootstrap CI, dz, JZS Bayes factor, Holm over the 12. Omnibus:
  Friedman (complete cases) and mixed-model LRT.
- **C. Everything else.** All metrics x all condition pairs, BH-FDR (402 tests).
- **D. Hypotheses.** Original (slide 6) and revised (slide 11) "predicted best"
  counts against a simulated practice-only null, all and held-out (non-pilot)
  participants; the speed-vs-precision interaction per condition.
- **E. Practice.** Session-only vs condition models (AIC, LRT), VIFs, the AB/BA
  crossover in sessions 2-3, learning curves.
- **F. Motor signature.** The pilot's slide 9/11 claims, on held-out participants.
- **G. Speed-accuracy trade-off.**
- **H. Physiology-performance coupling.** Within/between split, inverted-U test.
- **I. Measurement.** ICC across sittings, task correlation, variance shares.
- **J. Power.** n for 80% power at each observed dz; minimum detectable dz.
- **K. Who benefits.** Control level vs gain (regression to the mean).
- **L. Warm-up decrement.** Early- vs late-run accuracy inside each run.

## Two things the design forces on every result

Control was always session 1 and Physical always session 4, so a main effect of
condition cannot be told apart from practice (VIF 21). Only P07 and P08
broke the fixed order. Tests that compare tasks within a sitting (section D's
interaction) are the ones practice cannot fake.

`sensors/correlate.py` was run with the pre-trial baseline on Aim warmup
sittings, where that window is the aim routine. `load.py` ignores the stored
deltas and recomputes from raw RR for that reason.
