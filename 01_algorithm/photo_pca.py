"""PCA grasp-axis finder for the top-down phone photos (numpy + PIL only, read-only on the photos).

    python3 photo_pca.py PHOTO_DIR OUT_DIR [--scale 8]

Per photo: find the dark table, find the saturated object on it, PCA of the object's pixels gives the
grasp from the shared core (curved_axis.select) with all three methods: centroid (Project 1), box, centerline.
Writes OUT_DIR/results.csv, summary.md and one overlay jpg per photo (red centroid, yellow box, green centerline). It makes no depth claim: pixel -> metre needs the camera height (see PHOTO_VISION_REPORT.md).
FX_FULL is an ESTIMATE from EXIF (2.02 mm, 35 mm-equivalent 12 mm, rounded), not a calibration.
"""
import argparse
import csv
import hashlib
import math
import os
import sys
from collections import deque

import numpy as np
from PIL import Image, ImageDraw, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "01_algorithm")]
import curved_axis as core  # noqa: E402  shared grasp-selection core, the same file the sim imports

FX_FULL = 1417.0           # px at 3072 x 4080, estimate (see docstring)
W_FULL, H_FULL = 3072, 4080
D435I_DEPTH_FOV = (87.0, 58.0)   # deg H x V, Intel datasheet value from memory: unverified


def label(mask):
    """4-connected components. Returns (labels, sizes) with label 0 = background."""
    h, w = mask.shape
    lab = np.zeros((h, w), np.int32)
    sizes = [0]
    n = 0
    for y0, x0 in zip(*np.nonzero(mask)):
        if lab[y0, x0]:
            continue
        n += 1
        q = deque([(y0, x0)])
        lab[y0, x0] = n
        c = 0
        while q:
            y, x = q.popleft()
            c += 1
            for yy, xx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= yy < h and 0 <= xx < w and mask[yy, xx] and not lab[yy, xx]:
                    lab[yy, xx] = n
                    q.append((yy, xx))
        sizes.append(c)
    return lab, sizes


def table_mask(hsv):
    """Largest dark, unsaturated blob = the flight case; fill it row by row (it is convex)."""
    dark = (hsv[..., 2] < 80) & (hsv[..., 1] < 90)
    lab, sizes = label(dark)
    k = int(np.argmax(sizes[1:])) + 1
    comp = lab == k
    out = np.zeros_like(comp)
    for y in range(comp.shape[0]):
        xs = np.nonzero(comp[y])[0]
        if len(xs) > 5:
            out[y, xs.min():xs.max() + 1] = True
    return out


def find_object(rgb):
    """Largest strongly saturated blob right of the robot parts. The camera is fixed at home, so the
    orange/yellow robot hardware always sits in the left 30 % of the frame and is gated out by position.
    (The table mask from table_mask() is unreliable here: the lid's reflection splits it.)"""
    hsv = np.asarray(Image.fromarray(rgb).convert("HSV")).astype(np.int32)
    h, w = hsv.shape[:2]
    obj = (hsv[..., 1] > 170) & (hsv[..., 2] > 100)   # saturated and bright; drops the pale green tag
    obj[:, : int(0.30 * w)] = False
    lab, sizes = label(obj)
    if len(sizes) < 2 or max(sizes[1:]) < 0.002 * h * w:   # < 0.2 % of the frame: nothing real
        return None, None
    k = int(np.argmax(sizes[1:])) + 1
    return None, lab == k


# ASSUMED camera pose for arm coordinates (not measured). Hand at the sim home pose, pointing down; camera at the
# assumed D435i mount; image up = base +x, image right = base -y; flat surface CAM_HEIGHT below the camera (rivet
# estimate). Object height is ignored, so positions and sizes are those of its outline projected onto that surface.
CAM_XYZ = (0.2261 + 0.07, 0.0, 0.5193 - 0.02)  # base frame, metres
CAM_HEIGHT = 0.29
MAX_JAW = 0.080


def outline(mask):
    """Pixels of the mask that touch a pixel outside it."""
    m = np.pad(mask, 1)
    inner = m[1:-1, 1:-1] & m[:-2, 1:-1] & m[2:, 1:-1] & m[1:-1, :-2] & m[1:-1, 2:]
    return mask & ~inner


FRUIT = (("banana", 13), ("apple", 29), ("lemon", 42), ("pear", 60))  # names by eye from the order of the 60 photos
COLOURS = {"centroid": (255, 0, 0), "box": (255, 255, 0), "centerline": (0, 255, 0)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("photos")
    ap.add_argument("out")
    ap.add_argument("--scale", type=int, default=8)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=False)
    fx = FX_FULL / a.scale
    w, h = W_FULL // a.scale, H_FULL // a.scale
    mpp = CAM_HEIGHT / fx  # metres per pixel on the assumed surface
    # D435i depth field of view as a rectangle around the image centre, in this photo's pixels.
    # Which image axis is the D435i's long one depends on the mount: both orientations are tested.
    half_a, half_b = fx * math.tan(math.radians(D435I_DEPTH_FOV[0] / 2)), fx * math.tan(math.radians(D435I_DEPTH_FOV[1] / 2))
    print("shared core %s sha256 %s" % (core.__file__, hashlib.sha256(open(core.__file__, "rb").read()).hexdigest()))
    rows = []
    names = sorted(f for f in os.listdir(a.photos) if f.lower().endswith(".jpg"))
    for n, name in enumerate(names, 1):
        im = ImageOps.exif_transpose(Image.open(os.path.join(a.photos, name))).convert("RGB")
        im = im.resize((w, h), Image.BILINEAR)
        obj = find_object(np.asarray(im))[1]
        fruit = next((f for f, last in FRUIT if n <= last), "") if len(names) == 60 else ""
        if obj is None:
            rows.append({"n": n, "file": name, "fruit": fruit, "found": False, "method": ""})
            continue
        edge = outline(obj)
        im.paste((255, 0, 255), mask=Image.fromarray((edge * 255).astype(np.uint8)))
        d = ImageDraw.Draw(im)
        filled = core.fill_holes(obj)
        for method in core.METHODS:
            g = core.select(obj, method, scale=mpp, max_width=core.MAX_WIDTH)
            p, q = g["point"], g["jaw"]
            x, y = int(p[0]), int(p[1])
            dx, dy = p[0] - w / 2, p[1] - h / 2
            width = g["width"]
            rows.append({"n": n, "file": name, "fruit": fruit, "found": True, "method": method, "used": g["used"],
                         "u_px": round(float(p[0]) * a.scale), "v_px": round(float(p[1]) * a.scale),
                         "inside_raw_mask": bool(obj[y, x]), "inside_filled_mask": bool(filled[y, x]),
                         "ratio": round(g["ratio"], 4), "reliable_angle": g["reliable_angle"],
                         "axis_image_deg": round(g["axis_deg"], 1), "jaw_image_deg": round(g["jaw_deg"], 1),
                         "width_mm": "" if width is None else round(1000 * width, 1),
                         "off_middle_mm": "" if width is None else round(1000 * g["off_middle"], 1),
                         "base_x_m": round(CAM_XYZ[0] - dy * mpp, 3), "base_y_m": round(CAM_XYZ[1] - dx * mpp, 3),
                         "base_z_m": round(CAM_XYZ[2] - CAM_HEIGHT, 3),
                         "fits_gripper": "" if width is None else width <= MAX_JAW,
                         "in_fov_wide_axis_x": abs(dx) <= half_a and abs(dy) <= half_b,
                         "in_fov_wide_axis_y": abs(dx) <= half_b and abs(dy) <= half_a})
            half = (width / mpp if width else 20.0) / 2 + 3
            d.line([tuple(p - q * half), tuple(p + q * half)], fill=COLOURS[method], width=1)
            d.ellipse([p[0] - 2, p[1] - 2, p[0] + 2, p[1] + 2], fill=COLOURS[method])
        for hx, hy in ((half_a, half_b), (half_b, half_a)):
            d.rectangle([w / 2 - hx, h / 2 - hy, w / 2 + hx, h / 2 + hy], outline=(0, 255, 0), width=1)
        im.save(os.path.join(a.out, name.replace(".jpg", "_overlay.jpg")), quality=85)
    keys = list(max(rows, key=len))
    with open(os.path.join(a.out, "results.csv"), "x", newline="") as f:
        wr = csv.DictWriter(f, keys, restval="")
        wr.writeheader()
        wr.writerows(rows)
    lines = summary(rows)
    with open(os.path.join(a.out, "summary.md"), "x") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


def summary(rows):
    found = [r for r in rows if r["found"]]
    images = sorted({r["n"] for r in found})
    total = len({r["n"] for r in rows})
    reliable = sum(r["reliable_angle"] for r in found if r["method"] == "box")
    out = ["photos %d, object found %d, reliable angle (ratio >= %.1f) %d of %d"
           % (total, len(images), core.RATIO_ELONGATED, reliable, total), "",
           "| group | method | n | point inside raw / filled mask | off middle of width, median / max mm "
           "| width median / max mm | jaw turned from straight axis, median / max deg | reliable angle |", "|" + "---|" * 8]
    straight_jaw = {r["n"]: r["jaw_image_deg"] for r in found if r["method"] == "centroid"}
    for group in ("all", "banana", "apple", "lemon", "pear"):
        for method in core.METHODS:
            s = [r for r in found if r["method"] == method and group in ("all", r["fruit"])]
            if not s:
                continue
            off = [r["off_middle_mm"] for r in s if r["off_middle_mm"] != ""]
            wid = [r["width_mm"] for r in s if r["width_mm"] != ""]
            turn = [min(abs(r["jaw_image_deg"] - straight_jaw[r["n"]]) % 180,
                        180 - abs(r["jaw_image_deg"] - straight_jaw[r["n"]]) % 180) for r in s]
            out.append("| %s | %s | %d | %d / %d | %.1f / %.1f | %.1f / %.1f | %.1f / %.1f | %d |" % (
                group, method, len(s), sum(r["inside_raw_mask"] for r in s), sum(r["inside_filled_mask"] for r in s),
                np.median(off), max(off), np.median(wid), max(wid), np.median(turn), max(turn),
                sum(r["reliable_angle"] for r in s)))
    out += ["", "Off middle and width are measured only where the grasp point is on the filled mask (see the inside column).",
            "No ground truth: these are geometry measurements, not grasp success. Millimetres use the assumed scale",
            "(focal length from EXIF, surface 0.29 m below the camera). The centerline method aims at the middle of the",
            "width by design, so a small off-middle number for it is not proof that it grasps better. For compact objects a",
            "jaw angle is printed but not reliable."]
    return out


if __name__ == "__main__":
    main()
