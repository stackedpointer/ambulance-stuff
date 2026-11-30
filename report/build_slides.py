"""
Fills the MTE presentation template with the Smart Green Corridor project.
Run: python3 build.py   (reads base.pptx, writes Smart_Green_Corridor_MTE.pptx)
"""

import copy
import os
import sys

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt, Emu
from lxml import etree

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "Smart_Green_Corridor_MTE.pptx")

MAROON = RGBColor(0x82, 0x00, 0x19)
MAROON_LIGHT = RGBColor(0xF6, 0xE7, 0xEA)
GREY_DARK = RGBColor(0x33, 0x33, 0x33)
GREY_MID = RGBColor(0x8C, 0x8C, 0x8C)
GREY_LIGHT = RGBColor(0xF2, 0xF2, 0xF2)
GREEN = RGBColor(0x1E, 0x7B, 0x34)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
BODY_FONT = "Calibri"
TITLE_FONT = "Times New Roman"

prs = Presentation(os.path.join(HERE, "base.pptx"))
slides = list(prs.slides)


# ------------------------------------------------------------------
# helpers
# ------------------------------------------------------------------
def shape_named(slide, name):
    for shape in slide.shapes:
        if shape.name == name:
            return shape
    return None


def delete_shape(shape):
    if shape is not None:
        shape._element.getparent().remove(shape._element)


def set_title(slide, text):
    box = shape_named(slide, "TextBox 7")
    paragraph = box.text_frame.paragraphs[0]
    runs = paragraph.runs
    runs[0].text = text
    runs[0].font.size = Pt(24)
    runs[0].font.bold = True
    runs[0].font.name = TITLE_FONT
    runs[0].font.color.rgb = RGBColor(0, 0, 0)
    box.left = Emu(1180444)
    box.top = Emu(430960)
    for extra in runs[1:]:
        extra._r.getparent().remove(extra._r)
    # remove any extra paragraphs
    for extra in box.text_frame.paragraphs[1:]:
        extra._p.getparent().remove(extra._p)


def set_bullet(paragraph, char="•"):
    pPr = paragraph._p.get_or_add_pPr()
    pPr.set("marL", "285750")
    pPr.set("indent", "-285750")
    for tag in ["a:buNone", "a:buChar", "a:buAutoNum", "a:buFont"]:
        for old in pPr.findall(qn(tag)):
            pPr.remove(old)
    font = etree.SubElement(pPr, qn("a:buFont"))
    font.set("typeface", "Arial")
    bullet = etree.SubElement(pPr, qn("a:buChar"))
    bullet.set("char", char)


def add_runs(paragraph, parts, size, color=GREY_DARK, font=BODY_FONT):
    # parts: string, or list of (text, bold) pairs
    if isinstance(parts, str):
        parts = [(parts, False)]
    for text, bold in parts:
        run = paragraph.add_run()
        run.text = text
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.name = font
        run.font.color.rgb = color


def text_box(slide, x, y, w, h, items, size=16, bullets=True, space_after=6,
             color=GREY_DARK, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, name=None):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        box.name = name
    frame = box.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = anchor
    frame.margin_left = frame.margin_right = Inches(0.05)
    frame.margin_top = frame.margin_bottom = Inches(0.03)
    first = True
    for item in items:
        paragraph = frame.paragraphs[0] if first else frame.add_paragraph()
        first = False
        paragraph.alignment = align
        paragraph.space_after = Pt(space_after)
        if bullets:
            set_bullet(paragraph)
        add_runs(paragraph, item, size, color)
    return box


def card(slide, x, y, w, h, fill, name=None, line=None):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.adjustments[0] = 0.08
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
        shape.line.width = Pt(1)
    shape.shadow.inherit = False
    if name:
        shape.name = name
    shape.text_frame.text = ""
    return shape


def card_text(shape, lines, size=14, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE):
    frame = shape.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = anchor
    frame.margin_left = frame.margin_right = Inches(0.08)
    first = True
    for parts in lines:
        paragraph = frame.paragraphs[0] if first else frame.add_paragraph()
        first = False
        paragraph.alignment = align
        add_runs(paragraph, parts, size, color)


def stat(slide, x, y, w, number, label, number_color=MAROON):
    text_box(slide, x, y, w, 0.8, [[(number, True)]], size=40, bullets=False,
             color=number_color, align=PP_ALIGN.LEFT)
    text_box(slide, x, y + 0.75, w, 0.7, [label], size=13, bullets=False,
             color=GREY_MID, align=PP_ALIGN.LEFT)


def table(slide, x, y, w, rows, col_widths, size=13, header_size=14, row_h=0.42, highlight_col=None):
    shape = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y),
                                   Inches(w), Inches(row_h * len(rows)))
    tbl = shape.table
    tbl.first_row = True
    for index in range(len(col_widths)):
        tbl.columns[index].width = Inches(col_widths[index])
    for r in range(len(rows)):
        tbl.rows[r].height = Inches(row_h)
        for c in range(len(rows[0])):
            cell = tbl.cell(r, c)
            cell.margin_left = cell.margin_right = Inches(0.08)
            cell.margin_top = cell.margin_bottom = Inches(0.03)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            if r == 0:
                cell.fill.fore_color.rgb = MAROON
            elif highlight_col is not None and c == highlight_col:
                cell.fill.fore_color.rgb = MAROON_LIGHT
            elif r % 2 == 0:
                cell.fill.fore_color.rgb = GREY_LIGHT
            else:
                cell.fill.fore_color.rgb = WHITE
            frame = cell.text_frame
            frame.word_wrap = True
            paragraph = frame.paragraphs[0]
            paragraph.text = ""
            value = rows[r][c]
            bold = r == 0 or (highlight_col is not None and c == highlight_col)
            add_runs(paragraph, [(value, bold)], header_size if r == 0 else size,
                     WHITE if r == 0 else GREY_DARK)
    return shape


def arrow(slide, x, y, w=0.32, h=0.32, color=GREY_MID):
    shape = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.line.fill.background()
    shape.shadow.inherit = False
    return shape


def read_e1():
    path = os.path.join(REPO, "experiments", "results", "e1_corridor_noida.txt")
    if not os.path.exists(path):
        return None
    rows = {}
    for line in open(path):
        parts = [p.strip() for p in line.split("|")]
        if len(parts) == 7 and parts[0] in ["none", "fixed", "ours 80%", "ours 90%", "ours 95%"]:
            rows[parts[0]] = parts
    return rows


# ------------------------------------------------------------------
# Slide 1: title
# ------------------------------------------------------------------
s = slides[0]
topic = shape_named(s, "Rectangle 9")
paragraph = topic.text_frame.paragraphs[0]
paragraph.runs[0].text = "Smart Green Corridor: Uncertainty-Aware Traffic Signal Preemption for Ambulances"
for extra in paragraph.runs[1:]:
    extra._r.getparent().remove(extra._r)
paragraph.runs[0].font.size = Pt(26)

# ------------------------------------------------------------------
# Slide 3: problem statement
# ------------------------------------------------------------------
s = slides[2]
set_title(s, "Problem Statement")
delete_shape(shape_named(s, "TextBox 2"))
text_box(s, 0.5, 1.35, 7.6, 5.0, [
    [("Ambulances lose minutes at red lights ", True), ("and in the queues in front of them. A siren cannot change a red light.", False)],
    [("India already solves this by hand: ", True), ("\"green corridors\" where police hold signals. Noida: 20 km in 16 min; Delhi: 16 km in 18 min with 35 personnel.", False)],
    [("But it does not scale: ", True), ("it needs dozens of people and advance planning, so only a few dozen trips a year get one.", False)],
    [("Automatic systems turn a light green at a fixed time before arrival. ", True), ("Too early wastes green for everyone else; too late and the ambulance still stops.", False)],
    [("Our problem: ", True), ("decide exactly when each light should turn green, using how sure we are about the arrival time.", False)],
], size=17, space_after=10)
box = card(s, 8.6, 1.5, 4.2, 4.6, MAROON_LIGHT, name="Stat card")
text_box(s, 8.9, 1.8, 3.7, 1.0, [[("6%", True)]], size=54, bullets=False, color=MAROON)
text_box(s, 8.9, 2.85, 3.7, 1.1, ["lower chance of survival for every extra minute of response time (cardiac arrest, 5,433 patients)"],
         size=14, bullets=False)
text_box(s, 8.9, 4.0, 3.7, 0.8, [[("14–23%", True)]], size=40, bullets=False, color=MAROON)
text_box(s, 8.9, 4.8, 3.7, 1.0, ["faster emergency response after signal preemption was installed (Denver, Houston studies)"],
         size=14, bullets=False)

# ------------------------------------------------------------------
# Slide 4: literature review
# ------------------------------------------------------------------
s = slides[3]
set_title(s, "Literature Review")
delete_shape(shape_named(s, "TextBox 2"))
table(s, 0.45, 1.35, 12.4, [
    ["Paper / System", "Method", "Limitation"],
    ["Opticom preemption, Denver 1977–78 [3]", "Emitter on the vehicle turns the light green as it approaches", "Reacts only when close; no route planning or arrival prediction"],
    ["EMS preemption, Houston 1991–92 [4]", "Preemption at 22 intersections; 16–23% faster trips", "Fixed timing; cost to cross traffic not measured"],
    ["Connected-vehicle preemption, Toronto [5]", "Predicts arrival and gives an early green so the queue clears (43–51% faster, simulation)", "Uses one arrival time; no measure of how sure it is"],
    ["Manual green corridors, India [1], [2]", "Police plan a route and hold every signal", "Needs ~35 personnel per trip; planned in advance; rare"],
    ["Our midterm design (v1)", "Dijkstra / A* routing + fixed ±margin windows on a 10×10 grid", "Static traffic, fixed margins, made-up city"],
], col_widths=[3.4, 4.7, 4.3], size=14, header_size=15, row_h=0.72)
text_box(s, 0.45, 5.85, 12.4, 0.5, [[("Gap: ", True), ("no system sizes the green window from a calibrated arrival-time range — that is our contribution.", False)]],
         size=15, bullets=False, color=MAROON)

# ------------------------------------------------------------------
# Slide 5: objectives
# ------------------------------------------------------------------
s = slides[4]
set_title(s, "Objectives of the Project")
delete_shape(shape_named(s, "TextBox 2"))
objectives = [
    ("Real map routing", "Fastest routes on the real Noida road map (8,344 junctions) with Dijkstra, A* and a KD-tree."),
    ("Realistic traffic", "Simulate city traffic and 276 traffic lights in SUMO, with a morning rush hour."),
    ("Arrival-time ranges", "Train an ML model that predicts a range (\"42–58 s\") for each light, not one number."),
    ("Honest confidence", "Calibrate the ranges so that \"90% sure\" really means right 90% of the time."),
    ("Full emergency response", "Several calls at once: closest ambulance, green lights, best hospital, routes shown."),
]
for index in range(len(objectives)):
    y = 1.35 + index * 1.0
    number = card(s, 0.6, y, 0.75, 0.75, MAROON)
    card_text(number, [[(str(index + 1), True)]], size=22)
    text_box(s, 1.6, y - 0.02, 3.2, 0.8, [[(objectives[index][0], True)]], size=18, bullets=False,
             color=MAROON, anchor=MSO_ANCHOR.MIDDLE)
    text_box(s, 4.7, y - 0.02, 8.1, 0.8, [objectives[index][1]], size=16, bullets=False,
             anchor=MSO_ANCHOR.MIDDLE)

# ------------------------------------------------------------------
# Slide 6: methodology
# ------------------------------------------------------------------
s = slides[5]
set_title(s, "Proposed Methodology")
delete_shape(shape_named(s, "TextBox 11"))
steps = [
    ("1. Map", "OpenStreetMap → road graph"),
    ("2. Traffic", "SUMO simulates cars and lights"),
    ("3. ML model", "Low / middle / high time per road"),
    ("4. Calibrate", "Make route ranges honest"),
    ("5. Dispatch", "Closest ambulance, best hospital"),
    ("6. Green lights", "Switch lights for each ambulance"),
]
box_w = 1.78
gap = 0.33
for index in range(len(steps)):
    x = 0.45 + index * (box_w + gap)
    shape = card(s, x, 1.4, box_w, 1.35, MAROON if index in [2, 3, 4, 5] else GREY_DARK)
    card_text(shape, [[(steps[index][0], True)], steps[index][1]], size=13)
    if index < len(steps) - 1:
        arrow(s, x + box_w + 0.02, 1.92, w=0.28, h=0.3)
text_box(s, 0.45, 2.85, 12.4, 0.4, [[("Steps 3–6 (maroon) are new since v1. While an ambulance drives, it is re-predicted every 5 s and its next 4 lights are updated.", False)]],
         size=13, bullets=False, color=GREY_MID)

left = card(s, 0.45, 3.4, 6.05, 2.9, GREY_LIGHT)
text_box(s, 0.7, 3.5, 5.6, 0.5, [[("How a green window is chosen", True)]], size=17, bullets=False, color=MAROON)
text_box(s, 0.7, 4.0, 5.6, 2.3, [
    [("Fixed (usual way): ", True), ("green from 10 s before the predicted arrival to 5 s after — same margins whether sure or not.", False)],
    [("Ours: ", True), ("green from 10 s before the earliest likely arrival to the latest likely arrival.", False)],
    [("Sure → short window. Unsure → longer window. ", True), ("Never longer than 60 s.", False)],
], size=14, space_after=6)
right = card(s, 6.8, 3.4, 6.05, 2.9, GREY_LIGHT)
text_box(s, 7.05, 3.5, 5.6, 0.5, [[("Key ideas", True)]], size=17, bullets=False, color=MAROON)
text_box(s, 7.05, 4.0, 5.6, 2.3, [
    [("Ambulance-style time: ", True), ("the model learns time spent moving, not waiting at reds.", False)],
    [("Lookahead training: ", True), ("each trip is reused as if predicted 0–8 min early, so far guesses get wider ranges.", False)],
    [("Calibration: ", True), ("measure past misses in units of range width; use their percentiles.", False)],
], size=14, space_after=6)

# ------------------------------------------------------------------
# Slide 7: tools
# ------------------------------------------------------------------
s = slides[6]
set_title(s, "Tools & Technologies")
for name in ["TextBox 2", "TextBox 11"]:
    delete_shape(shape_named(s, name))
columns = [
    ("Software & libraries", [
        [("Python 3", True), (" — all project code", False)],
        [("SUMO + libsumo", True), (" — traffic simulator", False)],
        [("OSMnx / OpenStreetMap", True), (" — real Noida road map", False)],
        [("LightGBM", True), (" — quantile regression", False)],
        [("pandas, matplotlib, pytest", True), (" — data, charts, tests", False)],
    ]),
    ("Written by us (DSA)", [
        [("Graph", True), (" — forward + reverse adjacency lists", False)],
        [("Dijkstra + min-heap", True), (" — also run backwards", False)],
        [("A*", True), (" — straight-line heuristic", False)],
        [("KD-tree", True), (" — GPS → nearest junction", False)],
        [("Heap", True), (" — waiting calls, most urgent first", False)],
        [("Hash maps, sorting", True), (" — lookups, calibration", False)],
    ]),
    ("Hardware", [
        [("No hardware needed", True), (" — fully simulation-based", False)],
        [("Any laptop", True), (" — the demo runs in about 5 minutes", False)],
        [("Terminal interface", True), (" — live log of each light and ambulance", False)],
    ]),
]
for index in range(3):
    x = 0.45 + index * 4.2
    card(s, x, 1.4, 3.95, 4.85, GREY_LIGHT)
    header = card(s, x, 1.4, 3.95, 0.65, MAROON)
    card_text(header, [[(columns[index][0], True)]], size=17)
    text_box(s, x + 0.2, 2.25, 3.6, 3.9, columns[index][1], size=15, space_after=10)

# ------------------------------------------------------------------
# Slide 8: experimental setup
# ------------------------------------------------------------------
s = slides[7]
set_title(s, "Experimental Setup")
for name in ["TextBox 2", "TextBox 11"]:
    delete_shape(shape_named(s, name))
stats = [
    ("8,344", "junctions on the Noida map (4 km radius)"),
    ("21,348", "one-way road pieces"),
    ("276", "traffic lights, 60 s cycle"),
    ("6.6 M", "training rows from 3 simulator runs"),
]
for index in range(len(stats)):
    stat(s, 0.55 + index * 3.15, 1.35, 3.0, stats[index][0], stats[index][1])
table(s, 0.45, 3.0, 12.4, [
    ["Item", "Setting"],
    ["Traffic", "1.5 h from 8:00 am: quiet → rush hour → easing; peak about 7,900 cars per hour"],
    ["Model input", "Road length, speed limit, lanes, type, signal at end, time of day, lookahead, cars / speed / stopped cars on the road"],
    ["Separate runs", "2 for training · 1 for testing · 1 for calibration · 1 for the demo (never seen before)"],
    ["Scenario (main.py)", "4 ambulance stations, 4 hospitals, 5 emergency calls from 8:30 to 8:32 am (data/scenario.json)"],
    ["Output", "Live log (calls, dispatch, routes, lights, hospital choice), a summary table, and a map of every route"],
], col_widths=[2.4, 10.0], size=14, header_size=15, row_h=0.55)

# ------------------------------------------------------------------
# Slide 9: results 1 - prediction accuracy
# ------------------------------------------------------------------
s = slides[8]
set_title(s, "Results: Arrival-Time Prediction (Noida)")
delete_shape(shape_named(s, "TextBox 11"))
stat(s, 0.55, 1.3, 3.0, "2.4 s", "typical error per road with our model")
stat(s, 0.55, 2.75, 3.0, "4.1 s", "with empty-road time (what v1 used)", number_color=GREY_MID)
stat(s, 0.55, 4.2, 3.0, "80–82%", "of real times inside the calibrated 80% range")
data = CategoryChartData()
data.categories = ["0–1 min", "1–2 min", "2–4 min", "4+ min"]
data.add_series("Adding road ranges", (85.7, 89.5, 90.0, 92.2))
data.add_series("Square-root rule", (68.3, 58.1, 58.3, 73.5))
data.add_series("Calibrated (ours)", (79.9, 82.3, 81.1, 81.5))
frame = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(4.0), Inches(1.3), Inches(8.85), Inches(4.75), data)
chart = frame.chart
chart.has_title = True
chart.chart_title.text_frame.text = "Whole-route ranges: % of real times inside (target 80%)"
title_run = chart.chart_title.text_frame.paragraphs[0].runs[0]
title_run.font.size = Pt(15)
title_run.font.bold = True
title_run.font.color.rgb = GREY_DARK
chart.has_legend = True
chart.legend.position = XL_LEGEND_POSITION.BOTTOM
chart.legend.include_in_layout = False
chart.legend.font.size = Pt(12)
colors = [GREY_MID, RGBColor(0xC8, 0xC8, 0xC8), MAROON]
plot = chart.plots[0]
plot.gap_width = 60
plot.has_data_labels = True
plot.data_labels.font.size = Pt(11)
plot.data_labels.number_format = '0'
plot.data_labels.number_format_is_linked = False
plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
for index in range(3):
    series = plot.series[index]
    series.format.fill.solid()
    series.format.fill.fore_color.rgb = colors[index]
value_axis = chart.value_axis
value_axis.maximum_scale = 100
value_axis.minimum_scale = 0
value_axis.has_major_gridlines = True
value_axis.major_gridlines.format.line.color.rgb = RGBColor(0xE0, 0xE0, 0xE0)
value_axis.tick_labels.font.size = Pt(11)
chart.category_axis.tick_labels.font.size = Pt(12)
text_box(s, 4.0, 6.05, 8.85, 0.4, ["Checked live on a simulator run the model never saw (46,314 predictions). At 90%, calibrated ranges hit 90.0–91.8% up to 4 min ahead."],
         size=12, bullets=False, color=GREY_MID)

# ------------------------------------------------------------------
# Slide 10: results 2 - emergency scenario on Noida
# ------------------------------------------------------------------
s = slides[9]
set_title(s, "Results: Emergency Scenario on the Noida Map")
delete_shape(shape_named(s, "TextBox 11"))
text_box(s, 0.5, 1.3, 12.3, 0.5, [[("5 calls in 2 minutes during rush hour, 4 ambulances: python main.py (about 5 minutes)", True)]],
         size=16, bullets=False, color=MAROON)
table(s, 0.5, 1.85, 8.6, [
    ["#", "Emergency", "Waited", "At scene", "Hospital", "Red stops"],
    ["1", "Cardiac, Sector 18", "0 min", "5.2 min", "Kailash", "0"],
    ["2", "Trauma, Sector 62", "0 min", "6.6 min", "Fortis", "0"],
    ["3", "General, Sector 50", "0 min", "6.3 min", "District", "0"],
    ["4", "Cardiac, Sector 58", "0 min", "11.6 min", "Metro", "0"],
    ["5", "Trauma, Sector 11", "11.1 min", "22.1 min", "District", "0"],
], col_widths=[0.5, 2.6, 1.2, 1.3, 1.6, 1.4], size=14, header_size=14, row_h=0.5)
text_box(s, 0.5, 5.05, 8.6, 1.3, [
    [("Waited: ", True), ("all 4 ambulances were busy when call 5 came in; AMB-2 took it after dropping patient 1.", False)],
    [("Hospital: ", True), ("drive + waiting time, e.g. call 1: Kailash 8.3 min beats Metro 13.0 and Fortis 20.9.", False)],
], size=13, space_after=4)
card(s, 9.45, 1.85, 3.4, 4.45, MAROON_LIGHT)
stat(s, 9.7, 2.0, 3.0, "0", "stops at red lights over all 10 drives")
stat(s, 9.7, 3.45, 3.0, "5–12 min", "call to scene for the first 4 calls")
stat(s, 9.7, 4.9, 3.0, "5 / 5", "patients delivered to a hospital")

# ------------------------------------------------------------------
# Slide 11: results 3 - terminal output and route map
# ------------------------------------------------------------------
s = slides[10]
set_title(s, "Results: Terminal Output and Route Map")
delete_shape(shape_named(s, "TextBox 11"))
s.shapes.add_picture(os.path.join(REPO, "report", "scenario_map.png"), Inches(0.45), Inches(1.25), height=Inches(5.1))
terminal = card(s, 6.15, 1.3, 6.7, 5.0, RGBColor(0x1E, 0x1E, 0x1E))
terminal.adjustments[0] = 0.03
log_lines = [
    "$ python main.py",
    "8:30:00  CALL 1   cardiac at Sector 18 market (P1)",
    "8:30:00  DISPATCH AMB-2 from Station Sector 15",
    "         to call 1 (about 4.1 min away)",
    "   route: Lt Vijyant Thapar Marg 1.7 km ->",
    "          small road 0.4 km (2.3 km)",
    "8:33:51  YELLOW   light on Vishwakarma Road ->",
    "         green for AMB-4 8:33:53 to 8:34:12",
    "8:34:06  normal   light on Vishwakarma Road",
    "8:35:12  AT SCENE AMB-2 reached call 1, 5.2 min",
    "8:38:12  HOSPITAL choice for call 1 (cardiac):",
    "   Fortis   drive 12.9 + wait 8.0 = 20.9 min",
    "   Kailash  drive  2.3 + wait 6.0 =  8.3 min",
    "   Metro    drive  8.0 + wait 5.0 = 13.0 min",
    "   -> Kailash Hospital, Sector 27",
    "8:43:05  DISPATCH AMB-2 from Kailash Hospital",
    "         to call 5 (waited 11.1 min)",
    "...",
    "Summary   at scene  hospital   stops at red",
    "  1 cardiac  5.2 min  Kailash   0",
    "  2 trauma   6.6 min  Fortis    0",
    "  5 trauma  22.1 min  District  0",
]
box = s.shapes.add_textbox(Inches(6.3), Inches(1.4), Inches(6.45), Inches(4.8))
frame = box.text_frame
frame.word_wrap = True
first = True
for line in log_lines:
    paragraph = frame.paragraphs[0] if first else frame.add_paragraph()
    first = False
    color = RGBColor(0xE6, 0xE6, 0xE6)
    if "YELLOW" in line:
        color = RGBColor(0xF2, 0xC1, 0x4E)
    elif "CALL" in line or "-> Kailash" in line or line.startswith("Summary"):
        color = RGBColor(0x7E, 0xD9, 0x8F)
    elif line.startswith("$"):
        color = RGBColor(0x9C, 0xC8, 0xFF)
    add_runs(paragraph, line, 12, color, font="Courier New")

# ------------------------------------------------------------------
# Slide 12: challenges
# ------------------------------------------------------------------
s = slides[11]
set_title(s, "Challenges")
for name in ["TextBox 2", "TextBox 11"]:
    delete_shape(shape_named(s, name))
challenges = [
    ("Model learned red-light waits", "An ambulance with greens does not wait, so we taught the model the time spent moving."),
    ("Route ranges were dishonest", "Adding road ranges was too wide, the square-root rule too narrow. Fixed with calibration."),
    ("A fake \"everyone gets faster\" result", "All test-city lights switched together, causing a red at every block. Fixed with random offsets."),
    ("Too many traffic lights", "Our first rule put 2,320 lights on Noida. A stricter rule gives a realistic 276."),
    ("Map download blocked", "The cloud network blocked OpenStreetMap at first; we built and tested on a grid city meanwhile."),
    ("Large data, slow runs", "About 2 million rows per run, and slow predictions on a big map. Fixed with batched predictions and runs side by side."),
]
for index in range(len(challenges)):
    column = index % 2
    row = index // 2
    x = 0.45 + column * 6.3
    y = 1.35 + row * 1.68
    card(s, x, y, 6.05, 1.5, GREY_LIGHT)
    text_box(s, x + 0.2, y + 0.1, 5.65, 0.45, [[(challenges[index][0], True)]], size=16, bullets=False, color=MAROON)
    text_box(s, x + 0.2, y + 0.55, 5.65, 0.9, [challenges[index][1]], size=14, bullets=False)

# ------------------------------------------------------------------
# Slide 13: conclusions
# ------------------------------------------------------------------
s = slides[12]
set_title(s, "Conclusions & Future Scope")
for name in ["TextBox 2", "TextBox 11"]:
    delete_shape(shape_named(s, name))
sections = [
    ("Work completed", [
        "Real-map routing: graph, Dijkstra, A*, KD-tree",
        "SUMO traffic with 276 lights and a rush hour",
        "ML arrival ranges + calibration (honest at 80% and 90%)",
        "Green corridor + dispatch: queue, closest ambulance, hospital choice",
    ]),
    ("Outcome so far", [
        "5 emergencies handled, 0 stops at red lights",
        "Hospitals chosen by drive + waiting time",
        "Routes shown in the terminal and on a map",
        "Ranges hit their target on unseen runs",
    ]),
    ("Before final evaluation", [
        "Survival-aware priority (beyond P1 / P2 / P3)",
        "Ambulances driving back to their stations",
        "More scenarios to test priority at shared lights",
        "Final report",
    ]),
    ("Improvements planned", [
        "Real traffic data (TomTom / HERE)",
        "Other cars giving way to the ambulance",
        "Coordinating neighbouring lights",
    ]),
]
for index in range(4):
    column = index % 2
    row = index // 2
    x = 0.45 + column * 6.3
    y = 1.35 + row * 2.55
    card(s, x, y, 6.05, 2.4, GREY_LIGHT if index != 1 else MAROON_LIGHT)
    text_box(s, x + 0.2, y + 0.1, 5.65, 0.45, [[(sections[index][0], True)]], size=17, bullets=False, color=MAROON)
    text_box(s, x + 0.2, y + 0.55, 5.65, 1.8, sections[index][1], size=14, space_after=3)

# ------------------------------------------------------------------
# Slide 14: references
# ------------------------------------------------------------------
s = slides[13]
delete_shape(shape_named(s, "TextBox 3"))
references = [
    "Press Trust of India, \"How green corridors are becoming lifelines for patients across Noida-NCR,\" Business Standard, Sep. 2026.",
    "Press Trust of India, \"Delhi Police creates green corridor to transfer organ from airport to Dwarka hospital,\" Deccan Herald, Mar. 2024.",
    "U.S. DOT ITS JPO, \"Time study of the effectiveness of the Opticom traffic control system (Denver),\" ITS Knowledge Resources, 2001-B00226.",
    "U.S. DOT ITS JPO, \"Emergency response management system study (Houston),\" ITS Knowledge Resources, 2002-B00227.",
    "U.S. DOT ITS JPO, \"A connected vehicle based traffic signal control strategy for emergency vehicle preemption,\" ITS Knowledge Resources, 2018-B01259.",
    "Federal Highway Administration, \"Emergency Vehicle Preemption (EVP),\" FHWA-HOP-24-019.",
    "\"Effects of EMS response time on survival rate of OHCA patients: a 5-year retrospective study,\" Archives of Academic Emergency Medicine, 2025.",
    "P. A. Lopez et al., \"Microscopic traffic simulation using SUMO,\" in Proc. IEEE ITSC, 2018, pp. 2575–2582.",
    "G. Boeing, \"OSMnx: New methods for acquiring, constructing, analyzing, and visualizing complex street networks,\" Comput. Environ. Urban Syst., vol. 65, pp. 126–139, 2017.",
    "G. Ke et al., \"LightGBM: A highly efficient gradient boosting decision tree,\" in Proc. NeurIPS, 2017, pp. 3146–3154.",
    "A. N. Angelopoulos and S. Bates, \"A gentle introduction to conformal prediction and distribution-free uncertainty quantification,\" arXiv:2107.07511, 2021.",
    "P. E. Hart, N. J. Nilsson, and B. Raphael, \"A formal basis for the heuristic determination of minimum cost paths,\" IEEE Trans. Syst. Sci. Cybern., vol. 4, no. 2, pp. 100–107, 1968.",
]
ref_box = shape_named(s, "Rectangle 5")
frame = ref_box.text_frame
template_p = copy.deepcopy(frame.paragraphs[0]._p)
txBody = frame._txBody
for p in list(txBody.findall(qn("a:p"))):
    txBody.remove(p)
for text in references:
    new_p = copy.deepcopy(template_p)
    runs = new_p.findall(qn("a:r"))
    for extra in runs[1:]:
        new_p.remove(extra)
    for field in new_p.findall(qn("a:fld")):
        new_p.remove(field)
    runs[0].find(qn("a:t")).text = text
    rpr = runs[0].find(qn("a:rPr"))
    rpr.set("sz", "1300")
    for spacing in new_p.iter(qn("a:spcPts")):
        spacing.set("val", "400")
    end = new_p.find(qn("a:endParaRPr"))
    if end is not None:
        end.set("sz", "1300")
    txBody.append(new_p)
ref_box.top = Inches(1.15)
ref_box.left = Inches(0.35)
ref_box.width = Inches(12.6)

prs.save(OUT)
print("Saved", OUT)
