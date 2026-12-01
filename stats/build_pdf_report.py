"""The final study report as a PDF: BTP_Final_Report.pdf at the repository root.

    .venv/Scripts/python stats/report_figures.py
    .venv/Scripts/python stats/build_pdf_report.py

Built only from results/ (the pseudonymised outputs), so no participant name can
reach it. Numbers in the prose are the ones in results/findings.md; the figures
are drawn from the result tables by report_figures.py.
"""
import os

import matplotlib
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (CondPageBreak, Image, KeepTogether, ListFlowable, ListItem,
                                PageBreak, Paragraph, SimpleDocTemplate, Spacer,
                                Table, TableStyle)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG = os.path.join(ROOT, "results", "figures")
OUT = os.path.join(ROOT, "BTP_Final_Report.pdf")

TTF = os.path.join(matplotlib.get_data_path(), "fonts", "ttf")
pdfmetrics.registerFont(TTFont("Sans", os.path.join(TTF, "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("Sans-B", os.path.join(TTF, "DejaVuSans-Bold.ttf")))
pdfmetrics.registerFont(TTFont("Sans-I", os.path.join(TTF, "DejaVuSans-Oblique.ttf")))
pdfmetrics.registerFont(TTFont("Sans-BI", os.path.join(TTF, "DejaVuSans-BoldOblique.ttf")))
pdfmetrics.registerFontFamily("Sans", normal="Sans", bold="Sans-B",
                              italic="Sans-I", boldItalic="Sans-BI")

INK = colors.HexColor("#191919")
INK2 = colors.HexColor("#555555")
ACCENT = colors.HexColor("#1f4e79")
RULE = colors.HexColor("#d5dce4")
SHADE = colors.HexColor("#eef2f6")

BODY = ParagraphStyle("body", fontName="Sans", fontSize=9.3, leading=13.6,
                      textColor=INK, spaceAfter=5)
SMALL = ParagraphStyle("small", parent=BODY, fontSize=8, leading=10.5, textColor=INK2)
CELL = ParagraphStyle("cell", parent=BODY, fontSize=8.2, leading=10.6, spaceAfter=0)
CELLB = ParagraphStyle("cellb", parent=CELL, fontName="Sans-B")
H1 = ParagraphStyle("h1", fontName="Sans-B", fontSize=14, leading=18,
                    textColor=ACCENT, spaceBefore=12, spaceAfter=6)
H2 = ParagraphStyle("h2", fontName="Sans-B", fontSize=10.8, leading=14,
                    textColor=INK, spaceBefore=9, spaceAfter=4)
CAP = ParagraphStyle("cap", parent=SMALL, spaceBefore=2, spaceAfter=10)
TITLE = ParagraphStyle("title", fontName="Sans-B", fontSize=21, leading=26,
                       textColor=INK, alignment=TA_CENTER, spaceAfter=8)
SUB = ParagraphStyle("sub", fontName="Sans", fontSize=11.5, leading=15,
                     textColor=INK2, alignment=TA_CENTER, spaceAfter=4)
META = ParagraphStyle("meta", parent=SUB, fontSize=9.5, leading=13)
BOX = ParagraphStyle("box", parent=BODY, fontSize=9, leading=13)

story = []
fig_no = [0]
tab_no = [0]


def p(text, style=BODY):
    story.append(Paragraph(text, style))


def h1(text):
    story.append(CondPageBreak(70 * mm))   # never strand a heading at a page foot
    story.append(Paragraph(text, H1))


def h2(text, need=55):
    story.append(CondPageBreak(need * mm))   # need: room for what must follow
    story.append(Paragraph(text, H2))


def bullets(items, style=BODY):
    story.append(ListFlowable(
        [ListItem(Paragraph(t, style), leftIndent=12, value="•") for t in items],
        bulletType="bullet", start="•", leftIndent=12, bulletFontSize=8,
        spaceAfter=4))


def table(rows, widths, caption=None, bold_first_col=False):
    data = []
    for i, r in enumerate(rows):
        data.append([Paragraph(str(c), CELLB if i == 0 or (bold_first_col and j == 0)
                               else CELL) for j, c in enumerate(r)])
    t = Table(data, colWidths=[w * mm for w in widths], repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), SHADE),
        ("LINEBELOW", (0, 0), (-1, 0), 0.8, ACCENT),
        ("LINEBELOW", (0, 1), (-1, -1), 0.4, RULE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    parts = []
    if caption:
        tab_no[0] += 1
        parts.append(Paragraph("<b>Table %d.</b> %s" % (tab_no[0], caption), CAP))
    parts.append(t)
    parts.append(Spacer(1, 8))
    story.append(KeepTogether(parts))


def figure(name, width_mm, caption):
    path = os.path.join(FIG, name)
    from reportlab.lib.utils import ImageReader
    iw, ih = ImageReader(path).getSize()
    w = width_mm * mm
    fig_no[0] += 1
    story.append(KeepTogether([
        Spacer(1, 4),
        Image(path, width=w, height=w * ih / iw),
        Paragraph("<b>Figure %d.</b> %s" % (fig_no[0], caption), CAP),
    ]))


def callout(text):
    t = Table([[Paragraph(text, BOX)]], colWidths=[170 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), SHADE),
        ("LINEBEFORE", (0, 0), (0, -1), 2.5, ACCENT),
        ("LEFTPADDING", (0, 0), (-1, -1), 9), ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    story.append(t)
    story.append(Spacer(1, 8))


# =========================================================================== cover
story.append(Spacer(1, 38 * mm))
p("Preparation Effects on FPS Aiming Performance", TITLE)
p("A within-subject study with synchronised aim tracking and a wearable ECG chest strap", SUB)
story.append(Spacer(1, 10 * mm))
p("Final results report", META)
p("M. Mokshagna", META)
p("Principal investigator: Dr. Anish Chand Turlapaty", META)
p("Biosignal Analysis Group, Indian Institute of Information Technology, Sri City", META)
p("December 2026", META)
story.append(Spacer(1, 14 * mm))

callout(
    "<b>At a glance.</b> 10 participants, 39 sittings, 156 analysed runs, 10,032 "
    "shots in cardiac time. Four preparations: Control, Aim warm-up, paced "
    "Breathing and Physical warm-up. Four aim tasks. A Polar H10 recorded HR, RR, "
    "130 Hz ECG and a 50 Hz accelerometer through every sitting, time-joined to "
    "every shot and every frame of mouse movement.")

p("<b>Abstract.</b> Ten FPS players each completed four sittings on separate days. "
  "Each sitting began with one preparation, followed by four aim tasks modelled on "
  "Aim Labs scenarios. All four preparations produced their intended physiological "
  "states. Paced breathing raised heart-rate variability in every sitting "
  "(SDNN 65 → 107 ms, p = .001). Physical warm-up kept heart rate 5.8 bpm above "
  "Control throughout play (p = .004). Aim performance rose above each person's own "
  "Control under every preparation, most under Physical warm-up "
  "(gridshot +20%, Holm p = .009, BF<sub>10</sub> = 55, 9 of 9 participants). "
  "However, conditions ran in a nearly fixed order, Control first and Physical "
  "last. Accuracy also rose by about 2 points per session from practice, and a "
  "practice-only model explains the data better than a preparation model in all "
  "four tasks. The study's working hypothesis, arousal–task match, says arousal "
  "favours speed tasks and calm favours precision tasks. It was tested with a "
  "within-sitting contrast that practice cannot produce, and was not supported "
  "(BF<sub>10</sub> = 0.32). Heart rate did not predict aim performance. "
  "Two exploratory signals came from the raw sensor streams. Shots fired early in "
  "the cardiac cycle hit more often (p = .008). Players with less torso movement "
  "had higher flick throughput (ρ = −0.76, p = .011). The design fix "
  "is concrete: a fifth Control sitting and counterbalanced orders.")
story.append(PageBreak())

# =========================================================================== contents
h1("Contents")
for line in ["1. Introduction and hypotheses", "2. Methods",
             "3. Data quality, exclusions and corrections",
             "4. Results: manipulation check",
             "5. Results: performance against Control",
             "6. Results: practice and the order confound",
             "7. Results: hypothesis tests",
             "8. Results: mechanism checks and measurement quality",
             "9. Results: the raw sensor streams",
             "10. Discussion", "11. Limitations", "12. Recommended next steps",
             "13. Reproducibility, data and ethics"]:
    p(line)

callout(
    "<b>Key findings</b><br/>"
    "1. The preparations reliably produced their target body states (strongest result).<br/>"
    "2. Performance improved over Control under every preparation, most after Physical warm-up.<br/>"
    "3. Because order was fixed, that improvement cannot yet be separated from practice.<br/>"
    "4. The arousal–task-match hypothesis was not supported; Breathing never favoured precision.<br/>"
    "5. Heart rate and HRV did not predict aim performance, within or between people.<br/>"
    "6. Exploratory: cardiac-cycle timing of shots and torso stillness both relate to hitting.")
story.append(PageBreak())

# =========================================================================== 1
h1("1. Introduction and hypotheses")
p("Players warm up before competitive play in very different ways: aim routines, "
  "breathing exercises, light physical activity, or nothing at all. Whether any of "
  "these measurably changes aiming performance is largely untested. The question "
  "here is whether pre-game preparation changes aim, with each participant serving "
  "as their own control. A second question is whether a consumer-grade ECG chest "
  "strap can see the physiological state each preparation produces.")
p("The working hypothesis was <b>arousal–task match</b>. Raised arousal "
  "(Physical warm-up) should help speed and throughput tasks (gridshot, flicks). "
  "Lowered arousal and higher vagal tone (paced Breathing) should help fine "
  "precision tasks (microadjust, tracking). After a two-person pilot, the "
  "prediction was revised: Physical for the speed tasks, Aim warm-up for the "
  "precision tasks. Both versions are tested below, in the full sample and in the "
  "eight participants who were not part of the pilot.")

# =========================================================================== 2
h1("2. Methods")
h2("2.1 Participants and design")
p("Ten participants (codes P02–P11; P02 and P03 formed the pilot) took part. "
  "Nine completed all four conditions; P09 has no Physical sitting. Each condition "
  "was a separate sitting on a separate day. Every sitting contained one run of "
  "each of the four tasks, always in the order gridshot, flicks, microadjust, "
  "tracking. That gives 156 runs, one per participant × condition × task.")
table([["Session", "1", "2", "3", "4"],
       ["7 participants", "Control", "Aim", "Breathing", "Physical"],
       ["P07, P08", "Control", "Breathing", "Aim", "Physical"],
       ["P09", "Control", "Aim", "Breathing", "—"]],
      [40, 32, 32, 32, 32], "Order of sittings. This is the most important fact about "
      "the design: condition is almost entirely determined by session number.",
      bold_first_col=True)

h2("2.2 Preparations")
table([["Condition", "Protocol"],
       ["Control", "Sit quietly for the preparation period."],
       ["Aim warm-up", "A short aim routine in the same platform before the measured tasks."],
       ["Breathing", "Five minutes paced at 6 breaths/min (0.1 Hz; 5 s in, 5 s out), "
                     "then straight into play."],
       ["Physical warm-up", "March on the spot until heart rate reaches 1.45× that "
                            "day's resting rate, hold for 5 minutes, then 90 s seated rest."]],
      [38, 132], "The four preparations.", bold_first_col=True)
p("Every recording began with two minutes of quiet seated rest. That window is the "
  "resting baseline for every sitting. Markers pressed during the session separate "
  "rest, preparation and play.")

h2("2.3 Tasks")
table([["Task", "Modelled on", "What it tests", "Format"],
       ["gridshot", "Gridshot Ultimate", "speed / throughput", "3 static respawning targets, 60 s"],
       ["flicks", "Spidershot", "ballistic snap", "target pairs across the screen, 3 s shot clock"],
       ["microadjust", "Microshot", "fine precision", "3 small static targets, 60 s"],
       ["tracking", "Spheretrack", "smooth pursuit", "one moving target, hold-to-beam, 60 s"]],
      [26, 32, 34, 78], "Aim tasks, implemented in FPSci (NVIDIA's open aim-research platform).")

h2("2.4 Apparatus and data pipeline")
p("Two independent recorders never communicate during a session. FPSci logs every "
  "frame of mouse input, every shot and every target position. A custom BLE recorder "
  "logs the Polar H10 streams: heart rate, RR intervals, raw ECG at 130 Hz and a "
  "3-axis accelerometer at 50 Hz. Both stamp every row in UTC in the same format, "
  "so joining them is a pure time comparison, with no sync markers and no shared "
  "clock. The strap-to-PC clock is fitted per recording; the median residual was "
  "2.3 ms. A single aim-metric engine derives performance for both the exporter "
  "and the heart-rate join, so no number is computed twice. The harness has "
  "automated test suites that generate synthetic sessions and check the join end "
  "to end.")

h2("2.5 Signal processing")
bullets([
    "<b>HRV.</b> RR intervals were artefact-filtered, then time-domain SDNN and RMSSD "
    "were computed per segment (rest, preparation, play, each task).",
    "<b>Respiration.</b> The RR series was resampled at 4 Hz. Respiratory frequency "
    "is the Welch-spectrum peak in the 0.05–0.40 Hz band.",
    "<b>R-peaks.</b> Detected directly in the 130 Hz ECG, because the strap's own "
    "per-beat timestamps are reconstructed and sit about ±100 ms from the true "
    "peaks. The ECG beat count matched the strap's count (median ratio 1.00).",
    "<b>Accelerometer.</b> Torso movement (mg) at rest, in preparation and in play; "
    "posture (tilt); marching cadence and intensity; breathing rate from chest motion.",
    "<b>Mouse trace.</b> Per-frame angular velocity, submovements, overshoots, path "
    "efficiency and jitter. Fitts' throughput (ISO 9241-9, effective width, misses "
    "included).",
])
p("All physiology was recomputed from raw RR under one rule: rest = the first "
  "120 s of each recording. The earlier on-line pipeline had used different "
  "baseline windows in different conditions (Section 3).")

h2("2.6 Outcome measures and score selection")
p("Raw accuracy is a poor outcome on the click tasks: a player can raise accuracy "
  "simply by shooting more slowly. Within a person, more accurate runs had lower "
  "fire rates (r = −0.37 gridshot, −0.71 flicks). So 31 candidate scores "
  "(6–9 per task) were built. They included accuracy, kills/s, a game-style "
  "score (kills/s × accuracy), designed- and equal-weight composites, a "
  "data-weighted (PCA) composite, a z-composite and Fitts' throughput. One score "
  "per task was chosen by a rule fixed <i>before</i> looking at condition effects: "
  "the highest consistency across a person's sittings (ICC 3,1), with ICC 2,1 "
  "breaking near-ties. On the click tasks only scores that combine speed and "
  "accuracy were eligible.")
table([["Task", "Chosen score", "ICC", "Runner-up", "Accuracy alone"],
       ["gridshot", "game-style", "0.51", "PCA 0.49", "0.20"],
       ["flicks", "Fitts' throughput", "0.47", "game-style 0.47 (tie)", "0.18"],
       ["microadjust", "data-weighted (PCA)", "0.51", "game-style 0.50", "0.43"],
       ["tracking", "time on target", "0.75", "accuracy 0.72", "0.72"]],
      [28, 40, 18, 46, 38], "Score selection by test-retest reliability (ICC 3,1).")

h2("2.7 Statistical analysis")
p("Every condition comparison is within-person: each person's score under a "
  "condition minus their own Control. Tests on those differences:")
bullets([
    "paired t-test, Wilcoxon signed-rank and a bootstrap 95% CI",
    "effect size d<sub>z</sub> and a JZS Bayes factor (BF<sub>10</sub>)",
    "Holm correction across the 12 primary tests; Benjamini–Hochberg FDR "
    "across the 402 secondary tests",
    "omnibus tests: Friedman, and a likelihood-ratio test on linear mixed models "
    "with a random intercept per participant",
    "practice: session-only vs condition models compared by AIC and Akaike weights, "
    "plus variance inflation factors",
    "the hypotheses: a simulated practice-only null, and a within-sitting "
    "speed-vs-precision interaction contrast",
])

# =========================================================================== 3
h1("3. Data quality, exclusions and corrections")
bullets([
    "<b>Recording quality.</b> Electrode contact was 99.8–100% in all 39 "
    "sittings. ECG ran at 129.8–130.1 Hz and the accelerometer at "
    "50.3–50.5 Hz, with zero recorder errors.",
    "<b>Inconsistent HR baselines in the on-line pipeline.</b> The pre-trial "
    "window had been used on Control and Aim sittings. Under Aim warm-up that "
    "window falls inside the aim routine, so stored deltas compared play against "
    "the warm-up rather than rest. <i>Fix:</i> all physiology was recomputed from "
    "raw RR with a single rest rule.",
    "<b>Non-resting ‘rest’ on three Physical days</b> (104, 98, 95 bpm). "
    "These also raised the marching targets. A second delta, against each person's "
    "typical (median) rest, is reported alongside.",
    "<b>An unusually low Control heart rate</b> (P09, about 52 bpm) was checked "
    "against the raw ECG (57 R-peaks/min). It is genuine and was kept.",
    "<b>Flicks trial boundaries</b> were recovered from clock resets, because the "
    "logged trial index is always 0.",
    "<b>One clock-fit outlier</b> (P02 Aim sitting, 397 ms residual; all others "
    "2–12 ms) was excluded from heartbeat-timing tests only.",
    "<b>Exclusions.</b> 5 runs the player rejected and 2 unanswered runs were "
    "excluded. One duplicate Control run outside any heart-rate recording was "
    "dropped. The researcher's own trial sittings are excluded.",
])

# =========================================================================== 4
h1("4. Results: manipulation check")
p("Before asking whether a preparation changed performance, we need to know it "
  "changed the body as intended. It did.")
figure("manipulation_check.png", 170,
       "Left: SDNN at seated rest and during paced breathing, every Breathing "
       "sitting. Right: heart rate during play minus that sitting's rest. Dots are "
       "individual sittings; the large markers are means with 95% CIs.")
bullets([
    "<b>Breathing.</b> The RR-spectrum peak during pacing fell at "
    "0.078–0.109 Hz, the 6/min target, in <b>10 of 10</b> sittings. SDNN rose "
    "from 65 to 107 ms (+42 ms, 95% CI 21–63, p = .001, 10 of 10 up). RMSSD "
    "rose in 9 of 10 (p = .036). Breathing rate estimated from chest motion "
    "recovered the paced 6/min in 7 of 10.",
    "<b>Physical.</b> All 9 reached 1.45× rest, in a median of 61 s "
    "(range 36–297 s), peaking 54–94% above rest. During play, HR was "
    "+7.6 bpm above that sitting's rest (Control +1.7, Aim −0.2, Breathing "
    "−2.4). Against Control that is +5.8 bpm (95% CI 2.4–9.1, p = .004). "
    "Against typical rest it is +13.3 bpm.",
    "<b>Persistence.</b> After Physical warm-up, HR above typical rest was 14.5 bpm "
    "in the first task and still 11.1 bpm in the fourth.",
    "Aim warm-up and Breathing did not raise heart rate during play.",
])

# =========================================================================== 5
h1("5. Results: performance against Control")
h2("5.1 Accuracy")
table([["Task", "Aim", "Breathing", "Physical"],
       ["gridshot", "+1.5 (p = .58)", "+5.3 (p = .024)", "+6.9 (p = .009)"],
       ["flicks", "+2.9 (p = .26)", "+5.5 (p = .035)", "+8.6 (p = .023)"],
       ["microadjust", "+3.3 (p = .14)", "+4.0 (p = .010)", "<b>+6.2 (p = .003, Holm .040)</b>"],
       ["tracking", "+3.8 (p = .12)", "+2.2 (p = .27)", "+5.1 (p = .028)"]],
      [32, 42, 42, 54], "Accuracy change versus each person's own Control, in "
      "percentage points.", bold_first_col=True)
bullets([
    "Physical effect sizes were d<sub>z</sub> = 0.9–1.4. Only Physical on "
    "microadjust survives Holm correction across the 12 primary tests.",
    "<b>Omnibus.</b> Conditions differ on gridshot, flicks and microadjust accuracy "
    "(mixed-model LRT p ≤ .002; tracking p = .04).",
    "<b>Secondary metrics.</b> Of 402 pairwise tests (17 metrics × 4 tasks "
    "× 6 condition pairs), 45 reach p < .05, where about 20 would by chance. "
    "None survives FDR correction.",
    "Kills/s rose 7–13% under all three preparations on gridshot and flicks "
    "(p ≤ .024). Angular error did not change anywhere.",
])
table([["Preparation", "Mean", "95% CI", "Improved", "p", "BF<sub>10</sub>"],
       ["Physical", "<b>+12.6%</b>", "6.8 to 18.5", "8/9", ".001", "37"],
       ["Breathing", "+7.5%", "2.4 to 12.7", "7/10", ".009", "6.5"],
       ["Aim", "+7.2%", "0.2 to 14.1", "7/10", ".044", "1.9"]],
      [32, 24, 32, 24, 22, 22], "Each person's mean % accuracy change across the "
      "four tasks, assuming Control is a stable baseline.", bold_first_col=True)

h2("5.2 Reliability-selected scores")
figure("change_vs_control.png", 170,
       "Percent change versus own Control on the reliability-selected score for "
       "each task (mean and 95% CI).")
table([["Task (score)", "Aim", "Breathing", "Physical", "Preparations differ?"],
       ["gridshot (game-style)", "+16.5% (.028)", "+15.9% (.011)",
        "<b>+20.2% (.001, Holm .009, BF 55), 9/9</b>", "No (.72)"],
       ["flicks (Fitts' throughput)", "+7.9% (.31)", "+5.6% (.45)",
        "<b>+23.6% (.026), 8/9</b>", "Physical > Breathing (+17.6%, .013)"],
       ["microadjust (PCA)", "+5.3% (.024)", "+4.7% (.015)", "+7.4% (.008)", "No (.64)"],
       ["tracking (time on target)", "+20.6% (.020)", "+13.6% (.10)",
        "<b>+25.7% (.009)</b>", "No (.37)"]],
      [38, 25, 25, 44, 38], "Percent change versus own Control on the chosen "
      "scores (p in brackets).", bold_first_col=True)
bullets([
    "<b>Robustness.</b> Physical gives the largest gain in 19 of 24 score "
    "× task combinations. Nearly every score shows every preparation as "
    "positive.",
    "<b>The exception</b> is Fitts' throughput on gridshot. Aim improved movement "
    "efficiency (+7.2%, p = .027) while Physical did not (−1.8%). Physical "
    "gained by hitting more, not by moving more efficiently.",
    "<b>Designed composite scores</b> (weighted geometric means of speed, accuracy "
    "and precision) tell the same story. Physical is top on gridshot (+8.0%, Holm "
    ".025, 9/9), flicks (+7.1%, Holm .035) and microadjust, under designed, equal "
    "and data-derived weights alike.",
    "<b>Caveat.</b> Tracking percentages are inflated by its low base (about 29% "
    "time on target).",
])

# =========================================================================== 6
h1("6. Results: practice and the order confound")
p("Every participant started with Control and ended with Physical; only two swapped "
  "the middle pair. Condition and session number are therefore nearly collinear "
  "(variance inflation factor 21 for Physical, 15 for session). FPS aiming also "
  "improves with repetition.")
figure("practice_curve.png", 150,
       "Mean accuracy gained since session 1, by task. Accuracy climbs at every "
       "session in every task, about 2 points per session (0.37 SD per session "
       "pooled, p < .001).")
table([["Task", "S1", "S2", "S3", "S4"],
       ["gridshot", "88.2", "90.5", "92.8", "95.4"],
       ["flicks", "84.4", "88.3", "89.0", "94.6"],
       ["microadjust", "86.4", "89.0", "91.0", "92.8"],
       ["tracking", "26.5", "28.8", "30.1", "31.0"]],
      [40, 30, 30, 30, 30], "Mean accuracy (%) by session.", bold_first_col=True)
bullets([
    "<b>Model comparison (Akaike weights).</b> The session-only model beats the "
    "condition model in every task: gridshot 0.60 vs 0.29, flicks 0.54 vs 0.32, "
    "microadjust 0.89 vs 0.06, tracking 0.66 vs 0.11.",
    "Adding condition on top of session never helps (p = .31–.94). After "
    "adjusting for session, condition effects carry standard errors of 3–8 "
    "points and none differs from zero.",
])
callout("<b>Interpretation.</b> Practice alone is enough to explain the rise over "
        "Control. The data neither confirm nor rule out a preparation effect. Every "
        "‘% vs Control’ result above assumes Control would have stayed "
        "stable across sessions, and the learning curve shows it would not.")

# =========================================================================== 7
h1("7. Results: hypothesis tests")
h2("7.1 ‘Predicted best’ counts against a fair null")
p("The pilot counted how often the predicted condition was a person's best, "
  "treating 1 in 4 as chance. With a practice trend that null is wrong. A "
  "practice-only world was simulated instead: each person's level plus the fitted "
  "session slope, with no condition effects. In that world Physical comes out "
  "‘best’ 49–60% of the time and Control only 3–8%.")
table([["Prediction", "Observed", "Expected (practice)", "p", "Held-out (8 new)"],
       ["Physical best, gridshot", "6/9", "4.9", ".35", "4/7 vs 3.8, p = .60"],
       ["Physical best, flicks", "6/9", "5.2", ".42", "5/7 vs 4.0, p = .37"],
       ["Breathing best, precision", "<b>0/18</b>", "4.4", "<b>.007 (lower)</b>", "0/14, p = .02"],
       ["Aim best, precision", "7/18", "2.9", ".017", "4/14 vs 2.2, p = .17"]],
      [46, 22, 32, 28, 42], "Hypothesis counts against a simulated practice-only null.",
      bold_first_col=True)

h2("7.2 The interaction test (practice-proof)")
p("Each person played all four tasks in every sitting. Comparing a condition's gain "
  "on speed tasks with its gain on precision tasks therefore cancels the session "
  "effect. This is the contrast the arousal–task account actually predicts. "
  "The click tasks learn at the same rate (0.42–0.44 SD/session; tracking "
  "0.22), so the contrast is unaffected by practice there.")
bullets([
    "Physical minus Breathing, speed vs precision: 0.01 SD (95% CI −0.46 to "
    "0.47), p = .98, <b>BF<sub>10</sub> = 0.32</b>, moderate evidence for <i>no</i> "
    "interaction.",
    "No condition shows a task-specific gain (all BF<sub>10</sub> 0.38–0.55).",
    "Physical was best on 12/18 speed-task comparisons and 9/18 precision ones (p = .50).",
    "In % terms the interaction is still null: Physical's precision gain was "
    "+15.7% against +9.6% for speed (p = .20). Breathing helped microadjust "
    "<i>less</i> than other tasks (p = .012), the opposite of the prediction.",
])
table([["Question", "Verdict"],
       ["Preparations produced their intended states", "<b>Supported</b>"],
       ["Preparation improves aim", "Confounded with practice"],
       ["Arousal–task match", "<b>Not supported</b>"],
       ["Breathing best for precision", "<b>Contradicted</b>"],
       ["Aim best for precision (revised)", "Suggestive; not confirmed in held-out data"],
       ["Physical best for speed (revised)", "Not distinguishable from practice"]],
      [85, 85], "Verdicts.", bold_first_col=True)

# =========================================================================== 8
h1("8. Results: mechanism checks and measurement quality")
h2("8.1 Mechanism checks")
bullets([
    "<b>Pilot motor signature.</b> The pilot suggested a slower, smoother mouse "
    "under Physical and a calmer hand after Breathing. <b>None of 8 such claims "
    "replicated</b> in the held-out participants. Gridshot peak velocity under "
    "Physical actually rose (+173 °/s).",
    "<b>Warm-up decrement within a run.</b> No reliable early-run dip: gridshot "
    "+1.6 points (p = .22), none on flicks or microadjust.",
    "<b>Heart rate vs accuracy, ignoring condition.</b> No within-person link in any "
    "task (HR p = .44–.96; RMSSD p = .39–.71) and no inverted-U. Resting "
    "RMSSD does not predict skill between people (ρ −0.09 to 0.30, "
    "all p > .4).",
    "<b>Speed–accuracy trade-off.</b> Within a person, more accurate runs had "
    "lower fire rates, so part of any accuracy gain can be more careful shooting.",
])
h2("8.2 Reliability, individual differences and power")
bullets([
    "<b>Reliability across sittings (ICC 3,1).</b> Accuracy: gridshot 0.20, flicks "
    "0.18, microadjust 0.43, tracking 0.72. Kills/s: gridshot 0.53, flicks 0.67.",
    "<b>Do the tasks measure different skills?</b> Between people, gridshot and "
    "microadjust correlate ρ = 0.87, so they largely measure one skill. "
    "Tracking stands apart.",
    "<b>Who gained most?</b> People with the lowest Control scores (r = −0.86 "
    "gridshot, −0.94 flicks). Regression to the mean and the 100% ceiling "
    "produce this on their own, so it is not evidence that weaker players benefit "
    "more.",
    "<b>Power.</b> With 9 people a paired test detects only d<sub>z</sub> ≥ 1.07 "
    "at 80% power (20 people: 0.66; 30: 0.53). Realistic preparation effects "
    "(d<sub>z</sub> 0.3–0.5) need roughly 35–90 participants in a "
    "counterbalanced design.",
])
table([["Person", "Control", "Physical", "Change"],
       ["P07", "86.6", "100.0", "+13.4"], ["P05", "86.9", "94.3", "+7.5"],
       ["P08", "83.5", "89.2", "+5.7"], ["P10", "78.5", "91.1", "+12.6"],
       ["P04", "88.2", "91.9", "+3.7"], ["P03", "85.7", "90.7", "+5.0"],
       ["P02", "85.1", "91.7", "+6.6"], ["P06", "93.1", "92.8", "−0.4"],
       ["P11", "91.3", "93.1", "+1.9"]],
      [30, 30, 30, 30], "Worked example of the within-person comparison: microadjust "
      "accuracy (%), Physical vs Control. Mean +6.2 (SD 4.5), p = .003, 8 of 9 "
      "improved. Between-person skill differences drop out; within-person practice "
      "does not.", bold_first_col=True)

# =========================================================================== 9
h1("9. Results: the raw sensor streams")
h2("9.1 Heartbeat timing and hitting")
p("Each of 10,032 shots was placed in its cardiac cycle, using R-peaks detected in "
  "the raw ECG.")
figure("cardiac_phase.png", 140,
       "Hit rate by quarter of the cardiac cycle, all shots.")
bullets([
    "Shots within 300 ms after a beat hit 1.7 points more often (8 of 10 people, "
    "95% CI 0.6–2.9, p = .008, BF<sub>10</sub> = 7.7); on flicks +3.3 "
    "points (p = .015).",
    "Nobody times clicks to the heartbeat: shots were spread evenly across the "
    "cycle for all 10 (Rayleigh tests all non-significant).",
    "The crosshair moves about 4–5% faster in the second half of each "
    "heartbeat (p = .04). Physical warm-up does not change the effect (p = .71).",
    "This parallels cardiac-cycle effects reported in rifle and biathlon shooting. "
    "It is <b>exploratory</b>: a small effect, several tests, and it needs "
    "replication.",
])
h2("9.2 Accelerometer", need=115)
figure("torso_vs_flicks.png", 135,
       "Each participant's mean torso movement during flicks against their mean "
       "flicks score. A between-person relationship, so it reflects technique or "
       "skill rather than a state.")
bullets([
    "Players whose torso moves more during flicks have lower flick throughput "
    "(ρ = −0.76, p = .011).",
    "Everyone sits stiller when playing than at rest (p = .028) and leans forward "
    "about 11–17°.",
    "Preparations do not change torso movement at rest or in play.",
    "Marching effort varied six-fold (157–978 mg), because the protocol fixes "
    "the HR target, not the effort.",
    "Chest-motion breathing rate recovers paced 6/min breathing but does not agree "
    "with the RR method at rest (ρ = 0.12), so it is used only for paced "
    "breathing.",
])

# =========================================================================== 10
h1("10. Discussion")
p("The measurement side of the study worked. Two independent recorders joined "
  "purely on UTC timestamps gave a validated, millisecond-scale alignment between "
  "a consumer ECG strap and every shot and mouse frame. Each preparation produced "
  "a clearly measurable physiological state. Breathing produced the expected 0.1 Hz "
  "HRV signature in every sitting; Physical produced arousal that lasted the whole "
  "play period.")
p("Performance rose over Control under every preparation, most after Physical "
  "warm-up. That was robust across almost every scoring choice. But the design "
  "ties preparation to session number, and performance climbs with every session. "
  "The honest conclusion is that practice is sufficient to explain the gains. "
  "The one test practice cannot fake is the within-sitting speed-vs-precision "
  "contrast, and it shows no task-specific benefit. The arousal–task-match "
  "idea, in which state should be matched to task, is therefore not supported. "
  "Arousal itself, measured continuously, did not predict performance either.")
p("The raw-signal analyses suggest the strap carries information beyond heart "
  "rate. Cardiac-cycle timing of shots and torso stillness both relate to hitting. "
  "These are hypotheses for a properly powered follow-up, not conclusions.")
table([["Can be claimed", "Cannot be claimed"],
       ["The capture and join pipeline works and is validated.",
        "That preparation <i>caused</i> the improvement."],
       ["Preparations produced their intended physiological states.",
        "The pilot's motor-signature findings (they did not replicate)."],
       ["Scores improved over Control under every preparation, most under Physical.",
        "The revised ‘Aim for precision’ prediction as confirmed."],
       ["Gains were general, not task-specific; Breathing never favoured precision.", ""],
       ["Arousal level did not predict aim performance.", ""]],
      [85, 85], "What this data supports.")

# =========================================================================== 11
h1("11. Limitations")
bullets([
    "<b>Fixed condition order</b> confounds preparation with practice (Section 6). "
    "This is the main limitation.",
    "<b>Small sample.</b> 10 participants (9 complete) detect only very large "
    "effects.",
    "<b>Fixed task order</b> within each sitting: tracking was always last.",
    "<b>Reliability.</b> Raw accuracy on gridshot and flicks is unreliable "
    "(ICC ≈ 0.2). Reliability-selected scores mitigate this but do not remove it.",
    "<b>Physical dose</b> was fixed by HR target, not effort, and some ‘rest’ "
    "readings on Physical days were not resting.",
    "<b>Exploratory sensor findings</b> come from several tests and need replication.",
])

# =========================================================================== 12
h1("12. Recommended next steps")
bullets([
    "<b>A fifth Control sitting per person</b> (about 6 minutes with the existing "
    "launcher). Control 1 → Control 5 measures each person's practice gain "
    "directly, and Physical (session 4) vs Control 5 becomes a comparison in which "
    "practice works <i>against</i> Physical.",
    "<b>Williams Latin-square counterbalancing</b> for new participants (4 orders; "
    "recruit in multiples of 4).",
    "<b>One or two familiarisation sittings</b> before conditions start. Accuracy "
    "was still rising by about 2 points per session at session 4.",
    "<b>Pre-register one reliable outcome per task:</b> game-style for gridshot, "
    "Fitts' throughput for flicks, data-weighted for microadjust, time on target "
    "for tracking.",
    "<b>Tighten the baseline:</b> re-take rest when it reads well above the "
    "person's usual rate, and standardise marching effort as well as the HR target.",
    "<b>Follow up the sensor signals</b> (cardiac timing, torso stillness) as "
    "pre-specified hypotheses in a larger sample.",
])

# =========================================================================== 13
h1("13. Reproducibility, data and ethics")
p("All code is in the project repository: the capture harness, the Polar H10 "
  "recorder, the time join and the full statistical pipeline. Every number in "
  "this report is regenerated by the scripts in <font face='Sans-B'>stats/</font>: "
  "<i>analyze.py</i> (all tests), <i>composite.py</i>, <i>models.py</i>, "
  "<i>polar.py</i>, <i>build_report.py</i>, then <i>publish.py</i>, "
  "<i>report_figures.py</i> and <i>build_pdf_report.py</i>. Raw recordings "
  "(about 12 MB per run) are kept off the repository and backed up separately.")
p("Participants gave informed consent. Data are pseudonymised: participants "
  "appear only by code (P02–P11) in every published result, and the register "
  "linking codes to people stays with the researcher. The publishing step refuses "
  "to write any output in which a participant's name survives.")
p("Analysis software: Python, pandas, SciPy, statsmodels, matplotlib and ReportLab. "
  "Aim platform: FPSci (NVIDIA Research). Sensor: Polar H10 over Bluetooth LE.",
  SMALL)


def on_page(canvas, doc):
    if doc.page == 1:
        return
    canvas.saveState()
    canvas.setFont("Sans", 7.5)
    canvas.setFillColor(INK2)
    canvas.drawString(20 * mm, 12 * mm, "Preparation Effects on FPS Aiming Performance — final results report")
    canvas.drawRightString(190 * mm, 12 * mm, "%d" % doc.page)
    canvas.setStrokeColor(RULE)
    canvas.line(20 * mm, 15 * mm, 190 * mm, 15 * mm)
    canvas.restoreState()


doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                        topMargin=18 * mm, bottomMargin=22 * mm,
                        title="Preparation Effects on FPS Aiming Performance",
                        author="M. Mokshagna",
                        subject="Final results report, B.Tech project")
doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
print("Wrote %s" % os.path.relpath(OUT, ROOT))
