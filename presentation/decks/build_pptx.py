"""PowerPoint build from spec.py. Usage: python3 build_pptx.py OUT.pptx [video_dir]
Official Purdue 2026 widescreen template. Refuses to overwrite an existing file."""
import copy
import os
import sys

from lxml import etree  # noqa: F401
from PIL import Image
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
from pptx.enum.dml import MSO_THEME_COLOR as T
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches as In, Pt

import spec as SP

HERE = os.path.dirname(os.path.abspath(__file__))
M = os.path.join(HERE, "..", "web", "media")
OUT = sys.argv[1]
VIDEO_DIR = sys.argv[2] if len(sys.argv) > 2 else M
TEMPLATE = os.path.join(HERE, "..", "purdue", "template", "x", "PurdueUniversity-Presentation-Template-Widescreen-2026.pptx")
if os.path.exists(OUT):
    sys.exit("refusing to overwrite " + OUT)

GOLD, AGED, STEEL, BLACK = T.ACCENT_1, T.ACCENT_3, T.TEXT_2, T.TEXT_1
RAIL, STEAM = RGBColor(0x9D, 0x97, 0x95), RGBColor(0xC4, 0xBF, 0xC0)
RED = RGBColor(0xC6, 0x1B, 0x23)          # failures only
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
ROLE = {"ours": GOLD, "base": RAIL, "fail": RED}

prs = Presentation(TEMPLATE)
LAY = {l.name: l for l in prs.slide_masters[0].slide_layouts}
ids = prs.slides._sldIdLst
for sid in list(ids):
    prs.part.drop_rel(sid.get(qn("r:id")))
    ids.remove(sid)
for ext in prs.part._element.findall(qn("p:extLst") + "/" + qn("p:ext")):
    if any(c.tag.endswith("}sectionLst") for c in ext):
        ext.getparent().remove(ext)


def paint(fc, c):
    if isinstance(c, RGBColor):
        fc.rgb = c
    else:
        fc.theme_color = c


def fill(shape, c):
    shape.fill.solid()
    paint(shape.fill.fore_color, c)


def text(s, x, y, w, h, runs, size=20, color=BLACK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    tf = s.shapes.add_textbox(In(x), In(y), In(w), In(h)).text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for i, line in enumerate(runs if isinstance(runs, list) else [runs]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        r = p.add_run()
        r.text = line
        r.font.size, r.font.bold = Pt(size), bold
        paint(r.font.color, color)


def pill(s, x, y, w, label, bg, fg):
    b = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, In(x), In(y), In(w), In(0.32))
    fill(b, bg)
    b.line.fill.background()
    tf = b.text_frame
    tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = label
    r.font.size, r.font.bold = Pt(12), True
    paint(r.font.color, fg)


def picture(s, name, x, y, w, h, caption=None):
    path = os.path.join(M, name)
    iw, ih = Image.open(path).size
    k = min(w / iw, h / ih)
    pw, ph = iw * k, ih * k
    s.shapes.add_picture(path, In(x + (w - pw) / 2), In(y + (h - ph) / 2), In(pw), In(ph))
    if caption:
        text(s, x, y + (h + ph) / 2 + 0.05, w, 0.4, caption, size=14, color=STEEL, align=PP_ALIGN.CENTER)


def video(s, name, ratio, caption, x=0.5, y=1.85, w=12.33, h=4.55):
    pw = min(w, h * ratio)
    ph = pw / ratio
    s.shapes.add_movie(os.path.join(VIDEO_DIR, name + ".mp4"), In(x + (w - pw) / 2), In(y), In(pw), In(ph),
                       poster_frame_image=os.path.join(M, name + ".jpg"), mime_type="video/mp4")
    text(s, x, y + ph + 0.05, w, 0.4, caption + "  (click to play)", size=14, color=STEEL, align=PP_ALIGN.CENTER)


def bars(s, rows, maximum, x=0.8, y=1.95, w=11.7, h=3.4):
    d = CategoryChartData()
    d.categories = [r[0] for r in rows]
    d.add_series("value", [r[1] for r in rows])
    ch = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, In(x), In(y), In(w), In(h), d).chart
    ch.has_legend = False
    ch.has_title = False
    ch.font.size = Pt(20)
    ca, va = ch.category_axis, ch.value_axis
    ca.reverse_order = True
    ca.format.line.fill.background()
    va.visible = False
    va.has_major_gridlines = False
    va.minimum_scale, va.maximum_scale = 0, maximum * 1.45
    plot = ch.plots[0]
    plot.gap_width = 55
    for i, (_, _, role, shown) in enumerate(rows):
        pt = plot.series[0].points[i]
        fill(pt.format, ROLE[role])
        dl = pt.data_label
        dl.position = XL_LABEL_POSITION.OUTSIDE_END
        dl.text_frame.text = shown.replace(" ", "\u00a0")
        r = dl.text_frame.paragraphs[0].runs[0]
        r.font.size, r.font.bold = Pt(24), True


def table(s, data, x=0.8, y=1.95, w=11.7, row=0.37, widths=None, size=15, best=()):
    t = s.shapes.add_table(len(data), len(data[0]), In(x), In(y), In(w), In(row * len(data))).table
    for j, frac in enumerate(widths or [1 / len(data[0])] * len(data[0])):
        t.columns[j].width = In(w * frac)
    for i, line in enumerate(data):
        t.rows[i].height = In(row)
        for j, v in enumerate(line):
            c = t.cell(i, j)
            c.text = str(v)
            c.margin_top = c.margin_bottom = In(0.02)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            r = c.text_frame.paragraphs[0].runs[0] if c.text_frame.paragraphs[0].runs else None
            if r is None:
                continue
            r.font.size = Pt(size)
            r.font.bold = i == 0 or (i, j) in best
            if (i, j) in best:
                fill(c, GOLD)


def stat(s, number, under, reason, image=None, caption=None):
    text(s, 0.6, 2.0, 5.6, 1.7, number, size=96, color=AGED, bold=True)
    text(s, 0.6, 3.85, 5.5, 0.9, under, size=22, bold=True)
    text(s, 0.6, 4.7, 5.5, 2.2, reason, size=17, color=STEEL)
    if image:
        picture(s, image, 6.4, 1.9, 6.4, 4.5, caption)


def arm(s, miss=False):
    def line(x1, y1, x2, y2, wid=12, c=STEEL):
        ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, In(x1), In(y1), In(x2), In(y2))
        paint(ln.line.color, c)
        ln.line.width = Pt(wid)
    line(2.0, 6.0, 11.4, 6.0, 4, BLACK)
    for a in ((3.0, 6.0, 3.0, 4.2), (3.0, 4.2, 5.4, 2.4), (5.4, 2.4, 8.0, 2.6), (8.0, 2.6, 8.0, 4.0),
              (7.2, 4.0, 8.8, 4.0), (7.2, 4.0, 7.2, 4.9), (8.8, 4.0, 8.8, 4.9)):
        line(*a)
    box = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, In(9.4 if miss else 7.3), In(5.1), In(1.4), In(0.85))
    fill(box, GOLD)
    box.line.fill.background()
    if miss:
        box.rotation = -28
        text(s, 6.9, 5.1, 2.2, 0.8, "✕", size=44, bold=True, color=RED, align=PP_ALIGN.CENTER)
        text(s, 8.9, 4.2, 3.2, 0.5, "the object is here now", size=18)
    text(s, 6.3, 6.15, 3.4, 0.4, "stored: x, y, width", size=18, align=PP_ALIGN.CENTER)


def flow(s):
    for x, y, w, h, head, sub, c in ((0.7, 2.2, 3.5, 1.3, "Real photo", "colour rule → mask", STEAM), (0.7, 4.3, 3.5, 1.3, "Simulated depth", "3 views → top-down mask", STEAM),
                                     (5.0, 3.1, 3.4, 1.6, "Grasp core", "PCA + grasp-point method", GOLD), (9.3, 3.1, 3.3, 1.6, "Output", "point · jaw angle · width", STEAM)):
        b = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, In(x), In(y), In(w), In(h))
        fill(b, c)
        b.line.fill.background()
        text(s, x, y, w, h, [head, sub], size=20, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    for a in ((4.2, 2.85, 5.0, 3.6), (4.2, 4.95, 5.0, 4.3), (8.4, 3.9, 9.3, 3.9)):
        ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, In(a[0]), In(a[1]), In(a[2]), In(a[3]))
        paint(ln.line.color, STEEL)
        ln.line.width = Pt(3)


def many(s, items, y=2.0, h=3.9):
    w = 12.33 / len(items)
    for i, (name, cap) in enumerate(items):
        picture(s, name, 0.5 + i * w + 0.08, y, w - 0.16, h, cap)


def mmss(t):
    return "%d:%02d" % (t // 60, t % 60)


def progress(s, sec):
    for i in range(7):
        r = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, In(7.55 + i * 0.55), In(7.17), In(0.47), In(0.09))
        r.line.fill.background()
        if sec == 8:
            fill(r, STEAM)
        else:
            fill(r, GOLD if i == sec - 1 else (BLACK if i < sec - 1 else STEAM))


total_main = len(SP.MAIN)
thread_n = sum(1 for x in SP.SLIDES if x["thread"])
tcount = 0

for idx, sl in enumerate(SP.SLIDES, 1):
    k = sl["kind"]
    sec = sl["sec"]
    label = "APPENDIX" if sec == 8 else "%d/7 · %s" % (sec, SP.SECTIONS[sec - 1].upper())
    head = "[Slide %d of %d · %s · %s]\n" % (idx, len(SP.SLIDES), "appendix, no time budget" if sec == 8 else "%d s, cumulative %s" % (sl["secs"], mmss(sl["cum"])), "")
    head = head.replace(" · ]", "]")
    notes = head + sl["notes"]
    if k == "title":
        s = prs.slides.add_slide(LAY["Title Slide-H-Blk-2"])
        ph = {p.placeholder_format.idx: p for p in s.placeholders}
        ph[0].text = SP.TITLE
        ph[10].text = SP.SUBTITLE
        ph[10].left, ph[10].top, ph[10].width, ph[10].height = In(2.42), In(4.45), In(8.49), In(1.0)
        for r in ph[10].text_frame.paragraphs[0].runs:
            r.font.size = Pt(20)
        ph[11].text = SP.COURSE
        ph[11].text_frame.add_paragraph().text = SP.AUTHORS
        s.notes_slide.notes_text_frame.text = notes
        continue
    if k == "end":
        s = prs.slides.add_slide(LAY["ThankYou-Blk"])
        for p in s.placeholders:
            if p.placeholder_format.idx == 10:
                p.text = "Questions"
        s.notes_slide.notes_text_frame.text = notes
        continue
    s = prs.slides.add_slide(LAY["BodySlide-White-TopLogo"])
    ph = {p.placeholder_format.idx: p for p in s.placeholders}
    ph[0].text = sl["title"]
    ph[0].text_frame.word_wrap = True
    for r in ph[0].text_frame.paragraphs[0].runs:
        r.font.size = Pt(26 if len(sl["title"]) <= 52 else 23)
    ph[11].text = label + " · " + sl["kick"] if sl["kick"] else label
    for r in ph[11].text_frame.paragraphs[0].runs:
        r.font.size = Pt(14)
    if 10 in ph:
        ph[10]._element.getparent().remove(ph[10]._element)
    for sp in s.slide_layout.placeholders:
        if sp.placeholder_format.idx == 12:
            s.shapes._spTree.append(copy.deepcopy(sp._element))
    if sl["src"]:
        text(s, 0.5, 7.07, 7.0, 0.35, "Evidence: " + sl["src"], size=9, color=STEEL)
    progress(s, sec)
    if sl["thread"]:
        tcount += 1
        pill(s, 10.3, 1.0, 2.5, "BANANA THREAD  %d/%d" % (tcount, thread_n), GOLD, BLACK)
    if sl.get("fail"):
        pill(s, 8.7, 1.0, 1.4, "FAILURE", RED, WHITE)
    s.notes_slide.notes_text_frame.text = notes

    if k == "hook":
        picture(s, sl["image"], 0.5, 1.9, 6.4, 4.95)
        text(s, 7.3, 2.6, 5.5, 2.4, "Point to where you would pinch it.", size=38, bold=True, color=BLACK)
        text(s, 7.3, 5.0, 5.5, 1.0, "The answer comes at slide 11.", size=20, color=AGED)
    elif k == "arm":
        arm(s, sl["miss"])
    elif k == "video":
        video(s, sl["name"], sl["ratio"], sl["caption"])
    elif k == "img":
        picture(s, sl["image"], 0.5, 1.9, 12.33, 4.95)
    elif k == "many":
        many(s, sl["items"])
    elif k == "two":
        picture(s, sl["a"], 0.5, 1.95, 6.0, 4.4, sl["cap_a"])
        picture(s, sl["b"], 6.83, 1.95, 6.0, 4.4, sl["cap_b"])
    elif k == "stat":
        stat(s, sl["number"], sl["under"], sl["reason"], sl.get("image"), sl.get("caption"))
    elif k == "bars":
        n = len(sl["rows"])
        bh = max(2.6, 1.05 * n)
        bars(s, sl["rows"], sl["maximum"], h=bh, y=1.95)
        text(s, 0.8, 1.95 + bh + 0.15, 11.7, 1.2, sl.get("foot", ""), size=15, color=STEEL)
    elif k == "table":
        kw = {a: sl[a] for a in ("x", "w", "row", "widths", "size", "best") if a in sl}
        if "extra_image" in sl:
            table(s, sl["data"], **kw)
            picture(s, sl["extra_image"], 4.5, 4.4, 4.3, 2.4)
        else:
            table(s, sl["data"], **kw)
    elif k == "text":
        text(s, 1.6, 2.4, 10.1, 3.4, sl["lines"], size=32, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    elif k == "cards":
        for i, (hd, big, sub, role) in enumerate(sl["items"]):
            x = 0.8 + i * 4.1
            b = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, In(x), In(2.2), In(3.8), In(3.9))
            fill(b, {"ours": GOLD, "base": STEAM, "fail": RED}[role])
            b.line.fill.background()
            fg = WHITE if role == "fail" else BLACK
            text(s, x + 0.2, 2.45, 3.4, 0.6, hd, size=22, bold=True, color=fg, align=PP_ALIGN.CENTER)
            text(s, x + 0.2, 3.2, 3.4, 1.2, big, size=36, bold=True, color=fg, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
            text(s, x + 0.25, 4.6, 3.3, 1.3, sub, size=18, color=fg, align=PP_ALIGN.CENTER)
    elif k == "flow":
        flow(s)
    elif k == "thumbs":
        for i, (n, c) in enumerate(sl["items"]):
            picture(s, n + ".jpg", 0.9 + (i % 5) * 2.35, 1.95 + (i // 5) * 2.45, 2.1, 2.0, c)
    else:
        raise SystemExit("unknown kind " + k)

prs.save(OUT)
print(len(prs.slides), "slides")
