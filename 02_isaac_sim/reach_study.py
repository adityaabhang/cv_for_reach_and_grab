#!/usr/bin/env python3
"""Which camera views can the FR3 reach safely, over many random object positions? No physics, no camera.

    <isaac-sim>/python.sh reach_study.py --scene scene/franka_grasp.usd --out NEW.json

Runs the kinematics code of run_vision.py itself (the block between "def within" and the cameras section),
so the study and the pipeline cannot drift apart. The true block position stands in for the View 0 centroid.
"""
import argparse
import json
import math
import os
import re
import textwrap

ap = argparse.ArgumentParser()
ap.add_argument("--scene", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--n", type=int, default=200)
args = ap.parse_args()

from isaacsim import SimulationApp  # noqa: E402

app = SimulationApp({"headless": True})

import numpy as np  # noqa: E402
import yaml  # noqa: E402
from isaacsim.core.utils.extensions import enable_extension, get_extension_path_from_name  # noqa: E402

import vision_core as vc  # noqa: E402

enable_extension("isaacsim.robot_motion.motion_generation")
app.update()
from isaacsim.robot_motion.motion_generation import LulaKinematicsSolver  # noqa: E402

here = os.path.dirname(os.path.abspath(__file__))
source = open(os.path.join(here, "run_vision.py")).read()
ns = {"np": np, "math": math, "vc": vc}
for name in ("TCP", "STANDOFF", "VIEW0_HEIGHT", "HALT_ABOVE", "SAFE_Z", "TOP_ROLL"):
    ns[name] = float(re.search(r"^%s = ([0-9.]+)" % name, source, re.M).group(1))
exec(re.search(r"^LIMITS = \[.*?\]  #", source, re.M | re.S).group(0), ns)
exec(re.search(r"^def T_from.*?return T\n", source, re.M | re.S).group(0), ns)
params = json.load(open(os.path.join(os.path.dirname(args.scene), "scene_params.json")))
cfg = os.path.join(get_extension_path_from_name("isaacsim.robot_motion.motion_generation"), "motion_policy_configs", "FR3")
descr = os.path.join(cfg, "rmpflow", "fr3_robot_description.yaml")
ik = LulaKinematicsSolver(descr, os.path.join(cfg, "fr3.urdf"))
ik.set_robot_base_pose(np.zeros(3), np.array([1.0, 0.0, 0.0, 0.0]))
offset = np.array(params["hand_eye_xyz_in_panda_hand"], float)
HOME = [float(v) for v in yaml.safe_load(open(descr))["default_q"]][:7]
ns.update(ik=ik, offset=offset, params=params, HOME=HOME, tip_below=0.0089,
          T_hand_cam=ns["T_from"](np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]], float), offset))
body = source[source.index("    def within(q):"):source.index("    # ---- cameras and resource use")]
exec(textwrap.dedent(body), ns)
view_pose, grasp_hand, lowest, SAFE_Z, STANDOFF = (ns[k] for k in ("view_pose", "grasp_hand", "lowest", "SAFE_Z", "STANDOFF"))


def route_clear(start, q1, back):
    """Same routes as safe_move."""
    routes = [[q1], [HOME, q1]] + ([[back, q1], [HOME, back, q1]] if back is not None else [])
    return any(min(lowest(a, b) for a, b in zip([start] + p[:-1], p)) >= SAFE_Z for p in routes)


def move_to_view(start, target, tilt, azimuth, rolls=(0.0,)):
    for roll in rolls:
        q, _ = view_pose(target, tilt, STANDOFF, start, roll, azimuth)
        if q is not None:
            break
    if q is None:
        return None, "unreachable"
    back, _ = view_pose(target, tilt, STANDOFF + 0.12, q, roll, azimuth)
    return (q, "") if route_clear(start, q, back) else (None, "no clear path")


# Second view: what run_vision.py did ("+45 only") against falling back to a side view. Third view as in run_vision.py.
SECOND = {"+45 only": [(45, 0)], "+45 else left or right": [(45, 0), (45, 90), (45, -90)]}
THIRD = [(-45, 0), (45, 90), (45, -90)]
STANDOFFS = (0.35, 0.32)
results = {"%s @ %.2f m" % (k, d): {"ok": 0, "why": {}, "fallback_used": 0} for k in SECOND for d in STANDOFFS}
q0, _ = view_pose(np.array([sum(vc.WORKSPACE_X) / 2, 0.0, 0.0]), 0, ns["VIEW0_HEIGHT"], HOME)
if q0 is None:
    raise SystemExit("View 0 unreachable")
L, height = params["block_size"][0], params["block_size"][2]


def first_reachable(start, target, options):
    why = ""
    for tilt, az in options:
        q, why = move_to_view(start, target, tilt, az)
        if q is not None:
            return q, (tilt, az), ""
    return None, None, why


for i in range(args.n):
    rng = np.random.default_rng(9000 + i)  # study seeds, never used for a scored batch
    x = rng.uniform(vc.WORKSPACE_X[0] + L / 2, vc.WORKSPACE_X[1] - L / 2)
    y = rng.uniform(vc.WORKSPACE_Y[0] + L / 2, vc.WORKSPACE_Y[1] - L / 2)
    yaw = rng.uniform(0, 180)
    target = np.array([x, y, 0.015])
    for standoff in STANDOFFS:
        ns["STANDOFF"] = standoff  # view_pose takes the distance as an argument, this is what move_to_view passes
        STANDOFF = standoff
        top, why_top = move_to_view(q0, target, 0, 0, (ns["TOP_ROLL"], -ns["TOP_ROLL"]))
        for name, options in SECOND.items():
            r = results["%s @ %.2f m" % (name, standoff)]
            if top is None:
                stage = "top " + why_top
            else:
                q2, used, why = first_reachable(top, target, options)
                stage = "" if q2 is not None else "second view " + why
            if not stage:
                r["fallback_used"] += used != (45, 0)
                q3, _, why = first_reachable(q2, target, [o for o in THIRD if o != used])
                if q3 is None:
                    stage = "third " + why
                else:
                    above, gy = grasp_hand([x, y], height + ns["HALT_ABOVE"], yaw, q3)
                    if above is None or grasp_hand([x, y], height / 2, gy, above)[0] is None:
                        stage = "grasp unreachable"
                    elif not route_clear(q3, above, None):
                        stage = "no clear path to grasp"
            if stage:
                r["why"][stage] = r["why"].get(stage, 0) + 1
            else:
                r["ok"] += 1
    if i % 20 == 19:
        with open(args.out, "w") as f:
            json.dump({"positions": i + 1, "results": results}, f, indent=1)
with open(args.out, "w") as f:
    json.dump({"positions": args.n, "results": results}, f, indent=1)
app.close()
