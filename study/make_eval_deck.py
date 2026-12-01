#!/usr/bin/env python3
"""Build the 10-minute evaluation deck (10 slides, no demo).

    python study/make_eval_deck.py

Writes study/BTP_Eval.pptx. Plain Office typography: Calibri, one accent
colour (navy) plus greys, native PowerPoint charts, speaker notes on every
slide. Every number comes from stats/out (see findings/analysis-summary.md).
"""

from __future__ import annotations

import os

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION, XL_TICK_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("DECK_OUT") or os.path.join(HERE, "BTP_Eval.pptx")

TITLE = "Preparation Effects on FPS Gamers"
SUBTITLE = "Pre-game preparation, heart-rate physiology and aiming performance"
STUDENT = "M. Mokshagna"
ROLL = "S20240010138"
GUIDE = "Guide: Dr. Anish Chand Turlapaty"
INSTITUTE = "IIIT Sri City"
FOOT = "Preparation Effects on FPS Gamers"

# ---------------------------------------------------------------- palette
NAVY = RGBColor(0x1F, 0x3A, 0x5F)      # the one accent
INK = RGBColor(0x1F, 0x23, 0x28)
BODY = RGBColor(0x3A, 0x40, 0x48)
MUTED = RGBColor(0x6B, 0x72, 0x80)
G_MID = RGBColor(0x9A, 0xA3, 0xAE)     # second series
G_LIGHT = RGBColor(0xC8, 0xCE, 0xD5)   # third series
CARD = RGBColor(0xF2, 0xF4, 0xF6)
LINE = RGBColor(0xD5, 0xDA, 0xE0)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
ICE = RGBColor(0xC9, 0xD6, 0xE6)
FONT = "Calibri"

W, H = Inches(13.333), Inches(7.5)
ML = Inches(0.7)
BW = W - 2 * ML
TITLE_TOP = Inches(0.55)


# ---------------------------------------------------------------- helpers
def tb(slide, x, y, w, h, anchor=MSO_ANCHOR.TOP, name=None):
    s = slide.shapes.add_textbox(x, y, w, h)
    if name:
        s.name = name
    tf = s.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    return tf


def run(p, text, size=16, bold=False, color=BODY, italic=False):
    r = p.add_run()
    r.text = text.replace("p = ", "p = ").replace("p < ", "p < ").replace("p ≤ ", "p ≤ ").replace("ρ = ", "ρ = ").replace("warm-up", "warm‑up")
    f = r.font
    f.size, f.bold, f.italic, f.name = Pt(size), bold, italic, FONT
    f.color.rgb = color
    return r


def para(tf, i, align=PP_ALIGN.LEFT, after=0):
    p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
    p.alignment = align
    p.space_after = Pt(after)
    return p


def box(slide, x, y, w, h, fill=CARD, line=None, shape=MSO_SHAPE.RECTANGLE, name=None):
    s = slide.shapes.add_shape(shape, x, y, w, h)
    if name:
        s.name = name
    s.shadow.inherit = False
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(1)
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = 0.08
    s.text_frame.text = ""
    return s


def heading(slide, kicker, title):
    tf = tb(slide, ML, TITLE_TOP - Inches(0.05), BW, Inches(0.3), name="Kicker")
    run(para(tf, 0), kicker.upper(), 12, True, NAVY)
    tf = tb(slide, ML, TITLE_TOP + Inches(0.3), BW, Inches(0.75), name="Title")
    run(para(tf, 0), title, 32, True, INK)


def footer(slide, n, dark=False):
    c = ICE if dark else MUTED
    tf = tb(slide, ML, H - Inches(0.45), Inches(6), Inches(0.25), name="Footer")
    run(para(tf, 0), FOOT, 10, False, c)
    tf = tb(slide, W - ML - Inches(1), H - Inches(0.45), Inches(1), Inches(0.25), name="Slide number")
    run(para(tf, 0, PP_ALIGN.RIGHT), str(n), 10, False, c)


def note(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def style_chart(chart, size=12):
    chart.has_title = False
    chart.font.name = FONT
    chart.font.size = Pt(size)
    chart.font.color.rgb = BODY
    va, ca = chart.value_axis, chart.category_axis
    va.has_major_gridlines = True
    va.major_gridlines.format.line.color.rgb = LINE
    va.major_gridlines.format.line.width = Pt(0.75)
    va.format.line.fill.background()
    va.tick_labels.font.size = Pt(11)
    va.tick_labels.font.color.rgb = MUTED
    ca.format.line.color.rgb = LINE
    ca.tick_labels.font.size = Pt(12)
    ca.tick_labels.font.color.rgb = BODY
    ca.has_major_gridlines = False
    ca.tick_label_position = XL_TICK_LABEL_POSITION.LOW


def labels(plot, fmt, size=12, bold=False, color=INK):
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.number_format = fmt
    dl.number_format_is_linked = False
    dl.position = XL_LABEL_POSITION.OUTSIDE_END
    dl.font.size = Pt(size)
    dl.font.bold = bold
    dl.font.color.rgb = color
    dl.font.name = FONT


def fill(fmt, rgb):
    fmt.fill.solid()
    fmt.fill.fore_color.rgb = rgb
    fmt.line.fill.background()


def column_chart(slide, x, y, w, h, cats, series, colors, fmt, vmin=None, vmax=None,
                 legend=False, gap=80, point_colors=None, name=None, label_size=12, tick_fmt=None):
    cd = CategoryChartData()
    cd.categories = cats
    for s_name, vals in series:
        cd.add_series(s_name, vals)
    gf = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, x, y, w, h, cd)
    if name:
        gf.name = name
    ch = gf.chart
    style_chart(ch)
    plot = ch.plots[0]
    plot.gap_width = gap
    plot.overlap = -10 if len(series) > 1 else 0
    for s, c in zip(plot.series, colors):
        fill(s.format, c)
        s.invert_if_negative = False
    if point_colors:
        for i, c in enumerate(point_colors):
            pt = plot.series[0].points[i]
            fill(pt.format, c)
            dpt = pt.format._element
            inv = dpt.find(qn("c:invertIfNegative"))
            if inv is None:
                inv = dpt.makeelement(qn("c:invertIfNegative"), {})
                dpt.insert(1, inv)
            inv.set("val", "0")
    labels(plot, fmt, label_size)
    va = ch.value_axis
    if vmin is not None:
        va.minimum_scale = vmin
    if vmax is not None:
        va.maximum_scale = vmax
    va.tick_labels.number_format = tick_fmt or fmt.replace("+", "").split(";")[0]
    va.tick_labels.number_format_is_linked = False
    ch.has_legend = legend
    if legend:
        ch.legend.position = XL_LEGEND_POSITION.TOP
        ch.legend.include_in_layout = False
        ch.legend.font.size = Pt(12)
        ch.legend.font.color.rgb = BODY
    return ch


def stat(slide, x, y, w, big, small, big_size=40, color=NAVY, small_color=BODY, name=None):
    tf = tb(slide, x, y, w, Inches(1.4), name=name)
    run(para(tf, 0), big, big_size, True, color)
    p = para(tf, 1)
    p.space_before = Pt(2)
    run(p, small, 14, False, small_color)
    return tf


def bullet_list(tf, items, size=16, color=BODY, after=8, start=0):
    for i, item in enumerate(items):
        p = para(tf, start + i, after=after)
        if isinstance(item, tuple):
            run(p, item[0], size, True, INK if color == BODY else color)
            run(p, item[1], size, False, color)
        else:
            run(p, item, size, False, color)


import json
from lxml import etree
from pptx.chart.data import XyChartData
from pptx.enum.chart import XL_MARKER_STYLE
from pptx.enum.dml import MSO_LINE_DASH_STYLE

MODELS = json.load(open(os.path.join(os.path.dirname(HERE), "stats", "out", "deck_models.json"), encoding="utf-8"))


def manual_layout(chart, x, y, w, h):
    """Pin the inner plot area to fractions of the chart frame, so text boxes can line up with data."""
    pa = chart._chartSpace.chart.plotArea
    lay = pa.find(qn("c:layout"))
    if lay is None:
        lay = pa.makeelement(qn("c:layout"), {})
        pa.insert(0, lay)
    for c in list(lay):
        lay.remove(c)
    ml = etree.SubElement(lay, qn("c:manualLayout"))
    for tag, val in [("layoutTarget", "inner"), ("xMode", "edge"), ("yMode", "edge"),
                     ("x", x), ("y", y), ("w", w), ("h", h)]:
        etree.SubElement(ml, qn("c:" + tag)).set("val", str(val))


def axis_title(ax, text, size=11):
    ax.has_title = True
    tf = ax.axis_title.text_frame
    tf.text = ""
    run(tf.paragraphs[0], text, size, False, MUTED)


def xy_chart(slide, x, y, w, h, series, xr, yr, x_major, y_major, x_fmt="0", y_fmt="0", name=None,
             layout=None, x_labels=True, x_grid=False, y_grid=True):
    cd = XyChartData()
    for sd in series:
        ser = cd.add_series(sd["name"])
        for a, b in zip(sd["x"], sd["y"]):
            ser.add_data_point(a, b)
    gf = slide.shapes.add_chart(XL_CHART_TYPE.XY_SCATTER, x, y, w, h, cd)
    if name:
        gf.name = name
    ch = gf.chart
    ch.has_title = False
    ch.has_legend = False
    ch.font.name, ch.font.size = FONT, Pt(11)
    ch.font.color.rgb = BODY
    xa, ya = ch.category_axis, ch.value_axis
    for ax, (lo, hi), mj, fmt in ((xa, xr, x_major, x_fmt), (ya, yr, y_major, y_fmt)):
        ax.minimum_scale, ax.maximum_scale = lo, hi
        ax.major_unit = mj
        ax.tick_labels.number_format = fmt
        ax.tick_labels.number_format_is_linked = False
        ax.tick_labels.font.size = Pt(11)
        ax.tick_labels.font.color.rgb = MUTED
        ax.has_minor_gridlines = False
    for ax, on in ((xa, x_grid), (ya, y_grid)):
        ax.has_major_gridlines = on
        if on:
            ax.major_gridlines.format.line.color.rgb = LINE
            ax.major_gridlines.format.line.width = Pt(0.75)
    ya.format.line.fill.background()
    xa.format.line.color.rgb = LINE
    if not x_labels:
        xa.tick_label_position = XL_TICK_LABEL_POSITION.NONE
    for sd, ser in zip(series, ch.plots[0].series):
        ser.smooth = False
        if sd.get("kind") == "line":
            ser.marker.style = XL_MARKER_STYLE.NONE
            ser.format.line.color.rgb = sd["color"]
            ser.format.line.width = Pt(sd.get("width", 2))
            if sd.get("dash"):
                ser.format.line.dash_style = MSO_LINE_DASH_STYLE.DASH
        else:
            ser.marker.style = XL_MARKER_STYLE.CIRCLE
            ser.marker.size = sd.get("size", 8)
            fill(ser.marker.format, sd["color"])
            ser.marker.format.line.color.rgb = WHITE
            ser.marker.format.line.width = Pt(0.75)
            ser.format.line.fill.background()
    if layout:
        manual_layout(ch, *layout)
    return gf, ch


def to_slide(frame, layout, xr, yr, xv, yv):
    """Slide position (EMU) of data point (xv, yv) in a chart with a manual inner layout."""
    lx, ly, lw, lh = layout
    px = frame.left + frame.width * (lx + lw * (xv - xr[0]) / (xr[1] - xr[0]))
    py = frame.top + frame.height * (ly + lh * (yr[1] - yv) / (yr[1] - yr[0]))
    return int(px), int(py)


def x_errbars(ser, minus, plus, color, width=Pt(2)):
    """Custom horizontal error bars on a scatter series (native, editable in PowerPoint)."""
    el = ser._element

    def sub(parent, tag, val=None):
        e = parent.makeelement(qn(tag), {} if val is None else {"val": str(val)})
        parent.append(e)
        return e
    eb = el.makeelement(qn("c:errBars"), {})
    sub(eb, "c:errDir", "x")
    sub(eb, "c:errBarType", "both")
    sub(eb, "c:errValType", "cust")
    sub(eb, "c:noEndCap", "0")
    for tag, vals in (("c:plus", plus), ("c:minus", minus)):
        nl = sub(sub(eb, tag), "c:numLit")
        sub(nl, "c:formatCode").text = "General"
        sub(nl, "c:ptCount", len(vals))
        for i, v in enumerate(vals):
            pt = nl.makeelement(qn("c:pt"), {"idx": str(i)})
            nl.append(pt)
            sub(pt, "c:v").text = f"{v:.3f}"
    ln = sub(sub(eb, "c:spPr"), "a:ln")
    ln.set("w", str(int(width)))
    sub(sub(ln, "a:solidFill"), "a:srgbClr").set("val", str(color))
    el.find(qn("c:xVal")).addprevious(eb)


def point_label(ser, i, text, size=12, bold=True, color=INK, pos=XL_LABEL_POSITION.ABOVE):
    dl = ser.points[i].data_label
    dl.has_text_frame = True
    dl.text_frame.text = ""
    run(dl.text_frame.paragraphs[0], text, size, bold, color)
    dl.position = pos


def panel_title(slide, x, y, w, text, size=13):
    t = tb(slide, x, y, w, Inches(0.5), name="Panel title")
    run(para(t, 0), text, size, True, INK)


def caption(slide, x, y, w, h, bold, text, size=13):
    t = tb(slide, x, y, w, h, name="Caption")
    p = para(t, 0)
    if bold:
        run(p, bold, size, True, NAVY)
    run(p, text, size)


prs = Presentation()
prs.slide_width, prs.slide_height = W, H
BLANK = prs.slide_layouts[6]


def new_slide(dark=False):
    s = prs.slides.add_slide(BLANK)
    if dark:
        bg = s.background.fill
        bg.solid()
        bg.fore_color.rgb = NAVY
    return s


# ================================================================ 1. title
s = new_slide(dark=True)
tf = tb(s, ML, Inches(2.1), Inches(11), Inches(1.0), name="Title")
run(para(tf, 0), TITLE, 44, True, WHITE)
tf = tb(s, ML, Inches(3.15), Inches(11), Inches(0.6), name="Subtitle")
run(para(tf, 0), SUBTITLE, 22, False, ICE)
tf = tb(s, ML, Inches(4.75), Inches(8), Inches(1.4), name="Author")
run(para(tf, 0), f"{STUDENT}  ·  {ROLL}", 18, True, WHITE)
run(para(tf, 1, after=0), GUIDE, 16, False, ICE)
run(para(tf, 2), f"{INSTITUTE}  ·  B.Tech project evaluation", 16, False, ICE)
note(s, "Introduce the project in one sentence: I tested whether a short preparation before "
        "playing - an aim routine, paced breathing or a physical warm-up - changes how well a gamer "
        "aims, while recording their heart with a chest strap. (~20 s)")

# ================================================================ 2. background
s = new_slide()
tf = tb(s, ML, TITLE_TOP + Inches(0.3), BW, Inches(0.75), name="Title")
run(para(tf, 0), "Background", 32, True, INK)
tf = tb(s, ML, Inches(1.85), Inches(5.3), Inches(4.6), name="Context")
bullet_list(tf, [
    ("FPS gamers warm up before matches, ", "but routines are chosen by habit, not evidence."),
    ("Sport science shows ", "preparation shifts the body's state, and that state shapes "
     "speeded and precision performance."),
    ("The gap: ", "these studies mostly compare groups of people, not the same individual across "
     "preparations."),
    ("This project fills that gap: ", "each participant is tested under every preparation, with a chest "
     "strap recording throughout."),
], size=17, after=14)

cards = [
    ("BASIS FOR A PREPARATION", "Aim warm-up", "Rehearsing a skill removes start-of-session rustiness",
     "Adams, 1961"),
    ("BASIS FOR A PREPARATION", "Paced breathing", "6 breaths/min maximises heart-rate variability",
     "Lehrer et al., 2000"),
    ("BASIS FOR A PREPARATION", "Physical warm-up", "Exercise raises arousal and speeds responses",
     "Lambourne & Tomporowski, 2010"),
    ("BODY AND SHOT", "Heartbeat timing", "Shot accuracy varies with heartbeat phase",
     "Gallicchio et al., 2019"),
]
cx, cy, cw, ch_ = Inches(6.6), Inches(1.85), Inches(2.85), Inches(2.1)
for i, (tag, head, body, ref) in enumerate(cards):
    x = cx + (i % 2) * (cw + Inches(0.3))
    y = cy + (i // 2) * (ch_ + Inches(0.3))
    box(s, x, y, cw, ch_, CARD, shape=MSO_SHAPE.ROUNDED_RECTANGLE, name=f"Evidence card {i+1}")
    t = tb(s, x + Inches(0.25), y + Inches(0.2), cw - Inches(0.5), ch_ - Inches(0.35), name=f"Evidence text {i+1}")
    run(para(t, 0, after=3), tag, 9.5, True, MUTED)
    run(para(t, 1, after=5), head, 18, True, NAVY)
    run(para(t, 2, after=8), body, 14, False, INK)
    run(para(t, 3), ref, 11, False, MUTED, italic=True)
footer(s, 2)
note(s, "Warm-ups in esports are habit. Each of our three preparations rests on an established result: "
        "rehearsing a skill removes start-of-session rustiness, which is the aim warm-up; breathing at six "
        "per minute maximises heart-rate variability, which is the breathing condition; and exercise "
        "raises arousal and speeds responses, which is the physical warm-up. And in biathlon, even the "
        "phase of the heartbeat affects shot accuracy, which we test in mouse aiming. But these studies "
        "mostly compare groups of people rather than following the same individual across preparations. "
        "That is what this project does. (~1 min)")

# ================================================================ 3. problem statement
s = new_slide()
heading(s, "Problem statement", "Does pre-game preparation change how well FPS gamers aim?")

cols = [
    ("PREPARATION", ["Control: sit quietly", "Aim warm-up routine", "Paced breathing, 6/min",
                     "Physical warm-up, +45% HR"]),
    ("BODY STATE", ["Heart rate", "Heart-rate variability", "Raw ECG, 130 Hz",
                    "Chest motion, 50 Hz"]),
    ("AIM PERFORMANCE", ["Gridshot: speed", "Flicks: ballistic snap", "Microadjust: precision",
                         "Tracking: smooth pursuit"]),
]
sub = ["4 conditions", "Polar H10 chest strap", "4 skill assessments"]
bx, by, bw, bh = ML, Inches(2.0), Inches(3.4), Inches(3.55)
gapx = (BW - 3 * bw) / 2
for i, (head, items) in enumerate(cols):
    x = bx + i * (bw + gapx)
    dark = i == 1
    box(s, x, by, bw, bh, NAVY if dark else CARD, shape=MSO_SHAPE.ROUNDED_RECTANGLE, name=f"Stage {i+1}")
    t = tb(s, x + Inches(0.3), by + Inches(0.28), bw - Inches(0.6), bh - Inches(0.5), name=f"Stage text {i+1}")
    run(para(t, 0), head, 13, True, ICE if dark else NAVY)
    run(para(t, 1, after=14), sub[i], 20, True, WHITE if dark else INK)
    for j, it in enumerate(items):
        run(para(t, 2 + j, after=8), it, 15, False, WHITE if dark else BODY)
    if i < 2:
        ax = x + bw + Inches(0.12)
        a = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, ax, by + bh / 2 - Inches(0.25),
                               gapx - Inches(0.24), Inches(0.5))
        a.name = f"Arrow {i+1}"
        a.shadow.inherit = False
        fill(a, G_MID)

t = tb(s, ML, Inches(5.95), BW, Inches(0.9), name="Design line")
p = para(t, 0)
run(p, "Within-person design: ", 16, True, INK)
run(p, "every participant is their own control. Four sittings, one preparation each, all four skill assessments "
       "in every sitting, with the strap worn throughout.", 16, False, BODY)
footer(s, 3)
note(s, "The question in one picture. A preparation should change the body's state, which the strap "
        "measures, and that state should change how well an FPS gamer aims. Four skill assessments cover speed, "
        "ballistic flicks, fine precision and tracking, so the effect is tested on every kind of aiming. Every "
        "participant is compared with their own Control sitting. (~1 min)")

# ================================================================ 4. work since last review
s = new_slide()
heading(s, "Since the last review", "From a two-person pilot to a complete study")
stats_row = [("2 → 10", "participants"), ("10 → 39", "recorded sittings"),
             ("156", "analysed assessment runs"), ("10,032", "shots timed to the heartbeat")]
sw = BW / 4
for i, (big, small) in enumerate(stats_row):
    stat(s, ML + i * sw, Inches(1.8), sw - Inches(0.2), big, small, 44, name=f"Stat {i+1}")

blocks = [
    ("Data collection", ["8 new participants, consent forms", "Same protocol and launcher in every sitting",
                         "Strap contact 99.8–100% in every sitting"]),
    ("Performance analysis", ["Within-person tests, effect sizes, Bayes factors",
                              "31 scoring models compared per assessment",
                              "One combined score per assessment, chosen on reliability"]),
    ("Physiology analysis", ["HRV recomputed from raw beat intervals",
                             "Own R-peak detection from the raw ECG",
                             "Accelerometer: torso movement, posture"]),
]
bw3 = (BW - Inches(0.6)) / 3
for i, (head, items) in enumerate(blocks):
    x = ML + i * (bw3 + Inches(0.3))
    box(s, x, Inches(3.45), bw3, Inches(2.75), CARD, shape=MSO_SHAPE.ROUNDED_RECTANGLE, name=f"Work block {i+1}")
    t = tb(s, x + Inches(0.3), Inches(3.7), bw3 - Inches(0.6), Inches(2.4), name=f"Work text {i+1}")
    run(para(t, 0, after=10), head, 18, True, NAVY)
    for j, it in enumerate(items):
        run(para(t, 1 + j, after=8), it, 15, False, BODY)
footer(s, 4)
note(s, "At the last review I had a two-person pilot. Since then: eight more participants, 39 sittings, "
        "156 assessment runs and about ten thousand shots lined up with the heartbeat. On the analysis side I "
        "built the full within-person statistics, compared 31 ways of scoring each skill assessment, and analysed "
        "the raw ECG and accelerometer, not just heart rate. (~1 min)")

# ================================================================ 5. manipulation check
s = new_slide()
heading(s, "Result 1 · Physiology", "Each preparation produced the body state it was meant to")
lw = Inches(5.6)
panel_title(s, ML, Inches(1.6), lw, "Heart-rate variability (SDNN), every breathing sitting")
sd = MODELS["sdnn"]
cd = CategoryChartData()
cd.categories = ["Rest", "Paced breathing"]
for nm, a, b in zip(sd["names"], sd["rest"], sd["paced"]):
    cd.add_series(nm, (a, b))
m_rest, m_paced = sum(sd["rest"]) / len(sd["rest"]), sum(sd["paced"]) / len(sd["paced"])
cd.add_series("Mean", (round(m_rest, 1), round(m_paced, 1)))
gf = s.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, ML, Inches(1.95), lw, Inches(3.7), cd)
gf.name = "Chart: SDNN per sitting"
lc = gf.chart
style_chart(lc)
lc.has_legend = False
for i, ser in enumerate(lc.plots[0].series):
    ser.smooth = False
    mean = i == len(sd["names"])
    ser.format.line.color.rgb = NAVY if mean else G_LIGHT
    ser.format.line.width = Pt(3.5 if mean else 1.5)
    ser.marker.style = XL_MARKER_STYLE.CIRCLE
    ser.marker.size = 10 if mean else 6
    fill(ser.marker.format, NAVY if mean else G_MID)
    if mean:
        point_label(ser, 0, f"{m_rest:.0f} ms", 14, True, NAVY, XL_LABEL_POSITION.LEFT)
        point_label(ser, 1, f"{m_paced:.0f} ms", 14, True, NAVY, XL_LABEL_POSITION.RIGHT)
lc.value_axis.minimum_scale, lc.value_axis.maximum_scale = 0, 200
lc.value_axis.major_unit = 50
lc.value_axis.tick_labels.number_format = '0" ms"'
lc.value_axis.tick_labels.number_format_is_linked = False
caption(s, ML, Inches(5.8), lw, Inches(0.9), "Up in 10 of 10 sittings. ",
        "Grey: each sitting; navy: mean. +42 ms, p = .001. The heart-rate spectrum peaked at the "
        "6 breaths/min target in all 10.", 14)

rx = ML + lw + Inches(0.73)
rw = BW - lw - Inches(0.73)
panel_title(s, rx, Inches(1.6), rw, "Heart rate while playing, % above that sitting's rest")
conds = ["Control", "Aim", "Breathing", "Physical"]
jit = [-0.18, -0.1, -0.02, 0.06, 0.14, -0.14, -0.06, 0.02, 0.1, 0.18]
series = [dict(name="zero", x=[0.4, 4.6], y=[0, 0], kind="line", color=MUTED, width=1)]
means = []
for k, c in enumerate(conds, 1):
    v = MODELS["hr_play_pct"][c]
    series.append(dict(name=c, x=[k + jit[i % len(jit)] for i in range(len(v))], y=v,
                       color=NAVY if c == "Physical" else G_MID, size=8))
    means.append(sum(v) / len(v))
for k, mv in enumerate(means, 1):
    series.append(dict(name=f"mean {k}", x=[k - 0.3, k + 0.3], y=[mv, mv], kind="line", color=INK, width=3))
XR, YR, LAY = (0.4, 4.6), (-25, 15), (0.12, 0.04, 0.86, 0.8)
gf, ch = xy_chart(s, rx, Inches(1.95), rw, Inches(3.7), series, XR, YR, 1, 5, y_fmt='+0"%";-0"%";0"%"',
                  name="Chart: HR in play per sitting", layout=LAY, x_labels=False)
for k, (c, mv) in enumerate(zip(conds, means), 1):
    px, py = to_slide(gf, LAY, XR, YR, k, YR[0])
    t = tb(s, px - Inches(0.7), py + Inches(0.08), Inches(1.4), Inches(0.5), name=f"HR label {c}")
    run(para(t, 0, PP_ALIGN.CENTER), c, 12, c == "Physical", INK if c == "Physical" else BODY)
    run(para(t, 1, PP_ALIGN.CENTER), f"{mv:+.1f}%".replace("-", "−"), 12, True, NAVY if c == "Physical" else BODY)
caption(s, rx, Inches(5.8), rw, Inches(0.9), "Physical warm-up kept heart rate up ",
        f"through all four skill assessments: {MODELS['hr_play_pct_phys_vs_ctl']['pts']:.1f} points over Control, "
        f"p = {MODELS['hr_play_pct_phys_vs_ctl']['p']:.3f}. Bar: mean; dots: sittings.".replace("p = 0.", "p = ."), 14)
footer(s, 5)
note(s, "Before asking about aim, I checked the preparations worked. Left: every breathing sitting, rest "
        "to paced breathing. All ten lines go up; the mean rose from 65 to 107 ms, and the heart-rate "
        "spectrum shows the six-per-minute rhythm in every one. Right: each sitting's heart rate while "
        "playing, as a percentage above its own rest, the same yardstick as the marching target. Only the "
        "physical warm-up keeps it clearly raised, by about 9 percent, through all four skill assessments. So the conditions really were different body "
        "states. (~1 min)")

# ================================================================ 6. scoring + Fitts model
s = new_slide()
heading(s, "Method · Scoring", "One combined score per skill assessment, chosen for consistency")
rows = [
    ("Gridshot", "Kills per second × accuracy", "0.20", "0.51"),
    ("Flicks", "Fitts' throughput (bits/s)", "0.18", "0.47"),
    ("Microadjust", "Accuracy and speed, data-weighted", "0.43", "0.51"),
    ("Tracking", "Time on target", "0.72", "0.75"),
]
cols_h = ["Assessment", "Combined score", "Accuracy", "Combined"]
widths = [1.7, 3.15, 1.15, 1.2]
top = Inches(1.95)
gt = s.shapes.add_table(len(rows) + 1, len(cols_h), ML, top, Inches(sum(widths)), Inches(0.55 * (len(rows) + 1)))
gt.name = "Scoring table"
tbl = gt.table
tbl.first_row = True
for j, wd in enumerate(widths):
    tbl.columns[j].width = Inches(wd)
for i in range(len(rows) + 1):
    tbl.rows[i].height = Inches(0.55)
for j, c in enumerate(cols_h):
    cell = tbl.cell(0, j)
    cell.fill.solid()
    cell.fill.fore_color.rgb = NAVY
    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    cell.text_frame.paragraphs[0].alignment = PP_ALIGN.LEFT if j < 2 else PP_ALIGN.CENTER
    run(cell.text_frame.paragraphs[0], c, 14, True, WHITE)
for i, r in enumerate(rows, 1):
    for j, v in enumerate(r):
        cell = tbl.cell(i, j)
        cell.fill.solid()
        cell.fill.fore_color.rgb = WHITE if i % 2 else CARD
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT if j < 2 else PP_ALIGN.CENTER
        run(p, v, 15, j in (0, 3), NAVY if j == 3 else (INK if j == 0 else BODY))
t = tb(s, ML + Inches(sum(widths[:2])), top - Inches(0.35), Inches(sum(widths[2:])), Inches(0.3), name="ICC header")
run(para(t, 0, PP_ALIGN.CENTER), "Consistency across sittings (ICC)", 12, True, MUTED)
t = tb(s, ML, Inches(5.0), Inches(sum(widths)), Inches(1.7), name="Why and how")
p = para(t, 0, after=8)
run(p, "Why combine: ", 15, True, INK)
run(p, "accuracy alone rewards slow, careful play, so each score also counts speed.", 15)
p = para(t, 1)
run(p, "How chosen: ", 15, True, INK)
run(p, "31 candidate models; each picked on consistency alone, before any preparation was compared. "
       "On gridshot and flicks it is 2.5× more consistent than accuracy.", 15)

fx = ML + Inches(sum(widths) + 0.55)
fw = W - ML - fx
fm = MODELS["fitts"]
panel_title(s, fx, Inches(1.6), fw, "Model: Fitts' law on flicks")
lg = tb(s, fx, Inches(1.95), fw, Inches(0.3), name="Fitts legend")
p = para(lg, 0)
run(p, "● ", 12, True, G_MID)
run(p, "Control    ", 12, False, BODY)
run(p, "● ", 12, True, NAVY)
run(p, "Physical warm-up", 12, False, BODY)
fc, fp = fm["by_cond"]["Control"], fm["by_cond"]["Physical"]
XR, YR = (3.0, 4.4), (0.7, 1.1)
line = lambda c: [c["a"] + c["b"] * XR[0], c["a"] + c["b"] * XR[1]]
series = [
    dict(name="Control fit", x=list(XR), y=line(fc), kind="line", color=G_MID, width=2, dash=True),
    dict(name="Physical fit", x=list(XR), y=line(fp), kind="line", color=NAVY, width=2, dash=True),
    dict(name="Control", x=fc["bins_ID"], y=fc["bins_MT"], color=G_MID, size=9),
    dict(name="Physical warm-up", x=fp["bins_ID"], y=fp["bins_MT"], color=NAVY, size=9),
]
gf, ch = xy_chart(s, fx, Inches(2.25), fw, Inches(3.1), series, XR, YR, 0.2, 0.1, "0.0", '0.0" s"',
                  name="Chart: Fitts model", x_grid=False)
axis_title(ch.category_axis, "Difficulty, log2(distance / width + 1), bits")
axis_title(ch.value_axis, "Time to first hit")
caption(s, fx, Inches(5.45), fw, Inches(1.4), "Time = 0.38 + 0.14 × difficulty ",
        f"(p < .001; binned R² = {fm['r2_binned']:.2f}, {fm['n']} flicks). Physical warm-up shifts the line down "
        f"{-fm['shift_ms']['Physical']['ms']:.0f} ms (p < .001); breathing {-fm['shift_ms']['Breathing']['ms']:.0f} ms "
        f"(p = .016), aim {-fm['shift_ms']['Aim']['ms']:.0f} ms (p < .001).", 12.5)
footer(s, 6)
note(s, "Accuracy alone is a poor score for a speed task: you can be accurate by being slow. So for each "
        "skill assessment I built candidate scores that combine speed and accuracy, 31 in all, and picked "
        "each only on how consistent it is for the same participant across sittings, before looking at any "
        "preparation results. On the right is the model behind the flicks score: Fitts' law. Harder "
        "flicks, further away relative to the target size, take longer, and the binned points sit on a "
        "straight line. After the physical warm-up the whole line moves down: the same flick is about a "
        "tenth of a second faster. Dots are bin means of 975 flicks. (~1.5 min)")

# ================================================================ 7. performance (model + by assessment)
s = new_slide()
heading(s, "Result 2 · Performance", "Every preparation improved aim; physical warm-up the most")
mx = MODELS["mixed"]["effects"]
panel_title(s, ML, Inches(1.6), Inches(4.4), "Model estimate, all four assessments")
t = tb(s, ML, Inches(1.92), Inches(4.4), Inches(0.3), name="Model subtitle")
run(para(t, 0), "Mixed model, 156 runs: % change vs Control, 95% CI", 11, False, MUTED)
order = [("Aim", "Aim warm-up", G_MID), ("Breathing", "Breathing", G_MID), ("Physical", "Physical warm-up", NAVY)]
XR, YR, LAY = (-10, 30), (0.4, 3.6), (0.36, 0.03, 0.6, 0.8)
series = [dict(name="zero", x=[0, 0], y=list(YR), kind="line", color=MUTED, width=1)]
for k, (c, lab, col) in enumerate(order, 1):
    series.append(dict(name=lab, x=[mx[c]["pct"]], y=[k], color=col, size=13))
gf, ch = xy_chart(s, ML, Inches(2.2), Inches(4.4), Inches(3.55), series, XR, YR, 10, 1, '0"%"', "0",
                  name="Chart: mixed-model effects", layout=LAY, x_grid=True, y_grid=False)
ch.value_axis.tick_label_position = XL_TICK_LABEL_POSITION.NONE
ch.value_axis.format.line.fill.background()
for k, (c, lab, col) in enumerate(order, 1):
    ser = ch.plots[0].series[k]
    e = mx[c]
    x_errbars(ser, [e["pct"] - e["lo"]], [e["hi"] - e["pct"]], col)
    ptxt = "p < .001" if e["p"] < .001 else ("p = " + f"{e['p']:.3f}".lstrip("0"))
    point_label(ser, 0, f"+{e['pct']:.1f}% ({ptxt})", 12, True, NAVY if c == "Physical" else INK)
    px, py = to_slide(gf, LAY, XR, YR, XR[0], k)
    t = tb(s, ML, py - Inches(0.17), px - ML - Inches(0.1), Inches(0.35), name=f"Effect label {c}")
    run(para(t, 0, PP_ALIGN.RIGHT), lab, 13, c == "Physical", INK if c == "Physical" else BODY)

rx = ML + Inches(4.85)
panel_title(s, rx, Inches(1.6), Inches(7.05), "Combined-score change, by skill assessment")
t = tb(s, rx, Inches(1.92), Inches(7.05), Inches(0.3), name="By-assessment p")
run(para(t, 0), "Physical vs Control: gridshot p = .001 · flicks p = .026 · microadjust p = .008 · tracking p = .009",
    11, False, MUTED)
column_chart(s, rx, Inches(2.1), Inches(7.05), Inches(3.7), ["Gridshot", "Flicks", "Microadjust", "Tracking"],
             [("Aim warm-up", (16.5, 7.9, 5.3, 20.6)), ("Breathing", (15.9, 5.6, 4.7, 13.6)),
              ("Physical warm-up", (20.2, 23.6, 7.4, 25.7))],
             [G_LIGHT, G_MID, NAVY], '+0"%"', vmin=0, vmax=30, legend=True, gap=60,
             name="Chart: by assessment", label_size=10)
pe = mx["Physical"]
cols3 = [
    (f"Model: physical +{pe['pct']:.1f}%. ", f"95% CI {pe['lo']:.0f}–{pe['hi']:.0f}%, p < .001; accuracy alone +12.6% (p = .001)."),
    ("Gridshot +20.2% (p = .001). ", "All improved; holds after correction (Holm p = .009)."),
    ("Flicks +23.6% (p = .026). ", "Ahead of breathing by 17.6% (p = .013)."),
]
cw3 = (BW - Inches(0.6)) / 3
for i, (b, txt) in enumerate(cols3):
    t = tb(s, ML + i * (cw3 + Inches(0.3)), Inches(5.95), cw3, Inches(0.75), name=f"Takeaway {i+1}")
    p = para(t, 0)
    run(p, b, 14, True, NAVY if i == 0 else INK)
    run(p, txt, 14)
t = tb(s, ML, Inches(6.72), BW, Inches(0.3), name="Physical line")
p = para(t, 0)
run(p, "Physical warm-up was most often each participant's best condition: ", 14, True, NAVY)
run(p, "6 of 9 on gridshot and flicks (p = .01), 5 of 9 on microadjust (p = .049).", 14, False, NAVY)
footer(s, 7)
note(s, "Left is a mixed model fitted to all 156 runs at once. It estimates each preparation's effect on "
        "the combined score, adjusting for the assessment and letting each participant have their own level. "
        "All three intervals sit right of zero; physical warm-up is highest at about 18 percent. Right: "
        "the same picture in each assessment. Physical is highest in all four, strongest on gridshot, plus "
        "20 percent with every participant improving. If asked: the conditions ran in a fixed order, so part "
        "of each gain may be learning across sittings. Model: log score by preparation and assessment, "
        "random intercept per participant. (~1.5 min)")

# ================================================================ 8. hypotheses revisited
s = new_slide()
heading(s, "Hypotheses · revisited", "How the mid-review predictions held up with 10 participants")
hyp = [
    ("Physical warm-up best on gridshot", "+20.2% (p = .001), all 9 improved; best for 6 of 9 (p = .01)",
     "Supported", "Heart rate stayed raised through play; arousal speeds fast, repeated movements"),
    ("Physical warm-up best on flicks", "+23.6% (p = .026); best for 6 of 9 (p = .01); ahead of breathing (p = .013)",
     "Supported", "One large planned movement gains most from raised arousal and warm muscles"),
    ("Aim warm-up helps all four (priming)", "Positive on all four, +5.3% to +20.6% (overall p = .044)",
     "Supported", "Rehearsing the movement removes start-of-session rustiness"),
    ("Breathing helps precision", "Microadjust hits more central for 9 of 10 participants (p = .016)",
     "Partly", "Calm state was produced (HRV up 10 of 10, p = .001); it improved where shots landed"),
]
cols_h = ["Prediction (mid review)", "With all 10 participants", "Verdict", "Why"]
widths = [3.05, 3.75, 1.2, 3.93]
top = Inches(1.6)
rh = 0.5
gt = s.shapes.add_table(len(hyp) + 1, 4, ML, top, Inches(sum(widths)), Inches(rh * (len(hyp) + 1)))
gt.name = "Hypotheses table"
tbl = gt.table
tbl.first_row = True
for j, wd in enumerate(widths):
    tbl.columns[j].width = Inches(wd)
for i in range(len(hyp) + 1):
    tbl.rows[i].height = Inches(rh)
VCOL = {"Supported": NAVY, "Partly": BODY}
for j, c in enumerate(cols_h):
    cell = tbl.cell(0, j)
    cell.fill.solid()
    cell.fill.fore_color.rgb = NAVY
    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    cell.margin_top = cell.margin_bottom = Inches(0.03)
    run(cell.text_frame.paragraphs[0], c, 13, True, WHITE)
for i, r in enumerate(hyp, 1):
    for j, v in enumerate(r):
        cell = tbl.cell(i, j)
        cell.fill.solid()
        cell.fill.fore_color.rgb = WHITE if i % 2 else CARD
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.margin_top = cell.margin_bottom = Inches(0.03)
        p = cell.text_frame.paragraphs[0]
        if j == 2:
            run(p, v, 12.5, True, VCOL[v])
        else:
            run(p, v, 12.5, j == 0, INK if j == 0 else BODY)

# module: which condition gave each participant their best accuracy
BEST = {  # participants whose best accuracy came under each condition (stats/out/dataset_runs_models.csv)
    "Gridshot":    {"Control": 1, "Aim": 0, "Breathing": 2, "Physical": 6},
    "Flicks":      {"Control": 1, "Aim": 2, "Breathing": 0, "Physical": 6},
    "Microadjust": {"Control": 1, "Aim": 3, "Breathing": 0, "Physical": 5},
    "Tracking":    {"Control": 1, "Aim": 4, "Breathing": 0, "Physical": 4},
}
my = Inches(4.2)
cw_ = Inches(7.6)
panel_title(s, ML, my, cw_, "Best condition for each participant, by accuracy")
cats = list(BEST)[::-1]
cd = CategoryChartData()
cd.categories = cats
names = [("Control", "Control"), ("Aim", "Aim warm-up"), ("Breathing", "Breathing"), ("Physical", "Physical warm-up")]
for key, lab in names:
    cd.add_series(lab, [BEST[c][key] for c in cats])
gf = s.shapes.add_chart(XL_CHART_TYPE.BAR_STACKED, ML, my + Inches(0.3), cw_, Inches(2.3), cd)
gf.name = "Chart: best condition per participant"
bc = gf.chart
style_chart(bc)
bc.value_axis.has_major_gridlines = False
bc.value_axis.visible = False
bc.value_axis.maximum_scale = 9
bc.category_axis.tick_labels.font.size = Pt(12)
bc.has_legend = True
bc.legend.position = XL_LEGEND_POSITION.TOP
bc.legend.include_in_layout = False
bc.legend.font.size = Pt(11)
bc.legend.font.color.rgb = BODY
plot = bc.plots[0]
plot.gap_width = 45
plot.overlap = 100
SEG = [RGBColor(0xDD, 0xE1, 0xE6), G_LIGHT, G_MID, NAVY]
for ser, col in zip(plot.series, SEG):
    fill(ser.format, col)
    ser.format.line.color.rgb = WHITE
    ser.format.line.width = Pt(1.5)
plot.has_data_labels = True
dl = plot.data_labels
dl.number_format = '0;;'
dl.number_format_is_linked = False
dl.position = XL_LABEL_POSITION.CENTER
dl.font.size, dl.font.bold, dl.font.name = Pt(12), True, FONT
dl.font.color.rgb = INK
pdl = plot.series[3].data_labels
pdl.show_value = True
pdl.number_format = '0;;'
pdl.number_format_is_linked = False
pdl.position = XL_LABEL_POSITION.CENTER
pdl.font.size, pdl.font.bold, pdl.font.name = Pt(12), True, FONT
pdl.font.color.rgb = WHITE

tx = ML + cw_ + Inches(0.5)
box(s, tx, my + Inches(0.3), W - ML - tx, Inches(2.3), CARD, shape=MSO_SHAPE.ROUNDED_RECTANGLE, name="Rank card")
t = tb(s, tx + Inches(0.3), my + Inches(0.45), W - ML - tx - Inches(0.6), Inches(2.1), name="Rank text")
p0 = para(t, 0)
run(p0, "ρ = 0.83", 34, True, NAVY)
run(p0, "   p = .003", 16, True, NAVY)
p = para(t, 1, after=6)
run(p, "Combined scores track Valorant rank", 15, True, INK)
p = para(t, 2, after=6)
run(p, "Accuracy alone does not (ρ −0.39 to 0.25). Same with only the 8 ranked participants "
       "(ρ = 0.84, p = .009).", 13)
p = para(t, 3)
run(p, "Gains from preparation were unrelated to rank.", 13, True, NAVY)
footer(s, 8)
note(s, "At the mid review I made predictions from the two pilot participants. With all ten: physical "
        "warm-up being best on the speed assessments held, and the aim routine helped on all four. "
        "Breathing made microadjust hits more central for nine of ten participants, so the calm state "
        "showed up in where shots landed. The chart shows, for each participant, which condition gave "
        "their best accuracy: physical warm-up is the most common winner in every assessment, well above "
        "the two in nine that chance would give. On the right: participants' combined scores track their "
        "Valorant rank, rho 0.83, while accuracy alone does not, and how much each gained was unrelated to "
        "rank. If asked about the revised aim-routine predictions: aim "
        "came second to physical on microadjust and tracking. If asked why physical might have come out "
        "on top: it was also the last sitting for every participant, so part of its lead could be "
        "practice; a counterbalanced order would separate the two. (~1.5 min)")

# ================================================================ 9. body and shot
s = new_slide()
heading(s, "Result 3 · Body and shot", "The body's state shows up in each shot")
gap3 = Inches(0.4)
pw = int((BW - 2 * gap3) / 3)
px0 = [ML + i * (pw + gap3) for i in range(3)]
cy, chh = Inches(2.2), Inches(3.25)

# (a) heartbeat timing
panel_title(s, px0[0], Inches(1.6), pw, "Hit rate by heartbeat quarter")
cd = CategoryChartData()
cd.categories = ["1st", "2nd", "3rd", "4th"]
cd.add_series("Hit rate", (91.3, 90.8, 90.3, 89.1))
gf = s.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, px0[0], cy, pw, chh, cd)
gf.name = "Chart: cardiac phase"
lc = gf.chart
style_chart(lc)
lc.has_legend = False
ser = lc.plots[0].series[0]
ser.smooth = False
ser.format.line.color.rgb = NAVY
ser.format.line.width = Pt(2.5)
ser.marker.style = XL_MARKER_STYLE.CIRCLE
ser.marker.size = 9
fill(ser.marker.format, NAVY)
labels(lc.plots[0], '0.0"%"', 12, True)
lc.plots[0].data_labels.position = XL_LABEL_POSITION.ABOVE
lc.value_axis.minimum_scale, lc.value_axis.maximum_scale = 88, 92
lc.value_axis.major_unit = 1
lc.value_axis.tick_labels.number_format = '0"%"'
lc.value_axis.tick_labels.number_format_is_linked = False
axis_title(lc.category_axis, "Quarter of the beat, from the R-peak")
caption(s, px0[0], Inches(5.6), pw, Inches(1.2), "+1.7 points ",
        "for shots within 300 ms after a beat (8 of 10 participants, p = .008). 10,032 shots, beats from the raw ECG.")

# (b) hit placement distribution (gridshot)
pl = MODELS["placement"]
panel_title(s, px0[1], Inches(1.6), pw, "Gridshot: where hits land in the target")
cd = CategoryChartData()
cd.categories = [f"{int(round(r * 100))}" for r in pl["r"]]
for c in ["Control", "Breathing", "Physical"]:
    cd.add_series({"Physical": "Physical warm-up"}.get(c, c), pl["gridshot"][c])
gf = s.shapes.add_chart(XL_CHART_TYPE.LINE, px0[1], cy, pw, chh, cd)
gf.name = "Chart: hit placement"
lc = gf.chart
style_chart(lc)
lc.has_legend = True
lc.legend.position = XL_LEGEND_POSITION.TOP
lc.legend.include_in_layout = False
lc.legend.font.size = Pt(10)
lc.legend.font.color.rgb = BODY
for ser, (col, wd, dash) in zip(lc.plots[0].series, [(MUTED, 1.75, True), (G_MID, 2.25, False), (NAVY, 2.75, False)]):
    ser.smooth = False
    ser.format.line.color.rgb = col
    ser.format.line.width = Pt(wd)
    if dash:
        ser.format.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    ser.marker.style = XL_MARKER_STYLE.NONE
lc.value_axis.minimum_scale, lc.value_axis.maximum_scale = 0, 100
lc.value_axis.major_unit = 25
lc.value_axis.tick_labels.number_format = '0"%"'
lc.value_axis.tick_labels.number_format_is_linked = False
lc.category_axis.tick_labels.font.size = Pt(10)
axis_title(lc.category_axis, "Distance from centre, % of radius")
axis_title(lc.value_axis, "Share of hits within")
g = pl["gridshot"]
caption(s, px0[1], Inches(5.6), pw, Inches(1.2), "More central hits. ",
        f"Inside half the radius: {g['Control'][4]:.0f}% at Control, {g['Breathing'][4]:.0f}% after "
        f"breathing, {g['Physical'][4]:.0f}% after physical warm-up (p ≤ .023).")

# (c) torso movement vs flick score
tm = MODELS["torso"]
panel_title(s, px0[2], Inches(1.6), pw, "Model: torso movement vs flick score")
lo_x, hi_x = 5, 11
series = [
    dict(name="fit", x=[lo_x, hi_x], y=[tm["a"] + tm["b"] * lo_x, tm["a"] + tm["b"] * hi_x],
         kind="line", color=G_MID, width=2, dash=True),
    dict(name="Participants", x=tm["move"], y=tm["score"], color=NAVY, size=10),
]
gf, ch = xy_chart(s, px0[2], cy, pw, chh, series, (lo_x, hi_x), (2, 5), 1, 1, "0", "0.0",
                  name="Chart: torso vs flicks")
axis_title(ch.category_axis, "Torso movement while flicking (mg)")
axis_title(ch.value_axis, "Flick score (bits/s)")
caption(s, px0[2], Inches(5.6), pw, Inches(1.2), "Stiller torso, better flicks. ",
        f"Each extra mg costs {-tm['b']:.2f} bits/s (R² = {tm['r2']:.2f}, p = {tm['p']:.3f}; "
        f"ρ = {tm['rho']:.2f}). One dot per participant.".replace("-", "−").replace("p = 0.", "p = ."))
footer(s, 9)
note(s, "Three things the chest strap and shot logs let me see in individual shots. Left: shots fired "
        "in the first quarter of the heartbeat hit more often than those late in the cycle, in eight of "
        "ten participants. This is exploratory; a smooth logistic model of the same data points the same way "
        "but is weaker (p = .15). Middle: after breathing and the physical warm-up, gridshot hits land "
        "closer to the centre: the curves rise earlier. Right: a simple regression across participants: the "
        "more a participant's torso moves while flicking, the lower their flick score; torso movement "
        "explains about two thirds of the difference between participants. (~1.5 min)")

# ================================================================ 10. research behind the work
s = new_slide()
heading(s, "Research behind this work", "How our results carry earlier research into esports")
refs10 = [
    ("Lehrer et al., 2000", "Breathing at ~6/min maximises heart-rate variability",
     "Our breathing protocol; HRV rose in 10 of 10 sittings (p = .001)", "Design basis"),
    ("Fitts, 1954; Looser et al., 2005", "Time to hit grows with target difficulty; holds in FPS games",
     "Flick score (Fitts' throughput); our flicks fit it (R² = 0.97, p < .001)", "Design basis"),
    ("Adams, 1961", "Rehearsing a skill removes start-of-session rustiness",
     "Aim routine improved all four skill assessments (p = .044)", "Design basis"),
    ("de Las Heras et al., 2020", "Brief intense exercise before play improved League of Legends performance",
     "Same direction in FPS aim, within the same participants (p < .001)", "Esports agrees"),
    ("Mancı et al., 2024", "A sprint exercise bout improved Valorant performance",
     "Physical warm-up gave the largest gain, +17.6% (p < .001)", "Esports agrees"),
    ("Warburton et al., 2023", "Aim-trainer measures mark real FPS skill",
     "Our combined scores track Valorant rank (ρ = 0.83, p = .003)", "Esports agrees"),
    ("Lambourne & Tomporowski, 2010", "Exercise-induced arousal speeds cognitive performance",
     "Heart rate raised in play (p = .006); same flick 109 ms faster (p < .001)", "Into esports"),
    ("Molinero-Martín et al., 2026", "Higher vagal tone goes with precision in Olympic shooting",
     "Vagal activity rose (p = .036); microadjust hits more central (p = .016)", "Into esports"),
    ("Gallicchio et al., 2019", "Biathlon shot accuracy varies with heartbeat phase",
     "Shots just after a heartbeat hit 1.7 points more often (p = .008)", "Into esports"),
    ("Mononen et al., 2007", "Postural balance relates to rifle shooting accuracy",
     "Stiller torso, better flicks (ρ = −0.76, p = .011)", "Into esports"),
]
cols_h = ["Study", "What it found", "What it supports in our work", "Role"]
widths = [2.75, 3.7, 4.13, 1.35]
top = Inches(1.55)
rh = 0.44
gt = s.shapes.add_table(len(refs10) + 1, 4, ML, top, Inches(sum(widths)), Inches(rh * (len(refs10) + 1)))
gt.name = "Research table"
tbl = gt.table
tbl.first_row = True
for j, wd in enumerate(widths):
    tbl.columns[j].width = Inches(wd)
for i in range(len(refs10) + 1):
    tbl.rows[i].height = Inches(rh)
RCOL = {"Design basis": MUTED, "Esports agrees": BODY, "Into esports": NAVY}
for j, c in enumerate(cols_h):
    cell = tbl.cell(0, j)
    cell.fill.solid()
    cell.fill.fore_color.rgb = NAVY
    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    cell.margin_top = cell.margin_bottom = Inches(0.03)
    run(cell.text_frame.paragraphs[0], c, 12.5, True, WHITE)
for i, r in enumerate(refs10, 1):
    for j, v in enumerate(r):
        cell = tbl.cell(i, j)
        cell.fill.solid()
        cell.fill.fore_color.rgb = WHITE if i % 2 else CARD
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.margin_top = cell.margin_bottom = Inches(0.02)
        p = cell.text_frame.paragraphs[0]
        if j == 3:
            run(p, v, 11.5, True, RCOL[v])
        else:
            run(p, v, 11.5, j == 0, INK if j == 0 else BODY)
t = tb(s, ML, Inches(6.5), BW, Inches(0.4), name="Research takeaway")
p = para(t, 0)
run(p, "Our contribution: ", 14, True, NAVY)
run(p, "these sport and lab findings, tested in esports aiming, in the same participants, with the body measured.", 14)
footer(s, 10)
note(s, "To close, the research this work stands on. Three papers shaped the design: resonance breathing "
        "at six per minute, Fitts' law for scoring flicks, and warm-up decrement for the aim routine. Three "
        "esports and aim-trainer studies agree with what we found: exercise before play helped League of "
        "Legends and Valorant players, and aim-trainer measures reflect real FPS skill, as our scores "
        "track Valorant rank. And four findings from sport and the lab now carry into esports aiming: "
        "exercise arousal speeds performance, vagal tone goes with precision, shot accuracy depends on the "
        "heartbeat, and a steadier body aims better. So, does pre-game preparation change how well FPS gamers "
        "aim? Yes: it changes the body, and the body shows up in the aim. Thank you. (~1 min)")

prs.save(OUT)
print("wrote", OUT)
