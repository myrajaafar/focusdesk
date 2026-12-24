"""Generate FocusDesk-Report.docx (the project report) from structured content.

Run:  python make_report.py
Output: FocusDesk-Report.docx
"""

import os
import re

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = os.path.dirname(os.path.abspath(__file__))
SHOTS = os.path.join(ROOT, "docs", "screenshots")
OUT = os.path.join(ROOT, "FocusDesk-Report.docx")

PINE = "1E4D3B"
PINE_DARK = "143D2B"
INK = "1C2320"
INK_SOFT = "5C665F"
LINE = "DCE2DB"
NOTE_BG = "F2F6F3"
ZEBRA = "F4F6F3"

# ---------------------------------------------------------------- helpers


def _shade(el_pr, fill):
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    el_pr.append(shd)


def add_rich(par, text, size=None, font=None, color=None):
    """Add text to a paragraph, honouring **bold**, *italic* and `code`."""
    parts = re.split(r"(\*\*.+?\*\*|`[^`]+`|\*[^*]+?\*)", text)
    for part in parts:
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            run = par.add_run(part[2:-2])
            run.bold = True
        elif part.startswith("`") and part.endswith("`") and len(part) > 2:
            run = par.add_run(part[1:-1])
            run.font.name = "Consolas"
            run.font.size = Pt((size or 11) - 1.5)
            continue
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            run = par.add_run(part[1:-1])
            run.italic = True
        else:
            run = par.add_run(part)
        if size:
            run.font.size = Pt(size)
        if font:
            run.font.name = font
        if color:
            run.font.color.rgb = RGBColor.from_string(color)
    return par


def set_borders(table, color=LINE, size="4"):
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), size)
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), color)
        borders.append(el)
    tbl_pr.append(borders)


def repeat_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    el.set(qn("w:val"), "true")
    tr_pr.append(el)


def cell_text(cell, text, *, bold=False, white=False, size=9.5, align=None):
    par = cell.paragraphs[0]
    if align is not None:
        par.alignment = align
    par.paragraph_format.space_before = Pt(2)
    par.paragraph_format.space_after = Pt(2)
    if bold and not ("**" in text or "*" in text or "`" in text):
        run = par.add_run(text)
        run.bold = True
        run.font.size = Pt(size)
        run.font.name = "Segoe UI"
        if white:
            run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        return
    add_rich(par, text, size=size, font="Segoe UI",
             color="FFFFFF" if white else None)
    if white:
        for run in par.runs:
            run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
            run.bold = True


def make_table(doc, headers, rows, widths, merges=(), zebra=True):
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = "Table Grid"
    table.autofit = False
    set_borders(table)

    for c, (head, width) in enumerate(zip(headers, widths)):
        cell = table.cell(0, c)
        cell.width = Cm(width)
        _shade(cell._tc.get_or_add_tcPr(), PINE)
        cell_text(cell, head, bold=True, white=True)
    repeat_header(table.rows[0])

    for r, row in enumerate(rows, start=1):
        for c, (value, width) in enumerate(zip(row, widths)):
            cell = table.cell(r, c)
            cell.width = Cm(width)
            if zebra and r % 2 == 0:
                _shade(cell._tc.get_or_add_tcPr(), ZEBRA)
            cell_text(cell, value)

    for r1, c1, r2, c2 in merges:
        merged = table.cell(r1, c1).merge(table.cell(r2, c2))
        merged.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        for extra in list(merged.paragraphs)[1:]:
            extra._element.getparent().remove(extra._element)

    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return table


def add_note(doc, lead, text):
    par = doc.add_paragraph()
    par.paragraph_format.space_before = Pt(8)
    par.paragraph_format.space_after = Pt(8)
    par.paragraph_format.left_indent = Cm(0.25)
    par.paragraph_format.right_indent = Cm(0.15)
    p_pr = par._p.get_or_add_pPr()
    _shade(p_pr, NOTE_BG)
    p_bdr = OxmlElement("w:pBdr")
    left = OxmlElement("w:left")
    left.set(qn("w:val"), "single")
    left.set(qn("w:sz"), "18")
    left.set(qn("w:space"), "8")
    left.set(qn("w:color"), PINE)
    p_bdr.append(left)
    p_pr.append(p_bdr)
    add_rich(par, f"**{lead}** {text}", size=10.5)
    return par


def add_figure(doc, fname, caption):
    par = doc.add_paragraph()
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    par.paragraph_format.space_before = Pt(10)
    par.paragraph_format.keep_with_next = True
    par.add_run().add_picture(os.path.join(SHOTS, fname), width=Cm(16))
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_before = Pt(3)
    cap.paragraph_format.space_after = Pt(12)
    add_rich(cap, caption, size=9.5, font="Segoe UI", color="444444")


def add_page_number(section):
    footer = section.footer
    par = footer.paragraphs[0]
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = par.add_run()
    run.font.size = Pt(9)
    run.font.name = "Segoe UI"
    run.font.color.rgb = RGBColor.from_string(INK_SOFT)
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(begin)
    run._r.append(instr)
    run._r.append(end)


# ---------------------------------------------------------------- content


def build():
    doc = Document()

    # ---- page and styles
    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(2.0)
    section.right_margin = Cm(2.0)
    section.different_first_page_header_footer = True
    add_page_number(section)

    normal = doc.styles["Normal"]
    normal.font.name = "Georgia"
    normal.font.size = Pt(11)
    normal.font.color.rgb = RGBColor.from_string("1A1A1A")
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    normal.paragraph_format.space_after = Pt(7)
    normal.paragraph_format.line_spacing = 1.12

    for name, size, color in (("Heading 1", 15, PINE_DARK),
                              ("Heading 2", 12.5, PINE),
                              ("Heading 3", 11, INK)):
        st = doc.styles[name]
        st.font.name = "Segoe UI"
        st.font.size = Pt(size)
        st.font.bold = True
        st.font.italic = False
        st.font.color.rgb = RGBColor.from_string(color)
        st.paragraph_format.space_before = Pt(22 if name == "Heading 1" else 14)
        st.paragraph_format.space_after = Pt(6)
        st.paragraph_format.keep_with_next = True
        st.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT

    for name in ("List Bullet", "List Number"):
        st = doc.styles[name]
        st.font.name = "Georgia"
        st.font.size = Pt(11)
        st.paragraph_format.space_after = Pt(3)

    # ---- shorthands
    h1 = lambda t: doc.add_heading(t, level=1)
    h2 = lambda t: doc.add_heading(t, level=2)
    h3 = lambda t: doc.add_heading(t, level=3)

    def para(text):
        return add_rich(doc.add_paragraph(), text)

    def bullet(text):
        return add_rich(doc.add_paragraph(style="List Bullet"), text)

    # ================================================== title page
    for _ in range(7):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("FocusDesk")
    run.font.name = "Georgia"
    run.font.size = Pt(40)
    run.bold = True
    run.font.color.rgb = RGBColor.from_string(PINE)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("A context-aware study and work desk environment")
    run.font.name = "Georgia"
    run.font.size = Pt(15)
    run.italic = True
    run.font.color.rgb = RGBColor.from_string("333333")

    rule = doc.add_paragraph()
    rule.paragraph_format.space_before = Pt(24)
    rule.paragraph_format.space_after = Pt(24)
    p_pr = rule._p.get_or_add_pPr()
    p_bdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "24")
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), PINE)
    p_bdr.append(bottom)
    p_pr.append(p_bdr)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("Mira Jaafar")
    run.font.name = "Segoe UI"
    run.font.size = Pt(16)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("2026 \u2013 2027")
    run.font.name = "Segoe UI"
    run.font.size = Pt(13)
    run.font.color.rgb = RGBColor.from_string("444444")
    doc.add_page_break()

    # ================================================== 1. introduction
    h1("1. Introduction")
    para(
        "A desk can be noisy, too dark, or empty while a session is still planned. "
        "A normal reminder does not understand this situation. It rings during a "
        "meeting, or it suggests a long task when only a few minutes are free. The "
        "user must then ignore the tool and manage everything by hand. This is the "
        "problem FocusDesk addresses."
    )
    para(
        "FocusDesk is a context-aware application for a study and work desk. It "
        "collects information about the situation \u2014 noise, luminosity, presence, "
        "the current focus session, and the planned schedule \u2014 and it reasons "
        "about this information. From the reasoning it adapts automatically: it "
        "chooses the desk mode (deep work, meeting, break, idle, off), controls the "
        "do-not-disturb state, switches the lamp, and shows short alerts only when "
        "something is wrong. The user does not have to configure anything. This "
        "follows the idea of context-aware computing: a system that adapts its "
        "behaviour to the situation of its user [2][4], in the spirit of the "
        "ubiquitous computing vision where computers recede into the background [1]."
    )
    para("Three design principles guide the whole project:")
    bullet(
        "**Non-intrusive.** No mandatory input, few and short alerts, and the user "
        "always has the last word through manual overrides."
    )
    bullet(
        "**Explainable.** Every decision comes from a named rule with a visible "
        "threshold. The dashboard always shows *why* the system decided as it did."
    )
    bullet(
        "**Honest evaluation.** Tests, measurements, and limits are reported as they "
        "are, including what the results do *not* prove."
    )
    para(
        "The application runs fully locally on Windows with Python, Streamlit, "
        "SQLite and scikit-learn. Sensor data can come from a built-in simulator or "
        "from a real MQTT broker through a separate publisher script."
    )

    # ================================================== 2. related work
    h1("2. Related work")
    para(
        "Context-aware computing has been studied for more than two decades. Dey "
        "defines context as *any information that can be used to characterise the "
        "situation of an entity*, and a system as context-aware when it uses context "
        "to offer relevant services and adapt its behaviour [2]. Dey, Abowd and "
        "Salber later provided a conceptual framework and a toolkit that separates "
        "context acquisition, interpretation and service delivery [3] \u2014 the same "
        "separation FocusDesk uses between its context manager, its rule engine and "
        "its decision output. Surveys of context-aware systems confirm that this "
        "acquisition \u2192 interpretation \u2192 adaptation pipeline is the standard "
        "architecture in the field [4]."
    )
    para(
        "The run-time loop used in FocusDesk comes from autonomic computing. The "
        "MAPE-K model (monitor, analyse, plan, execute, on top of a knowledge base) "
        "was introduced by IBM as the reference architecture for systems that manage "
        "themselves [5]. FocusDesk maps its one-second cycle directly onto these five "
        "steps (section 6.1)."
    )
    para(
        "For the temporal part \u2014 knowing what is planned and what is free \u2014 "
        "the application works with a simple schedule of time intervals. The "
        "reasoning about overlapping and adjacent intervals follows the classic "
        "treatment of temporal knowledge [6]. Machine learning is used only as a "
        "complement: scikit-learn [7] provides the Random Forest, and MQTT [8] is the "
        "standard messaging protocol used for the optional sensor transport."
    )
    para(
        "Compared with large smart-building or smart-home platforms, FocusDesk is "
        "deliberately small and desk-level: one user, one desk, a handful of sensors, "
        "and a rule base short enough to read in one screen. This makes the reasoning "
        "fully inspectable, which is the main quality the project optimises for."
    )

    # ================================================== 3. functional overview
    h1("3. Functional overview")
    para("FocusDesk offers seven services:")
    make_table(
        doc,
        ["Service", "Description", "Context used"],
        [
            ["**S1. Focus mode adaptation**",
             "The desk mode switches between Deep work, Meeting, Break, Idle and Off. "
             "During focus and meetings, do-not-disturb is activated automatically.",
             "Schedule, presence, session"],
            ["**S2. Lighting cue**",
             "The lamp turns on when the desk is occupied and too dark; otherwise it "
             "stays off or follows the user's choice.",
             "Luminosity, presence"],
            ["**S3. Break suggestions**",
             "A break is suggested only when the focus session has passed its limit "
             "(45 min by default). The prompt is a critical alert, so it is never hidden.",
             "Session duration, schedule"],
            ["**S4. Noise reaction**",
             "Sustained noise above the threshold produces a short suggestion "
             "(earbuds, relocation). During a meeting the alert becomes critical: "
             "\u201cplease keep it quiet\u201d.",
             "Noise, activity"],
            ["**S5. Energy saving**",
             "When the desk is empty, the mode goes to Off, the lamp switches off and "
             "non-critical notifications stop. If a session was planned, a critical "
             "alert asks whether it was cancelled.",
             "Presence, schedule"],
            ["**S6. Parcimonious alerts**",
             "Alerts appear only on anomalies. Non-critical alerts are deferred while "
             "do-not-disturb is on and released when it lifts; duplicates are never shown.",
             "Detected situations"],
            ["**S7. Preference learning**",
             "Two thresholds learn from user corrections (section 6.4): the noise "
             "alert threshold and the focus time limit.",
             "Manual interventions"],
        ],
        [3.4, 8.6, 5.0],
    )
    para(
        "Manual overrides sit on top of every automatic decision. The user can force "
        "do-not-disturb, the lamp, or the mode from the dashboard. A forced value "
        "always wins over the rules, and each intervention is logged \u2014 this is "
        "also what feeds the learning in S7."
    )

    # ================================================== 4. context model
    h1("4. Context model")
    para("The context is split into three categories: measured (primary), planned, and derived.")
    make_table(
        doc,
        ["Category", "Information", "Source", "Use"],
        [
            ["Measured (primary)", "Noise (dB), luminosity (lux)",
             "Simulator or MQTT topics", "Situations Noisy, Dark"],
            ["", "Presence (number of people)", "Simulator or MQTT",
             "All occupancy rules"],
            ["", "Focus session (minutes)", "Internal timer", "Situation FocusOverrun"],
            ["", "Noise trend (dB over 10 s)", "Calculated from measurements",
             "Situation RisingNoise"],
            ["Planned",
             "Schedule: blocks with type (Focus, Meeting, Break, Free), start and end",
             "`planning.json`", "Layer-1 activities"],
            ["Derived", "Activities: FocusActive, MeetingActive, SlotFree, DeskEmpty",
             "Rule layer 1", "Input for layer 2"],
            ["",
             "Situations: Noisy, NoisyDuringFocus, NoisyDuringMeeting, Dark, "
             "FocusOverrun, RisingNoise, PlannedButEmpty",
             "Rule layer 2", "Input for `decide()`"],
            ["", "Decision: mode, do-not-disturb, lamp, alerts",
             "`decide()` + overrides", "Applied to the desk"],
        ],
        [2.7, 6.5, 4.0, 3.8],
        merges=[(1, 0, 4, 0), (6, 0, 8, 0)],
    )
    para(
        "**Context quality.** A sensor can be missing for two reasons: a simulated "
        "fault (switchable in Settings) or MQTT silence \u2014 no reading for 15 "
        "seconds. In both cases the value is removed from the context and shows as "
        "\u201csilent\u201d on the dashboard. The rules that depend on it simply stop "
        "firing. The system never reasons with stale data."
    )
    para(
        "**Privacy.** Only a count of people is used, never an identity. No camera, "
        "no microphone recording, no screen content. All data stays in a local "
        "SQLite file."
    )

    # ================================================== 5. architecture
    h1("5. Architecture")
    h2("5.1 Technology")
    make_table(
        doc,
        ["Layer", "Technology", "Role"],
        [
            ["Interface", "Streamlit (Python)",
             "Five-page dashboard, live refresh every second"],
            ["Reasoning", "Plain Python modules",
             "Two-layer rules, `decide()`, alert deferral, learning"],
            ["Machine learning", "scikit-learn, joblib",
             "Random Forest training, saving, prediction"],
            ["Transport (optional)", "MQTT: Mosquitto + paho-mqtt",
             "Sensor readings in, state out"],
            ["Storage", "SQLite (standard library)",
             "History (1 s ticks), alerts, overrides, thresholds"],
            ["Simulation", "Internal simulator + scenario scripts",
             "Repeatable demonstrations without hardware"],
        ],
        [3.6, 5.6, 7.8],
    )
    h2("5.2 Organisation of the files")
    make_table(
        doc,
        ["File", "Content"],
        [
            ["`app.py`", "Entry point and page navigation"],
            ["`ui/` (6 files)",
             "Theme, Dashboard, Context & Rules, Evaluation, History, Settings"],
            ["`core/rules.py`",
             "Rule layers, `decide()`, alert manager (pure logic)"],
            ["`core/context_manager.py`",
             "Simulator, clock, scenarios, schedule, MQTT merge"],
            ["`core/mqtt_bridge.py`",
             "MQTT client, silence detection, state publication"],
            ["`core/learning.py`",
             "Exponential moving average for the two learnable thresholds"],
            ["`core/ml_engine.py`",
             "Dataset generator, Random Forest training and loading"],
            ["`core/evaluation.py`", "Rules-vs-model comparison protocol"],
            ["`core/state.py`", "The running application (one shared instance)"],
            ["`data/database.py`", "All SQLite operations"],
            ["`sensor_publisher.py`",
             "Separate script publishing sensor values to MQTT"],
            ["`planning.json`", "The schedule of the week"],
            ["`train_model.py`, `models/`",
             "Training script and the saved Random Forest"],
            ["`tests/`", "45 automated tests"],
        ],
        [5.4, 11.6],
    )
    para(
        "The core logic (`rules.py`, `learning.py`, `ml_engine.py`, "
        "`context_manager.py`) is written as pure functions and classes without any "
        "Streamlit dependency, which is what makes it directly testable."
    )

    # ================================================== 6. reasoning
    h1("6. Reasoning and decision")
    h2("6.1 The MAPE-K loop")
    para("The application runs in a continuous loop, once per second, without restarting:")
    make_table(
        doc,
        ["MAPE-K step", "Realisation in FocusDesk"],
        [
            ["**Monitor**",
             "Acquire readings (simulator or MQTT), validate and bound them, check "
             "sensor liveness (15 s silence)"],
            ["**Analyse**",
             "Rule layer 1 (activities) then rule layer 2 (situations), noise trend"],
            ["**Plan**",
             "`decide()` maps activities and situations to a decision, then the "
             "override layer is applied"],
            ["**Execute**",
             "Display mode/lamp/alerts, defer or release alerts, write history to "
             "SQLite, publish state on MQTT"],
            ["**Knowledge**",
             "Schedule, thresholds (including learned ones), SQLite history, pending alerts"],
        ],
        [3.4, 13.6],
    )
    h2("6.2 The two rule layers")
    para(
        "Layer 1 derives *activities* from the schedule and presence. Layer 2 derives "
        "*situations* from the measurements and, when needed, from the activities "
        "already found \u2014 noise is not judged the same way during a meeting as "
        "during a free slot. All eleven rules are listed below. The thresholds live "
        "in the knowledge base, can be changed at runtime from the Context & Rules "
        "page, and take effect on the next tick."
    )
    make_table(
        doc,
        ["Layer", "Rule", "Condition", "Default"],
        [
            ["1", "FocusActive", "planned block = Focus AND presence \u2265 1", "1 person"],
            ["1", "MeetingActive", "planned block = Meeting AND presence \u2265 1", "1 person"],
            ["1", "SlotFree",
             "planned block = Break / Free / none AND presence \u2265 1", "1 person"],
            ["1", "DeskEmpty", "presence < 1", "1 person"],
            ["2", "Noisy", "noise > threshold", "65 dB"],
            ["2", "NoisyDuringFocus", "Noisy AND FocusActive", "\u2013"],
            ["2", "NoisyDuringMeeting", "Noisy AND MeetingActive", "\u2013"],
            ["2", "Dark", "luminosity < threshold AND desk occupied", "200 lux"],
            ["2", "FocusOverrun", "FocusActive AND session > threshold", "45 min"],
            ["2", "RisingNoise", "noise trend over 10 s > threshold", "5 dB"],
            ["2", "PlannedButEmpty", "DeskEmpty AND planned block = Focus / Meeting", "\u2013"],
        ],
        [1.4, 4.4, 8.2, 3.0],
    )
    h2("6.3 The decision function")
    para(
        "`decide()` is a pure function: same inputs, same output, no side effects. It "
        "builds a decision object with four fields:"
    )
    bullet("**mode** \u2014 DeepWork, Meeting, Break, Idle or Off;")
    bullet(
        "**dnd** (do-not-disturb) \u2014 true during focus and meetings;"
    )
    bullet(
        "**lamp** \u2014 On when the Dark situation fires, Off when the desk is empty, "
        "otherwise Auto;"
    )
    bullet(
        "**alerts** \u2014 a list of messages, each marked critical or not."
    )
    para(
        "Alerts are handled by a small manager with three rules: critical alerts are "
        "always shown; non-critical alerts are *deferred* while do-not-disturb is on "
        "and released when it lifts; and an alert that is already displayed is never "
        "duplicated. The override layer is applied last, so a forced do-not-disturb, "
        "lamp or mode always wins \u2014 but critical alerts still pass, because a "
        "break suggestion must not be lost."
    )
    para(
        "Every tick the dashboard prints the reason for the current decision, for "
        "example: *\u201cactivities = MeetingActive; situations = Noisy, "
        "NoisyDuringMeeting\u201d*. This makes each adaptation traceable to the rule "
        "that produced it."
    )
    h2("6.4 Preference learning")
    para(
        "Exactly two thresholds learn from user behaviour, using an exponential "
        "moving average with \u03b1 = 0.3 (adjustable in Settings), bounded to a "
        "safe range and persisted in SQLite:"
    )
    make_table(
        doc,
        ["User action", "Effect", "Bounds"],
        [
            ["Dismiss a noise alert", "noise threshold moves up (tolerate more noise)",
             "40 \u2013 90 dB"],
            ["Ask for more noise sensitivity", "noise threshold moves down", ""],
            ["Dismiss a break prompt", "focus limit moves up (longer sessions)",
             "20 \u2013 120 min"],
            ["Start a break early", "focus limit moves down (earlier suggestions)", ""],
        ],
        [5.2, 7.0, 4.8],
        merges=[(1, 2, 2, 2), (3, 2, 4, 2)],
    )
    add_note(
        doc,
        "Worked example (measured).",
        "Three dismissals of a noise alert at 70 dB move the threshold "
        "65.0 \u2192 67.1 \u2192 68.6 \u2192 69.6 dB. Three early breaks at minute 32 "
        "move the focus limit 45.0 \u2192 41.1 \u2192 38.4 \u2192 36.5 min. The "
        "threshold never leaves its bounds, and the History page draws the whole curve.",
    )

    # ================================================== 7. ML component
    h1("7. Machine learning component")
    para(
        "A Random Forest complements the rules. It predicts one of three states "
        "\u2014 *Focus*, *Break* or *Idle* \u2014 from four context features: "
        "session duration, noise, presence and minutes until the next scheduled block."
    )
    h2("7.1 Dataset")
    bullet(
        "**1,000 synthetic samples**, generated with a fixed seed (42) so every run "
        "reproduces the same data."
    )
    bullet(
        "Realistic ranges: session 0\u2013180 min, noise 30\u2013100 dB, presence 0 "
        "(20 % of rows) or 1\u20138 people, next block 0\u2013240 min."
    )
    bullet(
        "**Labels come from rule logic** (a labeling function derived from the same "
        "conditions as the rule engine): presence = 0 \u2192 Idle; session > 45 or "
        "noise > 70 or next block < 10 \u2192 Break; otherwise \u2192 Focus."
    )
    bullet("Stratified 70/30 split: 700 training rows, 300 test rows.")
    h2("7.2 Model")
    para(
        "100 decision trees, scikit-learn defaults otherwise, trained in 0.17 s and "
        "saved with joblib to `models/focusdesk_rf.joblib`, which is committed to the "
        "repository so the results can be checked without retraining. The Settings "
        "page has a retrain button; `python train_model.py` does the same from the "
        "command line."
    )
    add_note(
        doc,
        "Honest statement.",
        "Because the labels are produced by rules, the model is learning to reproduce "
        "rule logic. Its scores measure *concordance with the rules*, not accuracy on "
        "real user data. This is repeated wherever the numbers appear.",
    )

    # ================================================== 8. demonstration
    h1("8. Demonstration")
    para(
        "The dashboard offers named scenarios that make every behaviour repeatable in "
        "seconds. The table below is the demonstration script; the results marked "
        "\u201cobserved\u201d were checked in the running application, and the others "
        "are covered by the automated tests named in the last column."
    )
    make_table(
        doc,
        ["#", "Action", "Result", "Status"],
        [
            ["1", "Open the app on Monday 09:00 (scenario *normal*)",
             "Mode Deep work, DND on, lamp Auto, no alerts, reason line shows FocusActive",
             "observed"],
            ["2", "Choose scenario *empty*",
             "Presence 0: mode Off, lamp Off, critical alert \u201cDesk empty during a "
             "planned session \u2013 session cancelled?\u201d",
             "observed + test"],
            ["3", "Choose scenario *meeting* (clock jumps to Wednesday 11:45)",
             "Mode Meeting, DND on, noise above 70 dB triggers the critical alert "
             "\u201cNoise during meeting \u2013 please keep it quiet\u201d",
             "observed"],
            ["4", "Choose scenario *focus_overrun* (session starts at 52 min)",
             "Critical break prompt appears; ordinary alerts stay deferred while DND is on",
             "tests"],
            ["5", "Choose scenario *dark*",
             "Luminosity drops below 200 lux with the desk occupied \u2192 lamp On",
             "tests"],
            ["6", "Settings \u2192 simulate a noise fault",
             "Noise shows \u201csilent\u201d, all noise rules stop firing, no stale values",
             "tests"],
            ["7", "Dismiss the noise alert three times at 70 dB",
             "Threshold climbs 65.0 \u2192 67.1 \u2192 68.6 \u2192 69.6 dB, curve in History",
             "measured"],
            ["8", "Set source to *mqtt* and run `python sensor_publisher.py empty`",
             "Readings arrive from the broker (presence 0, noise ~36 dB), mode goes Off; "
             "if the publisher stops, values are dropped after 15 s",
             "observed + test"],
            ["9", "Edit a threshold on the Context & Rules page",
             "The situation appears or disappears on the next tick, no restart",
             "observed"],
        ],
        [0.9, 5.9, 7.7, 2.5],
    )
    add_figure(
        doc, "dashboard.jpg",
        "**Figure 1.** Dashboard during the meeting scenario: noise 71.2 dB and "
        "rising, activity MeetingActive, situations Noisy and NoisyDuringMeeting, "
        "decision \u201cMeeting, DND on\u201d with the critical alert.",
    )
    add_figure(
        doc, "context_rules.jpg",
        "**Figure 2.** Context & Rules: the two layers in real time, the current "
        "context, and the full rule table with live thresholds and firing state.",
    )
    add_figure(
        doc, "evaluation.jpg",
        "**Figure 3.** Evaluation: Random Forest metrics, confusion matrix, feature "
        "importances and the rules-vs-model comparison.",
    )
    add_figure(
        doc, "history.jpg",
        "**Figure 4.** History: context over the last 30 minutes \u2014 the noise "
        "jump at 06:30 marks the meeting scenario \u2014 plus alert, override and "
        "learning logs.",
    )
    add_figure(
        doc, "settings.jpg",
        "**Figure 5.** Settings: sensor faults, MQTT parameters and silence timeout, "
        "learning rate, model retraining, maintenance.",
    )

    # ================================================== 9. tests and results
    h1("9. Tests and results")
    h2("9.1 Automated test suite")
    para(
        "The suite runs with `python -m pytest` and can also be started from the "
        "Evaluation page. It covers the rule layers, the decision function, alert "
        "deferral, overrides, learning, the simulator and the machine learning "
        "pipeline \u2014 including sensor silence, duplicate alerts, and the full "
        "pipeline from context to alert."
    )
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("Result: 45 tests passed, 0 failed (about 2.3 s).")
    run.bold = True

    h2("9.2 Random Forest metrics (300 test rows)")
    make_table(
        doc,
        ["Indicator", "Value"],
        [
            ["Test accuracy", "100.00 %"],
            ["Macro F1", "1.0000"],
            ["Confusion matrix", "Focus 32/32, Break 201/201, Idle 67/67 (no error)"],
            ["Training time", "0.172 s (seed 42)"],
        ],
        [7.0, 10.0],
    )
    make_table(
        doc,
        ["Feature", "Importance"],
        [
            ["Presence", "0.6393"],
            ["Session duration", "0.2280"],
            ["Noise", "0.1041"],
            ["Minutes to next block", "0.0287"],
        ],
        [7.0, 10.0],
    )
    para(
        "The importances are coherent with the rules: presence dominates because it "
        "separates Idle from everything else, then session and noise, which drive the "
        "Break decision."
    )

    h2("9.3 Rules vs Random Forest")
    para(
        "Both approaches were evaluated on the same 400 fresh scenarios that were "
        "never used for training:"
    )
    make_table(
        doc,
        ["Indicator", "Value"],
        [
            ["Agreement", "400 / 400 = 100 %"],
            ["Divergence", "0 scenarios"],
            ["Average time \u2014 rule labeling", "0.0010 ms per scenario"],
            ["Average time \u2014 Random Forest", "0.0931 ms per scenario"],
        ],
        [9.5, 7.5],
    )
    para(
        "**Interpretation.** The perfect agreement confirms that the Random Forest "
        "learned the labeling logic completely \u2014 and it also shows the limit of "
        "this protocol: with rule-derived labels there is nothing left to disagree "
        "about, so agreement here is a consistency check, not evidence of real-world "
        "quality. Real evidence would require labels written by humans on real "
        "sessions. The timing result is the opposite way around: the explicit rules "
        "are about 90 times faster than the model, which is a good argument for "
        "keeping rules as the decision path and the model as an analysis tool."
    )

    h2("9.4 What the results do not show")
    bullet(
        "No real user was studied; no real desk was measured. All sensor data is "
        "simulated or published by a simulator."
    )
    bullet(
        "The 100 % scores measure concordance with rule logic, not usefulness for a "
        "real student or worker."
    )
    bullet(
        "Preference learning was verified with controlled interventions, not with "
        "weeks of natural use."
    )

    # ================================================== 10. limitations
    h1("10. Limitations")
    bullet(
        "**Simulated sensors and actuators.** No physical lamp, sensor or desk was "
        "deployed; the MQTT publisher simulates the hardware."
    )
    bullet(
        "**Synthetic labels.** The Random Forest is trained on rule-derived labels "
        "(see sections 7.1 and 9.3)."
    )
    bullet(
        "**In-app alerts only.** Notifications appear in the dashboard; there is no "
        "operating-system push notification."
    )
    bullet(
        "**Local MQTT without security.** The broker runs on localhost with no "
        "authentication and no TLS \u2014 acceptable for a demonstration, not for "
        "production."
    )
    bullet(
        "**Single user, two learnable thresholds.** Learning covers only the noise "
        "threshold and the focus limit; other thresholds are editable but do not learn."
    )
    bullet(
        "**Session timer is internal.** In MQTT mode the focus session still comes "
        "from the internal timer, not from an external activity detector."
    )

    # ================================================== 11. conclusion
    h1("11. Conclusion and perspectives")
    para(
        "FocusDesk is a working context-aware prototype for a study and work desk. "
        "It measures its situation, reasons about it with an explicit two-layer rule "
        "engine inside a MAPE-K loop, and adapts the desk mode, do-not-disturb, lamp "
        "and alerts \u2014 while keeping the user in charge through overrides and two "
        "learned thresholds. The evaluation shows a green test suite (45/45), a "
        "Random Forest that fully reproduces the rule logic on synthetic data, and a "
        "rules-vs-model protocol that is reported with its honest limits."
    )
    para("The main perspectives are:")
    bullet(
        "**Real sensors.** An ESP32 with noise, light and presence sensors publishing "
        "to the same MQTT topics would complete the hardware path."
    )
    bullet(
        "**Real training data.** Logging user overrides over weeks and labelling from "
        "actual behaviour would turn the concordance study into a real accuracy study."
    )
    bullet(
        "**More learned thresholds** and a learning rate that adapts to how often the "
        "user corrects the system."
    )
    bullet(
        "**A small user study** to measure whether the non-intrusive alerts actually "
        "reduce interruptions."
    )
    bullet(
        "**OS-level notifications** and, if the broker leaves localhost, "
        "authentication and TLS."
    )

    # ================================================== references
    h1("References")
    refs = [
        "Weiser, M. (1991). The Computer for the 21st Century. *Scientific American*, "
        "265(3), 94\u2013104.",
        "Dey, A. K. (2001). Understanding and Using Context. *Personal and Ubiquitous "
        "Computing*, 5(1), 4\u20137.",
        "Dey, A. K., Abowd, G. D., & Salber, D. (2001). A Conceptual Framework and a "
        "Toolkit for Supporting the Rapid Prototyping of Context-Aware Applications. "
        "*Human-Computer Interaction*, 16(2\u20134), 97\u2013166.",
        "Baldauf, M., Dustdar, S., & Rosenberg, F. (2007). A Survey on Context-Aware "
        "Systems. *International Journal of Ad Hoc and Ubiquitous Computing*, 2(4), "
        "263\u2013277.",
        "Kephart, J. O., & Chess, D. M. (2003). The Vision of Autonomic Computing. "
        "*IBM Systems Journal*, 42(1), 5\u201321.",
        "Allen, J. F. (1983). Maintaining Knowledge about Temporal Intervals. "
        "*Communications of the ACM*, 26(11), 832\u2013843.",
        "Pedregosa, F. et al. (2011). Scikit-learn: Machine Learning in Python. "
        "*Journal of Machine Learning Research*, 12, 2825\u20132830.",
        "ISO/IEC 20922:2016. *Information technology \u2014 Messaging service \u2014 "
        "MQTT* (MQTT 3.1.1). International Organization for Standardization.",
        "Streamlit Documentation. https://docs.streamlit.io (accessed 2026).",
        "Eclipse paho-mqtt Documentation. https://www.eclipse.org/paho/ (accessed 2026).",
    ]
    for i, ref in enumerate(refs, start=1):
        par = doc.add_paragraph()
        par.paragraph_format.left_indent = Cm(0.9)
        par.paragraph_format.first_line_indent = Cm(-0.9)
        par.paragraph_format.space_after = Pt(5)
        run = par.add_run(f"{i}. ")
        run.bold = True
        add_rich(par, ref, size=10.5)

    doc.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
