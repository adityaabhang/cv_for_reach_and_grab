"""ShapeNetSem OBJ -> small JSON (metres, lying flat: longest side x, shortest z). Run with: python3 -I make_shapes.py SHAPENET_DIR OUT_DIR

Reads vertex and face lines only. Size = OBJ units x the metadata unit; if the unit is missing, the metadata
aligned.dims give the size. `scale` is an extra factor for models that are larger than the gripper can take.
"""
import csv
import json
import sys

import numpy as np

SHAPES = [  # name, id, scale, mass kg (mass is assumed)
    ("banana_a", "5b102f0f4ceccf3aec8b4278552324cf", 1.0, 0.12),
    ("banana_b", "a62129fa3fe48f0197d8a3751675d89f", 1.0, 0.12),
    ("banana_c", "e36e008ee74c2ffcf338a37c4adf9d76", 1.0, 0.10),
    ("carrot", "3ffae4454d205ac8bf23a820d8bbc1f8", 0.85, 0.08),
    ("bottle_jacquard", "b1f4459eae651d4a1e4a40c5ca6a557d", 0.85, 0.10),
    ("ball_jacquard", "2f486fc43af412df22ebff72a57eff4", None, 0.06),  # scaled to 45 mm
    # irregular shapes (14 Dec)
    ("hammer", "5d4da30b", 1.0, 0.15),
    ("donut", "3fd99392", 1.0, 0.06),
    ("mug", "1ea9ea99", 1.0, 0.20),
]
root, out = sys.argv[1], sys.argv[2]
meta = {r["fullId"][4:]: r for r in csv.DictReader(open(root + "/metadata.csv"))}
for name, mid, scale, mass in SHAPES:
    ids = [k for k in meta if k.startswith(mid[:24])]
    if len(ids) != 1:
        sys.exit("%s: id %s matched %d models" % (name, mid, len(ids)))
    mid = ids[0]
    v, f = [], []
    for line in open("%s/models-OBJ/models/%s.obj" % (root, mid), errors="replace"):
        p = line.split()
        if p[:1] == ["v"]:
            v.append([float(x) for x in p[1:4]])
        elif p[:1] == ["f"]:
            idx = [int(x.split("/")[0]) for x in p[1:]]
            idx = [i - 1 if i > 0 else len(v) + i for i in idx]
            f += [[idx[0], idx[i], idx[i + 1]] for i in range(1, len(idx) - 1)]
    v = np.array(v)
    ext = v.max(0) - v.min(0)
    r = meta[mid]
    if r["unit"]:
        k, how = float(r["unit"]), "metadata unit"
    else:
        dims = [float(x) for x in r["aligned.dims"].replace("\\", "").split(",")]
        k, how = max(dims) / 100 / ext.max(), "metadata aligned.dims (no unit given)"
    if scale is None:
        scale = 0.045 / (ext.max() * k)
    order = np.argsort(-ext)  # longest, middle, shortest
    v = v[:, order] * k * scale
    odd = int(np.linalg.det(np.eye(3)[order])) < 0
    if odd:
        v[:, 1] *= -1  # keep it a rotation, not a mirror image
    v -= [(v[:, 0].max() + v[:, 0].min()) / 2, (v[:, 1].max() + v[:, 1].min()) / 2, v[:, 2].min()]
    size = (v.max(0) - v.min(0)).round(4).tolist()
    with open("%s/%s.json" % (out, name), "x") as fh:
        json.dump({"name": name, "shapenet_id": mid, "category": r["category"], "size_m": size, "size_from": how,
                   "extra_scale": round(float(scale), 4), "mass_kg": mass, "points": v.round(5).tolist(), "faces": f}, fh)
    print(name, mid[:8], "size mm", [round(1000 * s) for s in size], "scale", round(float(scale), 3), how, len(f), "faces")
