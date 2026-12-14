"""PCA grasp vision, numpy only, shared by the Isaac Sim run and the ROS check.

Thresholds are the values approved in franka-pca-grasp/assumptions.md (#18-#21).
All clouds are in the robot base frame, metres.
"""
import math
import os
import sys

import numpy as np

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "01_algorithm"))  # repository layout
import curved_axis as core  # noqa: E402

WORKSPACE_X, WORKSPACE_Y = (0.30, 0.60), (-0.15, 0.15)  # assumption #1
PLANE_TOL = 0.004
VOXEL = 0.002
EPS_VIEW0, EPS_CLOSE, MIN_PTS, MIN_CLUSTER = 0.007, 0.005, 15, 50
CROP_RADIUS = 0.09
RATIO_REJECT = 1.5
MAX_OBJECT_HEIGHT = 0.08  # proposed: keeps the arm's own links out of the object cloud


def quat_wxyz(R):
    """Rotation matrix to quaternion, stable for 180 degree turns (divides by the largest component)."""
    R = np.asarray(R, float)
    sq = [1 + R[0, 0] + R[1, 1] + R[2, 2], 1 + R[0, 0] - R[1, 1] - R[2, 2],
          1 - R[0, 0] + R[1, 1] - R[2, 2], 1 - R[0, 0] - R[1, 1] + R[2, 2]]
    i = int(np.argmax(sq))
    s = 2 * math.sqrt(sq[i])
    a, b, c = R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]
    d, e, f = R[0, 1] + R[1, 0], R[0, 2] + R[2, 0], R[1, 2] + R[2, 1]
    q = [[s / 4, a / s, b / s, c / s], [a / s, s / 4, d / s, e / s],
         [b / s, d / s, s / 4, f / s], [c / s, e / s, f / s, s / 4]][i]
    return np.array(q)


def cloud(depth, K, T_base_cam):
    """Back-project a distance-to-image-plane depth image (optical frame: x right, y down, z forward)."""
    fx, fy, cx, cy = K
    v, u = np.nonzero(np.isfinite(depth) & (depth > 0.05) & (depth < 1.5))
    z = depth[v, u].astype(float)
    p = np.stack([(u + 0.5 - cx) * z / fx, (v + 0.5 - cy) * z / fy, z], 1)
    return p @ T_base_cam[:3, :3].T + T_base_cam[:3, 3], np.stack([u, v], 1)


def fit_plane(p, seed=0):
    """RANSAC plane; returns (unit normal pointing up, d) with n.p + d = height above the plane."""
    rng = np.random.default_rng(seed)
    s = p[rng.choice(len(p), min(len(p), 4000), replace=False)]
    best = None
    for _ in range(200):
        a, b, c = s[rng.choice(len(s), 3, replace=False)]
        n = np.cross(b - a, c - a)
        norm = np.linalg.norm(n)
        if norm < 1e-9:
            continue
        n /= norm
        inl = np.abs((s - a) @ n) < PLANE_TOL
        if best is None or inl.sum() > best.sum():
            best = inl
    q = s[best]
    mean = q.mean(0)
    n = np.linalg.svd(q - mean, full_matrices=False)[2][2]
    if n[2] < 0:
        n = -n
    return n, -float(n @ mean)


def voxel(p):
    # half-cell shift: table-referenced surfaces (e.g. a 30 mm top) must not sit on a cell boundary
    _, idx = np.unique(np.floor(p / VOXEL + 0.5).astype(int), axis=0, return_index=True)
    return p[np.sort(idx)]


def dbscan(p, eps):
    """Clusters (largest first) with at least MIN_CLUSTER points."""
    cells = {}
    keys = np.floor(p / eps).astype(int)
    for i, k in enumerate(map(tuple, keys)):
        cells.setdefault(k, []).append(i)
    offsets = [(a, b, c) for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1)]
    nbrs = []
    for i, (a, b, c) in enumerate(keys):
        cand = [j for da, db, dc in offsets for j in cells.get((a + da, b + db, c + dc), ())]
        cand = np.array(cand)
        nbrs.append(cand[np.sum((p[cand] - p[i]) ** 2, 1) <= eps * eps])
    core = np.array([len(n) >= MIN_PTS for n in nbrs])
    label = np.full(len(p), -1)
    k = 0
    for i in range(len(p)):
        if not core[i] or label[i] >= 0:
            continue
        stack = [i]
        label[i] = k
        while stack:
            for j in nbrs[stack.pop()]:
                if label[j] < 0:
                    label[j] = k
                    if core[j]:
                        stack.append(j)
        k += 1
    out = [p[label == c] for c in range(k)]
    return sorted((c for c in out if len(c) >= MIN_CLUSTER), key=len, reverse=True)


def above_table(p, region):
    """Fit the table inside `region` (boolean mask), return (object points, normal, d)."""
    q = p[region]
    n, d = fit_plane(q)
    h = q @ n + d
    return q[(h > PLANE_TOL) & (h < MAX_OBJECT_HEIGHT)], n, d


def view0(depth, K, T_base_cam):
    """Rough localisation. Returns dict with clusters count, centroid and the cluster."""
    p, _ = cloud(depth, K, T_base_cam)
    m = (p[:, 0] > WORKSPACE_X[0]) & (p[:, 0] < WORKSPACE_X[1]) & (p[:, 1] > WORKSPACE_Y[0]) & (p[:, 1] < WORKSPACE_Y[1])
    if m.sum() < 1000:
        return {"clusters": 0}
    obj, n, d = above_table(p, m)
    found = dbscan(voxel(obj), EPS_VIEW0) if len(obj) else []
    out = {"clusters": len(found), "normal": n, "d": d}
    if len(found) == 1:
        out.update(centroid=found[0].mean(0), points=found[0])
    return out


def merge(views, K, rough):
    """views: list of (depth, T_base_cam). Table removed per view, then merged and clustered (#20)."""
    parts, planes = [], []
    for depth, T in views:
        p, _ = cloud(depth, K, T)
        near = np.hypot(p[:, 0] - rough[0], p[:, 1] - rough[1])
        if (near < 0.15).sum() < 1000:
            return {"clusters": 0, "plane_z": [], "plane_tilt_deg": 0.0, "plane_spread_m": 0.0}
        obj, n, d = above_table(p, near < 0.15)
        obj = obj[np.hypot(obj[:, 0] - rough[0], obj[:, 1] - rough[1]) < CROP_RADIUS]
        parts.append(obj)
        planes.append((n, d))
    tilt = max(math.degrees(math.acos(min(1.0, float(a[0] @ b[0])))) for a in planes for b in planes)
    z = [-(d + n[0] * rough[0] + n[1] * rough[1]) / n[2] for n, d in planes]
    found = dbscan(voxel(np.vstack(parts)), EPS_CLOSE)
    out = {"clusters": len(found), "plane_z": z, "plane_tilt_deg": tilt, "plane_spread_m": max(z) - min(z)}
    if len(found) == 1:
        out["points"] = found[0]
    return out


def pca(points, table_z):
    """Straight PCA of the cloud seen from above (curved_axis.straight). ratio here is length / width of the box."""
    c = points.mean(0)
    s = core.straight(points[:, :2])
    major = s["axis"]
    return {
        "centroid": c, "axis": major, "yaw_deg": math.degrees(math.atan2(major[1], major[0])) % 180,
        "length": s["length"], "width": s["width"], "ratio": s["length"] / s["width"],
        "height": float(np.percentile(points[:, 2], 99) - table_z), "grasp_xy": s["box_mid"],  # midpoint of the longest side
    }


def view_object(depth, K, T_base_cam, rough):
    """One capture pose on its own: object points near the rough centroid and their pixels (u, v)."""
    c, px = cloud(depth, K, T_base_cam)
    near = np.hypot(c[:, 0] - rough[0], c[:, 1] - rough[1]) < 0.15
    obj, plane, _ = above_table(c, near)
    obj = obj[np.hypot(obj[:, 0] - rough[0], obj[:, 1] - rough[1]) < CROP_RADIUS]
    found = dbscan(voxel(obj), EPS_CLOSE) if len(obj) else []
    if not found:
        return None
    pts = max(found, key=len)
    local = (pts - T_base_cam[:3, 3]) @ T_base_cam[:3, :3]
    u = K[0] * local[:, 0] / local[:, 2] + K[2]
    v = K[1] * local[:, 1] / local[:, 2] + K[3]
    return {"points": pts, "pixels": np.stack([u, v], 1)}


def line_angle_deg(xy):
    """Long-axis angle of 2D points, 0..180."""
    w, e = np.linalg.eigh(np.cov(np.asarray(xy).T))
    a = e[:, np.argmax(w)]
    return float(np.degrees(np.arctan2(a[1], a[0])) % 180)
