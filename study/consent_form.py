#!/usr/bin/env python3
"""Generate the Informed Consent Form (ICF) as a PDF.

    python study/consent_form.py

Structure follows the Biosignal Analysis Group's ICF template: a cover page,
PART I as an Information Sheet of sixteen numbered sections, and PART II as the
Certificate of Consent. The content is this project's.

The form is generated rather than hand-edited so that it stays in step with the
study it describes: the conditions and scenarios come from app/export.py, which
is the one place they are defined. Add a condition there and this form is out of
date until it is re-run -- which is the point.

Nothing from the template's own study is carried over. In particular the SERB
grant number and the co-investigators on the template belong to the sEMG
project, not to this one, and putting either on this form would be a claim about
funding and supervision that is not true.
"""

from __future__ import annotations

import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "app"))

from export import SCENARIOS, WARMUP_CONDITIONS          # noqa: E402

from pypdf import PdfReader, PdfWriter                  # noqa: E402
from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT     # noqa: E402
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet  # noqa: E402
from reportlab.platypus import (ListFlowable, ListItem,  # noqa: E402
                                PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer)

OUT = os.path.join(HERE, "Informed_Consent_Form.pdf")

#: PART II is not typeset here. The existing Certificate of Consent is appended
#: page-for-page, exactly as it stands, so the signature block participants sign
#: is the one that was already approved rather than a retyped copy of it.
CERTIFICATE_PDF = os.path.join(ROOT, "Consent certificate form.pdf")

GROUP = ("Biosignal Analysis Group, Indian Institute of Information "
         "Technology, Sri City, Chittoor")
INSTITUTE = "Indian Institute of Information Technology, Sri City"
STUDY_TITLE = "Preparation Effects on FPS Gamers"

PI_NAME = "Dr. Anish Chand Turlapaty"
PI_ROLE = "Associate Professor"
PI_EMAIL = "anish.turlapaty@iiits.in"

STUDENT_NAME = "M. Mokshagna"
STUDENT_EMAIL = "mokshagna.m24@iiits.in"

#: Blank prints "None". This project has no external funding; the template's
#: SERB grant belongs to the sEMG study and is deliberately not inherited.
SPONSOR = ""

#: Optional. When set, the reference number is shown in parentheses in
#: section 16. Blank matches the group template, which names the committee
#: without a reference number.
ETHICS_REF = ""

#: How far above their own resting heart rate a participant marches to, as a
#: percentage band. Set against the resting measurement taken at the start of
#: that same session rather than against an age formula: 220-minus-age is a
#: population average that can be off by 10-12 bpm for an individual, and it
#: says nothing about the state the person actually turned up in.
#:
#: Note that a percentage of resting has no ceiling. At this band a participant
#: whose resting rate is genuinely 70-85 lands around 100-125 bpm, which is
#: moderate; one who arrives agitated and measures 105 lands above 150, which
#: is not. Section 10 calls this moderate exertion, so the baseline has to be a
#: real one for that description to stay true.
HR_TARGET_PCT_LOW, HR_TARGET_PCT_HIGH = 45, 50

#: Inclusion age range. The physical condition needs an age anyway, to compute
#: the target heart rate.
AGE_LOW, AGE_HIGH = 18, 40

EN = "–"

# Typography lifted from PART II so the two halves read as one document. The
# Certificate of Consent is a Google Docs export: Times New Roman at 12 pt on a
# 15.869 pt line, 1 inch margins, US Letter. Its own measurements, not a guess
# -- the sizes in its content stream are 16 and 18.666, scaled by the 0.75
# transform it applies to everything.
BODY_FONT = "Times-Roman"
BOLD_FONT = "Times-Bold"
BODY_SIZE = 12.0
BODY_LEADING = 15.869
HEAD_SIZE = 14.0
HEAD_LEADING = 18.513
MARGIN = 72.0                       # 1 inch, as PART II uses

#: SimpleDocTemplate puts a 6 pt padding inside the frame, so a 72 pt margin
#: lands text at 78 and PART I sits 6 pt narrower than PART II. Take it back
#: out of the margin so both halves start on the same vertical.
FRAME_PAD = 6.0

#: PART II's alignment could not be read back reliably from its content stream.
#: Justified reads better in a long information sheet; set TA_LEFT to match a
#: plain Google Docs default if the printed pair looks wrong side by side.
BODY_ALIGN = TA_JUSTIFY


def styles():
    ss = getSampleStyleSheet()
    body = ParagraphStyle(
        "body", parent=ss["Normal"], fontName=BODY_FONT, fontSize=BODY_SIZE,
        leading=BODY_LEADING, alignment=BODY_ALIGN, spaceAfter=BODY_LEADING)
    return {
        "group": ParagraphStyle("group", parent=body, fontName=BOLD_FONT,
                                fontSize=BODY_SIZE, leading=BODY_LEADING,
                                alignment=1, spaceAfter=BODY_LEADING),
        "doctitle": ParagraphStyle("doctitle", parent=body,
                                   fontName=BOLD_FONT, fontSize=HEAD_SIZE,
                                   leading=HEAD_LEADING, alignment=1,
                                   spaceAfter=HEAD_LEADING),
        "part": ParagraphStyle("part", parent=body, fontName=BOLD_FONT,
                               fontSize=HEAD_SIZE, leading=HEAD_LEADING,
                               alignment=TA_LEFT, spaceBefore=0,
                               spaceAfter=HEAD_LEADING),
        "h": ParagraphStyle("h", parent=body, fontName=BOLD_FONT,
                            fontSize=BODY_SIZE, leading=BODY_LEADING,
                            alignment=TA_LEFT, spaceBefore=BODY_LEADING,
                            spaceAfter=BODY_LEADING / 2.0),
        "h2": ParagraphStyle("h2", parent=body, fontName=BOLD_FONT,
                             fontSize=BODY_SIZE, leading=BODY_LEADING,
                             alignment=TA_LEFT, spaceBefore=BODY_LEADING / 2.0,
                             spaceAfter=BODY_LEADING / 3.0, leftIndent=18),
        "body": body,
        "indent": ParagraphStyle("indent", parent=body, leftIndent=18),
        "field": ParagraphStyle("field", parent=body, alignment=TA_LEFT,
                                spaceAfter=BODY_LEADING / 2.0),
        "sig": ParagraphStyle("sig", parent=body, alignment=TA_LEFT,
                              spaceAfter=BODY_LEADING),
    }


def bullets(items, st):
    # No ``value`` on the items: setting it overrides the list's own bullet and
    # prints whatever string it is given, literally.
    return ListFlowable(
        [ListItem(Paragraph(t, st["body"]), leftIndent=18) for t in items],
        bulletType="bullet", start="•", leftIndent=18,
        # Without these the bullet pulls in Helvetica and ZapfDingbats, and
        # PART I stops being a pure Times document.
        bulletFontName=BODY_FONT, bulletFontSize=BODY_SIZE,
        spaceAfter=BODY_LEADING / 2.0)


def cover(st):
    f = [Paragraph(GROUP, st["group"]),
         Paragraph("Informed Consent Form", st["doctitle"])]
    f.append(Paragraph(
        "This Informed Consent Form (ICF) is for the participants who attend "
        "the %s (Biosignal Analysis Group), and who we are inviting to "
        "participate in research. The title of our research project is "
        "<b>%s</b>." % (INSTITUTE, STUDY_TITLE), st["body"]))
    f.append(Spacer(1, 10))

    rule = "______________________________"
    for label, value in (
            ("Name of Principal Investigator", PI_NAME),
            ("Signature of Principal Investigator", rule),
            ("Name of Student Investigator", STUDENT_NAME),
            ("Signature of Student Investigator", rule),
            ("Name of Sponsor", SPONSOR or "None"),
            ("Name of Proposal", STUDY_TITLE)):
        f.append(Paragraph("[%s] %s" % (label, value), st["field"]))

    f.append(Spacer(1, 6))
    f.append(Paragraph("This Informed Consent Form has two parts:",
                       st["body"]))
    f.append(bullets([
        "Information Sheet (to share information about the research with you)",
        "Certificate of Consent (for signatures if you agree to take part)",
    ], st))
    f.append(Paragraph(
        "You will be given a copy of the full Informed Consent Form.",
        st["body"]))
    return f


def information_sheet(st):
    scen = ", ".join(SCENARIOS)
    conds = list(WARMUP_CONDITIONS)
    f = [PageBreak(), Paragraph("PART I: Information Sheet", st["part"])]

    # -- 1 ---------------------------------------------------------------
    f.append(Paragraph("1. Introduction", st["h"]))
    f.append(Paragraph(
        "I am %s, a student at the %s, carrying out this research under the "
        "supervision of %s, %s. We are doing research on how different kinds "
        "of preparation before play affect aiming performance in first-person "
        "shooter (FPS) tasks, and whether those effects can be seen in heart "
        "rate and heart rate variability."
        % (STUDENT_NAME, INSTITUTE, PI_NAME, PI_ROLE), st["body"]))
    f.append(Paragraph(
        "I am going to give you information and invite you to be part of this "
        "research. You do not have to decide today whether or not you will "
        "participate. Before you decide, you can talk to anyone you feel "
        "comfortable with about the research. There may be some words that you "
        "do not understand. Please ask me to stop as we go through the "
        "information and I will take time to explain. If you have any "
        "questions, you can ask them later at any time.", st["body"]))

    # -- 2 ---------------------------------------------------------------
    f.append(Paragraph("2. Purpose of the research", st["h"]))
    f.append(Paragraph(
        "Players commonly warm up before playing, but there is little evidence "
        "about which kinds of preparation actually help. The purpose of this "
        "research is to compare several common preparation strategies %s quiet "
        "rest, paced breathing, an aim warmup, a light physical warmup, and "
        "listening to music %s and to measure their effect on aiming "
        "performance. At the same time we record heart rate and heart rate "
        "variability from a chest strap, so that any change in performance can "
        "be examined alongside the change in physiological state that the "
        "preparation produced." % (EN, EN), st["body"]))
    f.append(Paragraph(
        "Aiming performance is measured in FPSci (First Person Science), an "
        "open-source aim-training application built for research use.",
        st["body"]))

    # -- 3 ---------------------------------------------------------------
    f.append(Paragraph("3. Objectives of the research", st["h"]))
    f.append(Paragraph("The principal objectives of the project are:",
                       st["body"]))
    f.append(bullets([
        "To build a dataset pairing FPSci aiming performance with "
        "simultaneously recorded heart rate and ECG across %d preparation "
        "conditions." % len(conds),
        "To quantify the effect of each preparation condition on aiming "
        "performance, relative to a rested control condition.",
        "To test whether changes in heart rate and heart rate variability "
        "account for any differences in performance between conditions.",
        "To establish whether each preparation produced the physiological "
        "change it is intended to produce, rather than assuming it did.",
    ], st))

    # -- 4 ---------------------------------------------------------------
    f.append(Paragraph("4. Type of Research Intervention", st["h"]))
    f.append(Paragraph(
        "This research does not involve any injection, any medication, or any "
        "invasive procedure of any kind. A Polar H10 heart rate chest strap is "
        "worn around the chest, below the sternum, and is fitted and removed "
        "by you. The interventions themselves are behavioural: sitting quietly, "
        "breathing at a set pace, an aim-training routine, marching in place, "
        "or listening to music.", st["body"]))
    f.append(Paragraph(
        "The computer screen is recorded, with audio, for the whole of every "
        "session. In addition, during the Breathing session only, a camera "
        "records you while you carry out the paced breathing, so that the "
        "breathing actually performed can be checked against the breathing "
        "that was asked for. You will be shown where the camera is pointed "
        "before that session begins.", st["body"]))

    # -- 5 ---------------------------------------------------------------
    f.append(Paragraph("5. Participant Selection", st["h"]))
    f.append(Paragraph(
        "Participants are selected irrespective of their race and gender.",
        st["body"]))
    f.append(Paragraph("5.1. Inclusion criteria", st["h2"]))
    f.append(Paragraph(
        "Healthy adults between the ages of %d and %d who can voluntarily "
        "express their intent to participate, who have normal or "
        "corrected-to-normal vision, and who are able to use a mouse and "
        "keyboard comfortably." % (AGE_LOW, AGE_HIGH), st["indent"]))
    f.append(Paragraph("5.2. Exclusion criteria", st["h2"]))
    f.append(Paragraph(
        "The following people are excluded from the physical warmup session, "
        "and may take part in the remaining sessions only if they wish to:",
        st["indent"]))
    f.append(bullets([
        "Anyone with a known heart condition, or who experiences chest pain "
        "on exertion.",
        "Anyone who has been advised by a doctor to avoid moderate exercise.",
        "Anyone recovering from an injury or illness that would make moderate "
        "exercise unsafe.",
    ], st))
    f.append(Paragraph(
        "The following people are excluded from the study as a whole:",
        st["indent"]))
    f.append(bullets([
        "Anyone with a respiratory condition that slow, paced breathing could "
        "aggravate.",
        "Anyone with an injury affecting the hand, wrist or shoulder that "
        "would make repeated mouse use uncomfortable.",
        "Anyone with a skin condition at the site where the chest strap is "
        "worn.",
    ], st))

    # -- 6 ---------------------------------------------------------------
    f.append(Paragraph("6. Voluntary Participation", st["h"]))
    f.append(Paragraph(
        "Your participation in this research is entirely voluntary. It is your "
        "choice whether to participate or not. You may change your mind later "
        "and stop participating even if you agreed to participate earlier. You "
        "may also decline any individual session, including the physical "
        "warmup session, and still take part in the others.", st["body"]))

    # -- 7 ---------------------------------------------------------------
    f.append(Paragraph("7. Procedures and Protocol", st["h"]))
    f.append(Paragraph(
        "You will complete %d sessions, one for each preparation condition "
        "(%s), each on a separate day with at least 48 hours between sessions. "
        "Each session runs as follows:"
        % (len(conds), ", ".join(conds)), st["body"]))
    f.append(bullets([
        "You fit the chest strap and wear it for the whole session.",
        "You sit quietly for two minutes. This is recorded as your resting "
        "baseline for that day, and everything else in the session is compared "
        "against it.",
        "You carry out the preparation activity assigned to that session.",
        "You play four short FPSci aiming tasks %s %s %s of about one minute "
        "each." % (EN, scen, EN),
        "After each task, an on-screen prompt asks whether that run should be "
        "submitted. If you answer No, the run is discarded and is not used in "
        "the research. This choice is yours and is not questioned.",
    ], st))
    f.append(Paragraph("The preparation activities are:", st["body"]))
    f.append(bullets([
        "<b>Control:</b> you remain seated quietly, doing nothing in "
        "particular.",
        "<b>Breathing:</b> about five minutes of paced breathing at roughly "
        "six breaths per minute, following a timing cue.",
        "<b>Aim warmup:</b> a short aim-training routine before the recorded "
        "tasks begin.",
        "<b>Physical warmup:</b> you march in place until your heart rate "
        "reaches a moderate target, continue marching for five minutes after "
        "reaching it, then sit for 90 seconds before you begin playing. The "
        "target is worked out from your own resting heart rate, measured in "
        "the first two minutes of that same session, and is %d to %d%% above "
        "it. It is therefore set against how you are on the day rather than "
        "against an average for your age. Your heart rate is watched on screen "
        "throughout, and you may stop at any point."
        % (HR_TARGET_PCT_LOW, HR_TARGET_PCT_HIGH),
        "<b>Music:</b> you listen to music before the recorded tasks begin.",
    ], st))
    f.append(Paragraph(
        "The following is recorded during each session: heart rate, "
        "beat-to-beat intervals, raw ECG and chest movement from the strap; "
        "from the game, your shots, hits, accuracy, reaction and movement "
        "times, and a frame-by-frame record of your mouse movement; and a "
        "recording of the computer screen with audio. During the Breathing "
        "session a camera also records you while you breathe.", st["body"]))

    # -- 8 ---------------------------------------------------------------
    f.append(Paragraph("8. Duration", st["h"]))
    f.append(Paragraph(
        "Each session takes about 20 to 30 minutes in total, including fitting "
        "the strap, the two-minute baseline, the preparation activity, and "
        "roughly six minutes of play. The physical warmup session is the "
        "longest, because the time taken to reach the target heart rate varies "
        "from person to person. Across the whole study, %d sessions on "
        "separate days are required." % len(conds), st["body"]))

    # -- 9 ---------------------------------------------------------------
    f.append(Paragraph("9. Side Effects", st["h"]))
    f.append(Paragraph(
        "This procedure can rarely have unwanted effects. The ones that have "
        "been anticipated are:", st["body"]))
    f.append(bullets([
        "Mild skin irritation where the chest strap is worn. This usually "
        "disappears on its own shortly after the strap is removed.",
        "Light-headedness or tingling in the hands during the paced breathing, "
        "which passes as soon as you return to breathing normally.",
        "Temporary breathlessness, tiredness or mild muscle soreness after the "
        "physical warmup.",
        "Eye, wrist or hand fatigue from focused screen time and repeated "
        "mouse movement.",
    ], st))
    f.append(Paragraph(
        "It is possible that there may be effects we are not aware of. You "
        "will be asked how you are feeling during each session, and any "
        "unwanted effect should be reported so that it can be recorded.",
        st["body"]))

    # -- 10 --------------------------------------------------------------
    f.append(Paragraph("10. Risks", st["h"]))
    f.append(Paragraph(
        "By participating in this research project the possibility of "
        "complication is low. Four of the five sessions involve no physical "
        "exertion at all.", st["body"]))
    f.append(Paragraph(
        "The physical warmup session is the one that carries real risk and "
        "should be considered carefully. Marching in place until your heart "
        "rate is %d to %d%% above your own resting rate is moderate exertion. "
        "<b>Please do not take part in that session if you have a "
        "heart condition, experience chest pain on exertion, have been advised "
        "by a doctor to avoid moderate exercise, or are recovering from an "
        "injury or illness that would make it unsafe.</b> Stop immediately and "
        "tell the researcher if you feel chest pain, dizziness, faintness or "
        "nausea at any point. Declining that one session does not affect your "
        "participation in the rest of the study."
        % (HR_TARGET_PCT_LOW, HR_TARGET_PCT_HIGH), st["body"]))

    # -- 11 --------------------------------------------------------------
    f.append(Paragraph("11. Benefits and Reimbursements", st["h"]))
    f.append(Paragraph(
        "There may not be any direct benefit for you, but your participation "
        "is likely to help us answer the research question, and research "
        "communities and players are likely to benefit from the result. You "
        "will not be given any money or gifts to take part in this research.",
        st["body"]))

    # -- 12 --------------------------------------------------------------
    f.append(Paragraph("12. Confidentiality", st["h"]))
    f.append(Paragraph(
        "The information that we collect from this project will be kept "
        "confidential. You are assigned a participant code, for example P01, "
        "and that code is what identifies your data. Your name is recorded "
        "once, in a register kept by the researcher, which links the code to "
        "you so that your sessions can be kept together across days. Only the "
        "participant code is used in any reported or published result; your "
        "name will not appear in any of them.", st["body"]))
    f.append(Paragraph(
        "This means the data is pseudonymised rather than fully anonymous: for "
        "as long as the register exists, the researcher can tell which "
        "recordings are yours. That is also what makes it possible to honour a "
        "request to withdraw your data after the fact. The data is stored on "
        "the researcher's own machine and is accessible only to the research "
        "team.", st["body"]))
    f.append(Paragraph(
        "The screen recordings, and the camera recording made during the "
        "Breathing session, are an exception to the above and you should be "
        "aware of it before agreeing. A recording of you cannot be reduced to "
        "a participant code the way a heart rate or an accuracy score can: it "
        "shows you, and anyone who sees it can tell who it is. These "
        "recordings are used only by the research team, to check that each "
        "session ran as intended. They are not published, not shown outside "
        "the research team, and not shared with anyone else. If you would "
        "prefer not to be recorded on camera, say so and the Breathing session "
        "will be run without it.", st["body"]))
    f.append(Paragraph(
        "The recordings include raw ECG. ECG is a medical-grade signal, but it "
        "is collected here only as a measure of heart rhythm for research. It "
        "is not reviewed by a clinician, and no clinical interpretation of any "
        "kind is offered or implied. Nothing in this study is a health "
        "assessment, and no result from it should be treated as one.",
        st["body"]))

    # -- 13 --------------------------------------------------------------
    f.append(Paragraph("13. Statistical analysis of data", st["h"]))
    f.append(Paragraph(
        "For each run and each individual trial, aiming measures (accuracy, "
        "reaction time, movement time, angular error, path efficiency and "
        "related measures) are paired with heart rate measures computed over "
        "the same window of time: mean heart rate, and the standard heart rate "
        "variability measures SDNN, RMSSD and pNN50. Each of these is also "
        "expressed as a change relative to your resting baseline for that day, "
        "so that a participant is compared against themselves rather than "
        "against other participants.", st["body"]))
    f.append(Paragraph(
        "Conditions are then compared with one another using summary "
        "statistics and standard significance tests. Results are reported at "
        "the level of conditions and groups, never as a profile of an "
        "individual participant.", st["body"]))

    # -- 14 --------------------------------------------------------------
    f.append(Paragraph("14. Sharing the Results", st["h"]))
    f.append(Paragraph(
        "The knowledge that we get from this research will be shared with you "
        "before it is made more widely available. The results form part of a "
        "bachelor's thesis at the %s and may be published so that other "
        "interested people may learn from the research. Confidential "
        "information will not be shared, and nothing identifying an individual "
        "participant will be published." % INSTITUTE, st["body"]))

    # -- 15 --------------------------------------------------------------
    f.append(Paragraph("15. Right to Refuse or withdraw", st["h"]))
    f.append(Paragraph(
        "You do not have to take part in this research if you do not wish to "
        "do so, and you may refuse to take part. You may stop participating in "
        "the research at any time that you wish, without losing any of your "
        "rights. You may also ask that the data already collected from you be "
        "deleted, at any point up until the results are written up.",
        st["body"]))

    # -- 16 --------------------------------------------------------------
    f.append(Paragraph("16. Whom to Contact", st["h"]))
    f.append(Paragraph(
        "If you have any questions you may ask them now or later, or even "
        "after the study has started. If you wish to ask questions later, you "
        "may contact any of the following people:", st["body"]))
    f.append(bullets([
        "%s, %s, %s %s %s" % (PI_NAME, PI_ROLE, INSTITUTE, EN, PI_EMAIL),
        "%s, Student Investigator, %s %s %s"
        % (STUDENT_NAME, INSTITUTE, EN, STUDENT_EMAIL),
    ], st))
    # Wording as it stands in the group's template. ETHICS_REF only adds the
    # reference number in parentheses; leaving it blank matches the template.
    f.append(Paragraph(
        "This proposal has been reviewed and approved by IIITS Institutional "
        "Ethical Committee%s, which is a committee whose task is to make sure "
        "that research participants are protected from harm. If you wish to "
        "find out more about the Committee, contact IEC@iiits.in."
        % (" (reference %s)" % ETHICS_REF if ETHICS_REF else ""), st["body"]))
    return f


def build():
    st = styles()
    return cover(st) + information_sheet(st)


def main():
    if not os.path.exists(CERTIFICATE_PDF):
        print("PART II not found: %s" % CERTIFICATE_PDF)
        return 1
    part2 = PdfReader(CERTIFICATE_PDF)

    # Match PART II's page size rather than assuming A4, so the merged document
    # prints as one size. This changes only the pages generated here.
    box = part2.pages[0].mediabox
    pagesize = (float(box.width), float(box.height))

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=pagesize,
        leftMargin=MARGIN - FRAME_PAD, rightMargin=MARGIN - FRAME_PAD,
        topMargin=MARGIN - FRAME_PAD, bottomMargin=MARGIN - FRAME_PAD,
        title="Informed Consent Form", author=STUDENT_NAME,
        subject=STUDY_TITLE)
    doc.build(build())
    buf.seek(0)

    writer = PdfWriter()
    part1 = PdfReader(buf)
    for page in part1.pages:
        writer.add_page(page)
    for page in part2.pages:
        writer.add_page(page)
    with open(OUT, "wb") as fh:
        writer.write(fh)

    print("wrote %s" % OUT)
    print("  PART I  %d pages generated at %.0f x %.0f pt"
          % (len(part1.pages), pagesize[0], pagesize[1]))
    print("  PART II %d pages appended unchanged from %s"
          % (len(part2.pages), os.path.basename(CERTIFICATE_PDF)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
