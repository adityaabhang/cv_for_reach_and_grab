"""Shared grasp-selection core (numpy only). The photo front end (photo_pca.py) and the sim front end (grasp3d.py) both
call select(mask, method, scale, max_width): same algorithm core, different sensing front ends.

Methods: "centroid"   mask centroid, jaws across the straight PCA axis (the photo method of Project 1)
         "box"        midpoint of the straight PCA box, same jaws (the sim baseline)
         "centerline" curved centerline if the mask is elongated (ratio >= 1.5), otherwise the same as "box"

Centerline: fill holes -> distance to edge -> thin to a skeleton -> longest path = centerline -> grasp at the middle of the
centerline among points where the width along the jaws fits (not in the last 15 % at either end) -> jaws close across the centerline tangent there.
"""
from collections import deque

import numpy as np

METHODS = ("centroid", "box", "centerline")
RATIO_ELONGATED = 1.5  # below this the mask has no usable long axis (assumption #19)
MAX_WIDTH = 0.06  # metres: 0.08 gripper opening less 0.02 clearance, used by both front ends
N8 = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


def fill_holes(mask):
    m = np.pad(mask, 1)
    out = np.zeros_like(m)
    out[0, 0] = True
    q = deque([(0, 0)])
    while q:
        y, x = q.popleft()
        for yy, xx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
            if 0 <= yy < m.shape[0] and 0 <= xx < m.shape[1] and not out[yy, xx] and not m[yy, xx]:
                out[yy, xx] = True
                q.append((yy, xx))
    return ~out[1:-1, 1:-1]


def distance_to_edge(mask):
    """Exact Euclidean distance (pixels) from each mask pixel to the nearest pixel outside."""
    m = np.pad(mask, 1)
    ring = ~m & (np.roll(m, 1, 0) | np.roll(m, -1, 0) | np.roll(m, 1, 1) | np.roll(m, -1, 1))
    edge = np.argwhere(ring) - 1
    inside = np.argwhere(mask)
    d = np.zeros(mask.shape)
    for i in range(0, len(inside), 2000):
        part = inside[i:i + 2000]
        d[part[:, 0], part[:, 1]] = np.sqrt(((part[:, None] - edge[None]) ** 2).sum(2).min(1))
    return d


def skeleton(mask):
    """Zhang-Suen thinning."""
    a = np.pad(mask, 1).astype(np.uint8)
    while True:
        changed = False
        for step in (0, 1):
            p = [np.roll(np.roll(a, dy, 0), dx, 1) for dy, dx in ((1, 0), (1, -1), (0, -1), (-1, -1), (-1, 0), (-1, 1), (0, 1), (1, 1))]
            n, ne, e, se, s, sw, w, nw = p  # p2..p9, clockwise from north
            count = sum(x.astype(np.int16) for x in p)
            turns = sum(((p[i] == 0) & (p[(i + 1) % 8] == 1)).astype(np.int16) for i in range(8))
            if step == 0:
                cond = ((n * e * s) == 0) & ((e * s * w) == 0)
            else:
                cond = ((n * e * w) == 0) & ((n * s * w) == 0)
            kill = (a == 1) & (count >= 2) & (count <= 6) & (turns == 1) & cond
            if kill.any():
                a[kill] = 0
                changed = True
        if not changed:
            return a[1:-1, 1:-1].astype(bool)


def longest_path(skel):
    """Ordered (y, x) pixels of the longest shortest path in the skeleton (two breadth-first sweeps)."""
    pts = set(map(tuple, np.argwhere(skel)))

    def sweep(start):
        parent, q, last = {start: None}, deque([start]), start
        while q:
            last = q.popleft()
            for dy, dx in N8:
                n = (last[0] + dy, last[1] + dx)
                if n in pts and n not in parent:
                    parent[n] = last
                    q.append(n)
        return last, parent

    end_a, _ = sweep(min(pts))
    end_b, parent = sweep(end_a)
    path = [end_b]
    while parent[path[-1]] is not None:
        path.append(parent[path[-1]])
    return np.array(path, float)


def chord(mask, p, direction):
    """Length and midpoint of the mask segment through p = (x, y) along a unit direction. None if p is outside."""
    def inside(t):
        x, y = int(np.floor(p[0] + t * direction[0])), int(np.floor(p[1] + t * direction[1]))
        return 0 <= y < mask.shape[0] and 0 <= x < mask.shape[1] and mask[y, x]
    if not inside(0.0):
        return None
    ends = []
    for sign in (-1, 1):
        t = 0.0
        while inside(sign * (t + 0.25)):
            t += 0.25
        ends.append(sign * t)
    return ends[1] - ends[0], (ends[0] + ends[1]) / 2


def grasp(mask, max_width_px):
    """Returns dict: point (x, y), tangent and jaw unit vectors, width, centerline (x, y), sagitta ratio."""
    mask = fill_holes(mask)
    dist = distance_to_edge(mask)
    path = longest_path(skeleton(mask))
    if len(path) >= 7:  # moving average, ends kept
        k = np.ones(7) / 7
        path[3:-3] = np.stack([np.convolve(path[:, i], k, "valid") for i in (0, 1)], 1)
    line = path[:, ::-1] + 0.5  # (x, y), pixel centres
    s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    order = np.argsort(np.abs(s - s[-1] / 2))  # middle of the centerline first

    def at(i):
        """Tangent, jaw direction and width along the jaws at centerline point i."""
        half = max(dist[int(line[i, 1]), int(line[i, 0])], 6.0)
        near = line[np.abs(s - s[i]) <= half]
        t = np.linalg.svd(near - near.mean(0))[2][0] if len(near) >= 2 else np.array([1.0, 0.0])
        jaw = np.array([-t[1], t[0]])
        ch = chord(mask, line[i], jaw)
        return t, jaw, None if ch is None else ch[0]

    i, fits = int(order[0]), False
    for k in order:  # nearest to the middle where the width along the jaws fits the gripper
        width = at(int(k))[2]
        if width is not None and width <= max_width_px and min(s[k], s[-1] - s[k]) >= 0.15 * s[-1]:
            i, fits = int(k), True
            break
    t, jaw, _ = at(i)
    u = line[-1] - line[0]
    span = np.linalg.norm(u)
    sag = float(np.abs((line - line[0]) @ np.array([-u[1], u[0]]) / span).max() / span) if span > 0 else 0.0
    return {"point": line[i], "tangent": t, "jaw": jaw, "fits": fits, "centerline": line, "sagitta": sag}


def straight(xy):
    """Straight PCA of 2D points (pixels or metres): centroid, long axis, PCA box midpoint and size.
    length and width are the 1st..99th percentile extents along and across the axis; ratio = ratio of the standard
    deviations along and across it."""
    xy = np.asarray(xy, float)
    c = xy.mean(0)
    d = xy - c
    ev, vecs = np.linalg.eigh(np.cov(d.T))
    major = vecs[:, 1] if vecs[0, 1] >= 0 else -vecs[:, 1]
    minor = np.array([-major[1], major[0]])
    a, b = d @ major, d @ minor
    a0, a1 = np.percentile(a, [1, 99])
    b0, b1 = np.percentile(b, [1, 99])
    return {"centroid": c, "axis": major, "box_mid": c + major * (a0 + a1) / 2 + minor * (b0 + b1) / 2,
            "length": a1 - a0, "width": b1 - b0, "ratio": float(np.sqrt(ev[1] / max(ev[0], 1e-12)))}


def select(mask, method, scale=1.0, max_width=None):
    """Pick a grasp on an object mask or top-down raster. scale = length of one pixel, max_width = widest graspable
    object in the same unit. Coordinates are pixels, x right (column), y down (row), pixel centres at +0.5.

    point / point_scaled: grasp point in pixels / multiplied by scale (add the raster origin yourself)
    axis_deg, jaw_deg:    long axis (or centerline tangent) and the direction the jaws close, degrees 0..180
    width:                object width along the jaw line through the point, scaled; None if the point is off the mask
    off_middle:           distance from the point to the middle of that width, scaled; None likewise

    Centroid, axis, box and ratio are measured on the mask exactly as the front end hands it over; holes are filled only
    for the width and the centerline.
    """
    if method not in METHODS:
        raise ValueError("method must be one of %s" % (METHODS,))
    ys, xs = np.nonzero(mask)
    mask = fill_holes(mask)
    s = straight(np.stack([xs, ys], 1) + 0.5)
    point, axis, used = s["centroid" if method == "centroid" else "box_mid"], s["axis"], "straight axis"
    if method == "centerline" and s["ratio"] >= RATIO_ELONGATED:
        g = grasp(mask, np.inf if max_width is None else max_width / scale)
        point, axis, used = g["point"], g["tangent"], "curved centerline"
    jaw = np.array([-axis[1], axis[0]])
    ch = chord(mask, point, jaw)
    deg = lambda v: float(np.degrees(np.arctan2(v[1], v[0])) % 180)
    return {"point": point, "point_scaled": point * scale, "axis": axis, "jaw": jaw, "axis_deg": deg(axis),
            "jaw_deg": deg(jaw), "width": None if ch is None else float(ch[0] * scale),
            "off_middle": None if ch is None else float(abs(ch[1]) * scale), "used": used, "ratio": s["ratio"],
            "reliable_angle": s["ratio"] >= RATIO_ELONGATED}
