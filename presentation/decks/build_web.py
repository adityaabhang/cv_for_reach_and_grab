"""Website deck from spec.py (same slides, same palette as the PowerPoint).
Usage: python3 build_web.py OUT_DIR   (new folder only; media copied from ../web/media, never overwrites)
Open OUT_DIR/index.html in a browser. No server, no internet."""
import html
import json
import os
import shutil
import sys

import spec as SP

HERE = os.path.dirname(os.path.abspath(__file__))
SRC_MEDIA = os.path.join(HERE, "..", "web", "media")
OUT = sys.argv[1]
if os.path.exists(OUT):
    sys.exit("refusing to overwrite " + OUT)
os.makedirs(os.path.join(OUT, "media"))
need = set()
e = html.escape


def mm(t):
    return "%d:%02d" % (t // 60, t % 60)


def fig(img, cap, h=None):
    need.add(img)
    st = ' style="max-height:%dpx"' % h if h else ""
    return '<div class="fig"><img src="media/%s" alt=""%s><div class="cap">%s</div></div>' % (img, st, e(cap))


def arm(miss):
    box = ('<g transform="translate(880 430) rotate(-32)"><rect x="-75" y="-40" width="150" height="80" rx="6" fill="#CFB991"/></g>' if miss
           else '<rect x="620" y="390" width="150" height="80" rx="6" fill="#CFB991"/>')
    x = ('<path d="M660 395 L730 465 M730 395 L660 465" stroke="#E0373D" stroke-width="14" stroke-linecap="round"/>'
         '<text x="940" y="330" text-anchor="middle" font-size="30">object is here now</text>' if miss else "")
    return ('<div class="body full"><div class="row"><svg width="1100" height="560" viewBox="0 0 1100 560" role="img" aria-label="gripper and object">'
            '<line x1="60" y1="470" x2="1040" y2="470" stroke="#555" stroke-width="6"/>' + box +
            '<path d="M180 470 L180 300 L400 130 L695 150 L695 300" fill="none" stroke="#fff" stroke-width="22" stroke-linejoin="round" stroke-linecap="round"/>'
            '<path d="M605 300 H785 M605 300 V390 M785 300 V390" fill="none" stroke="#fff" stroke-width="18" stroke-linecap="round"/>' + x +
            '<text x="695" y="525" text-anchor="middle" font-size="30">stored: x, y, width</text></svg></div></div>')


def body(sl):
    k = sl["kind"]
    if k == "hook":
        need.add(sl["image"])
        return ('<div class="body"><div class="row"><img src="media/%s" alt="" style="height:610px;border-radius:10px">'
                '<div class="col" style="max-width:640px"><div class="hookq">Point to where you would pinch it.</div>'
                '<div class="say gold">The answer comes at slide 11.</div></div></div></div>' % sl["image"])
    if k == "arm":
        return arm(sl["miss"])
    if k == "video":
        need.add(sl["name"] + ".mp4")
        need.add(sl["name"] + ".jpg")
        return ('<div class="body"><div class="vid"><video src="media/%s.mp4" poster="media/%s.jpg" muted loop playsinline preload="auto"></video>'
                '<div class="cap">%s</div></div></div>' % (sl["name"], sl["name"], e(sl["caption"])))
    if k == "img":
        need.add(sl["image"])
        return '<div class="body full"><div class="row"><img src="media/%s" alt=""></div></div>' % sl["image"]
    if k == "many":
        h = 520 if len(sl["items"]) <= 3 else 460
        return '<div class="body"><div class="row">' + "".join(fig(i, c, h) for i, c in sl["items"]) + "</div></div>"
    if k == "two":
        return '<div class="body"><div class="row">' + fig(sl["a"], sl["cap_a"], 520) + fig(sl["b"], sl["cap_b"], 520) + "</div></div>"
    if k == "stat":
        reason = sl["reason"]
        reason = "<br>".join(e(x) for x in reason) if isinstance(reason, list) else e(reason)
        im = ""
        if sl.get("image"):
            need.add(sl["image"])
            im = fig(sl["image"], sl.get("caption", ""), 560)
        return ('<div class="body"><div class="row"><div class="col stat"><div class="big gold">%s</div><div class="say"><b>%s</b><br><br>%s</div></div>%s</div></div>'
                % (e(sl["number"]), e(sl["under"]), reason, im))
    if k == "bars":
        rows = [[l, v, sl["maximum"], c, t] for (l, v, c, t) in sl["rows"]]
        rh = 150 if len(rows) <= 3 else 120
        return ('<div class="body"><div class="barwrap"><div data-bars=\'%s\' data-row="%d" data-w="1440"></div><p class="foot2">%s</p></div></div>'
                % (e(json.dumps(rows), quote=True), rh, e(sl.get("foot", ""))))
    if k == "table":
        data, best, widths = sl["data"], sl.get("best", ()), sl.get("widths")
        fs = max(sl.get("size", 15) + 8, 22)
        t = '<table%s style="font-size:%dpx">' % (' class="c"' if best else "", min(fs, 28))
        for i, row in enumerate(data):
            t += "<tr>"
            for j, v in enumerate(row):
                tag = "th" if i == 0 else "td"
                cls = ' class="best"' if (i, j) in best else ""
                sty = ' style="width:%d%%"' % round(widths[j] * 100) if (widths and i == 0) else ""
                t += "<%s%s%s>%s</%s>" % (tag, cls, sty, e(str(v)), tag)
            t += "</tr>"
        t += "</table>"
        ex = ""
        if "extra_image" in sl:
            need.add(sl["extra_image"])
            ex = '<div class="row" style="height:240px;margin-top:20px"><img src="media/%s" alt="" style="height:230px;border-radius:10px"></div>' % sl["extra_image"]
        return '<div class="body"><div class="tbl">' + t + ex + "</div></div>"
    if k == "cards":
        c = "".join('<div class="card %s"><div class="ch">%s</div><div class="cb">%s</div><div class="cs">%s</div></div>' % (r, e(h), e(b), e(s_))
                    for (h, b, s_, r) in sl["items"])
        return '<div class="body"><div class="row">' + c + "</div></div>"
    if k == "flow":
        return ('<div class="body"><div class="flow">'
                '<div class="fb" style="left:0;top:60px">Real photo<small>colour rule → mask</small></div>'
                '<div class="fb" style="left:0;top:340px">Simulated depth<small>3 views → top-down mask</small></div>'
                '<div class="fb gold" style="left:500px;top:200px;width:420px;height:200px">Grasp core<small>PCA + grasp-point method</small></div>'
                '<div class="fb" style="left:1110px;top:200px;width:330px;height:200px">Output<small>point · jaw angle · width</small></div>'
                '<svg width="1440" height="560"><g stroke="#b9b3b0" stroke-width="4" fill="none"><path d="M430 135 L500 270"/><path d="M430 415 L500 340"/><path d="M920 300 H1110"/></g></svg>'
                '</div></div>')
    if k == "thumbs":
        out = ""
        for n, c in sl["items"]:
            need.add(n + ".jpg")
            out += '<figure><img src="media/%s.jpg" alt="">%s</figure>' % (n, e(c))
        return '<div class="body"><div class="thumbs">' + out + "</div></div>"
    raise SystemExit("kind " + k)


parts = []
n_all = len(SP.SLIDES)
tcount = 0
nthread = sum(1 for x in SP.SLIDES if x["thread"])
for idx, sl in enumerate(SP.SLIDES, 1):
    sec = sl["sec"]
    hdr = "Slide %d of %d · %s" % (idx, n_all, "appendix, no time budget" if sec == 8 else "%d s, cumulative %s" % (sl["secs"], mm(sl["cum"])))
    notes = '<aside class="notes">[%s] %s</aside>' % (e(hdr), e(sl["notes"]))
    src = e(sl["src"], quote=True)
    if sl["kind"] == "title":
        need.add("hero.jpg")
        parts.append('<section class="slide title-slide" data-sec="1" data-src="">'
                     '<img class="art" src="media/hero.jpg" alt="Banana photo with its centerline and grasp">'
                     '<p class="course">%s</p><h1>%s</h1><p class="sub">%s</p><p class="auth">%s</p>%s</section>'
                     % (e(SP.COURSE), e(SP.TITLE), e(SP.SUBTITLE), e(SP.AUTHORS), notes))
        continue
    if sl["kind"] == "end":
        parts.append('<section class="slide end-slide" data-sec="7" data-src=""><h1>Questions</h1><p class="sub">The appendix holds the numbers behind every claim.</p>%s</section>' % notes)
        continue
    label = "APPENDIX" if sec == 8 else "%d/7 · %s" % (sec, SP.SECTIONS[sec - 1].upper())
    kick = label + (" · " + sl["kick"] if sl["kick"] else "")
    pills = ""
    if sl.get("fail"):
        pills += '<span class="pill failp">FAILURE</span>'
    if sl["thread"]:
        tcount += 1
        pills += '<span class="pill gold">BANANA THREAD %d/%d</span>' % (tcount, nthread)
    parts.append('<section class="slide%s" data-sec="%d" data-src="%s"><p class="kicker">%s</p><div class="pills">%s</div><h1>%s</h1>%s%s</section>'
                 % (" appendix" if sec == 8 else "", sec, src, e(kick), pills, e(sl["title"]), body(sl), notes))

for f in sorted(need):
    shutil.copy2(os.path.join(SRC_MEDIA, f), os.path.join(OUT, "media", f))

page = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
        '<title>%s</title><link rel="stylesheet" href="style.css"></head><body><main id="stage">%s</main>'
        '<div id="notes"></div><div id="prog"></div><script src="deck.js"></script></body></html>' % (e(SP.TITLE), "\n".join(parts)))
open(os.path.join(OUT, "index.html"), "w").write(page)
shutil.copy2(os.path.join(HERE, "web_style.css"), os.path.join(OUT, "style.css"))
shutil.copy2(os.path.join(HERE, "web_deck.js"), os.path.join(OUT, "deck.js"))
print(n_all, "slides;", len(need), "media files")
