"""Sim front end: 3D grasp from a merged object cloud (base frame, metres). numpy only.

The grasp is picked by the shared core, curved_axis.select (methods "centroid", "box", "centerline"), on a 2.5 mm
top-down raster of the cloud. Returns X, Y and the object's own height at the grasp point.
"""

import numpy as np

import vision_core as vc  # first: it puts the core's folder on the path
import curved_axis as C

CELL = 0.0025
MAX_WIDTH = C.MAX_WIDTH


def topdown_mask(points):
    lo = points[:, :2].min(0) - 4 * CELL
    idx = np.floor((points[:, :2] - lo) / CELL).astype(int)
    m = np.zeros((idx[:, 1].max() + 5, idx[:, 0].max() + 5), bool)
    m[idx[:, 1], idx[:, 0]] = True
    for _ in range(2):  # close the gaps between cloud points: dilate twice, erode twice
        m = m | np.roll(m, 1, 0) | np.roll(m, -1, 0) | np.roll(m, 1, 1) | np.roll(m, -1, 1)
    for _ in range(2):
        m = m & np.roll(m, 1, 0) & np.roll(m, -1, 0) & np.roll(m, 1, 1) & np.roll(m, -1, 1)
    return m, lo


def plan(points, table_z, method):
    """Sim front end: rasterise the cloud top-down, let the shared core pick the grasp, add height from the cloud."""
    r = vc.pca(points, table_z)
    mask, lo = topdown_mask(points)
    g = C.select(C.fill_holes(mask), method, scale=CELL, max_width=MAX_WIDTH)
    xy = lo + g["point_scaled"]
    near = points[np.hypot(*(points[:, :2] - xy).T) < 0.012]
    top = float(np.percentile((near if len(near) else points)[:, 2], 95) - table_z)
    return {"xy": xy, "yaw_deg": g["axis_deg"], "used": g["used"], "local_height": top, "width": g["width"],
            "ratio": g["ratio"], "length": float(r["length"]), "height": r["height"], "centroid": r["centroid"]}
