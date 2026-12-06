#!/usr/bin/env python3
"""Build franka_grasp.usd: ground, table, pilot block, Franka, ZED-style stereo pair on the hand.

Covers steps 1-4 of isaac_sim_setup.md. No ROS (step 5 comes after the scene checks pass).

Run with Isaac Sim's own Python, from this folder:
    <isaac-sim-install>/python.sh build_scene.py            # headless, saves franka_grasp.usd
    <isaac-sim-install>/python.sh build_scene.py --gui      # open the window afterwards

Written for Isaac Sim 4.5+/5.x (isaacsim.* namespaces); falls back to omni.isaac.* for older ones.
NOT yet run: Isaac Sim was not found on this machine when this was written.
"""
import argparse
import json
import math
import os

ap = argparse.ArgumentParser()
ap.add_argument("--gui", action="store_true", help="keep the window open after building")
ap.add_argument("--out", default="franka_grasp.usd")
args = ap.parse_args()

from isaacsim import SimulationApp  # noqa: E402  (must precede other omni/pxr imports)

simulation_app = SimulationApp({"headless": not args.gui})

import omni.usd  # noqa: E402
from pxr import Gf, Sdf, Usd, UsdGeom, UsdLux, UsdPhysics  # noqa: E402

try:
    from isaacsim.storage.native import get_assets_root_path
except ImportError:
    from omni.isaac.core.utils.nucleus import get_assets_root_path

# ---------------------------------------------------------------- parameters
# All lengths in metres. Change here only; the values are also written to scene_params.json.
TABLE_SIZE = (1.2, 0.8, 0.75)  # x, y, height
TABLE_CENTER_XY = (0.40, 0.0)  # table spans x -0.20..1.00, so the arm base sits on its back edge
FRANKA_BASE = (0.0, 0.0, TABLE_SIZE[2])  # base on the table top. FIXED: do not move between runs.
# PLACEHOLDER block size: replace with the numbers you lock in requirements.md.
BLOCK_SIZE = (0.12, 0.04, 0.03)  # length, width, height
BLOCK_XY = (0.50, 0.0)
BLOCK_YAW_DEG = 0.0
BLOCK_MASS = 0.1  # kg, placeholder

# Hand-eye transform in the panda_hand frame (hand +Z = approach direction, down the fingers).
HAND_EYE_XYZ = (0.0, 0.0, 0.06)  # PLACEHOLDER: offset of the stereo-pair centre from the hand origin
ZED_BASELINE = 0.120  # ZED 2 / 2i. Confirm for your exact model. Left/right sit at +-baseline/2 on hand Y.
RES = (1280, 720)
CLIP = (0.1, 3.0)
# ZED 2 left-camera focal length ~ 2.1 mm lens; horizontal aperture sets the field of view.
FOCAL_MM = 2.1
H_APERTURE_MM = 4.8 * (FOCAL_MM / 2.1)  # PLACEHOLDER: set from your ZED model's real HFOV.

FRANKA_CANDIDATES = [
    "/Isaac/Robots/FrankaRobotics/FrankaPanda/franka.usd",  # 5.x
    "/Isaac/Robots/Franka/franka.usd",  # 4.x
]

# ---------------------------------------------------------------- helpers
ctx = omni.usd.get_context()
ctx.new_stage()
stage = ctx.get_stage()
UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
UsdGeom.SetStageMetersPerUnit(stage, 1.0)
world = UsdGeom.Xform.Define(stage, "/World")
stage.SetDefaultPrim(world.GetPrim())


def set_pose(prim, xyz, rot_xyz_deg=(0, 0, 0), scale=None):
    xf = UsdGeom.Xformable(prim)
    xf.ClearXformOpOrder()
    xf.AddTranslateOp().Set(Gf.Vec3d(*xyz))
    if any(rot_xyz_deg):
        xf.AddRotateXYZOp().Set(Gf.Vec3f(*rot_xyz_deg))
    if scale is not None:
        xf.AddScaleOp().Set(Gf.Vec3f(*scale))


def make_box(path, size, xyz, yaw_deg=0.0, color=(0.6, 0.6, 0.6)):
    # Cube size=1 is a 1 m edge, so scale = full dimensions.
    cube = UsdGeom.Cube.Define(stage, path)
    cube.GetSizeAttr().Set(1.0)
    cube.CreateDisplayColorAttr([Gf.Vec3f(*color)])
    set_pose(cube.GetPrim(), xyz, (0, 0, yaw_deg), scale=size)
    UsdPhysics.CollisionAPI.Apply(cube.GetPrim())
    return cube.GetPrim()


# ---------------------------------------------------------------- 1. scene: light, physics, ground
sun = UsdLux.DistantLight.Define(stage, "/World/Sun")
sun.CreateIntensityAttr(3000)
set_pose(sun.GetPrim(), (0, 0, 0), (-50, 0, 0))

scene = UsdPhysics.Scene.Define(stage, "/World/PhysicsScene")
scene.CreateGravityDirectionAttr(Gf.Vec3f(0, 0, -1))
scene.CreateGravityMagnitudeAttr(9.81)

make_box("/World/Ground", (20.0, 20.0, 0.1), (0, 0, -0.05), color=(0.35, 0.35, 0.35))

# ---------------------------------------------------------------- 2. table and block
make_box("/World/Table", TABLE_SIZE, (TABLE_CENTER_XY[0], TABLE_CENTER_XY[1], TABLE_SIZE[2] / 2), color=(0.55, 0.4, 0.25))

block = make_box(
    "/World/Block",
    BLOCK_SIZE,
    (BLOCK_XY[0], BLOCK_XY[1], TABLE_SIZE[2] + BLOCK_SIZE[2] / 2 + 0.001),
    yaw_deg=BLOCK_YAW_DEG,
    color=(0.8, 0.15, 0.15),
)
UsdPhysics.RigidBodyAPI.Apply(block)
UsdPhysics.MassAPI.Apply(block).CreateMassAttr(BLOCK_MASS)

# ---------------------------------------------------------------- 3. Franka
root = get_assets_root_path()
if root is None:
    raise RuntimeError("Isaac asset root not found. Check the Nucleus / asset-pack setup.")
franka_usd = None
for rel in FRANKA_CANDIDATES:
    if Sdf.Layer.FindOrOpen(root + rel):
        franka_usd = root + rel
        break
if franka_usd is None:
    raise RuntimeError("Franka USD not found under %s (tried %s)" % (root, FRANKA_CANDIDATES))

franka = stage.DefinePrim("/World/Franka", "Xform")
franka.GetReferences().AddReference(franka_usd)
set_pose(franka, FRANKA_BASE)

hand = next((p for p in Usd.PrimRange(franka) if p.GetName() == "panda_hand"), None)
if hand is None:
    raise RuntimeError("panda_hand not found under /World/Franka. Inspect the Stage tree and fix the lookup.")
print("hand prim:", hand.GetPath())

# ---------------------------------------------------------------- 4. stereo pair on the hand
# USD cameras look down their own -Z. Rotating 180 deg about X sends camera -Z to hand +Z (approach direction).
cam_paths = {}
for name, side in (("zed_left", +1), ("zed_right", -1)):
    path = str(hand.GetPath()) + "/" + name
    cam = UsdGeom.Camera.Define(stage, path)
    cam.GetFocalLengthAttr().Set(FOCAL_MM)
    cam.GetHorizontalApertureAttr().Set(H_APERTURE_MM)
    cam.GetVerticalApertureAttr().Set(H_APERTURE_MM * RES[1] / RES[0])
    cam.GetClippingRangeAttr().Set(Gf.Vec2f(*CLIP))
    xyz = (HAND_EYE_XYZ[0], HAND_EYE_XYZ[1] + side * ZED_BASELINE / 2, HAND_EYE_XYZ[2])
    set_pose(cam.GetPrim(), xyz, (180, 0, 0))
    cam_paths[name] = path

# ---------------------------------------------------------------- save + record
out = os.path.abspath(args.out)
stage.GetRootLayer().Export(out)
params = {
    "usd": out,
    "franka_usd": franka_usd,
    "hand_prim": str(hand.GetPath()),
    "cameras": cam_paths,
    "table_size": TABLE_SIZE,
    "table_center_xy": TABLE_CENTER_XY,
    "franka_base": FRANKA_BASE,
    "block_size": BLOCK_SIZE,
    "block_xy": BLOCK_XY,
    "block_yaw_deg": BLOCK_YAW_DEG,
    "hand_eye_xyz_in_panda_hand": HAND_EYE_XYZ,
    "hand_eye_rot_xyz_deg": (180, 0, 0),
    "zed_baseline_m": ZED_BASELINE,
    "resolution": RES,
    "clip_m": CLIP,
    "focal_mm": FOCAL_MM,
    "h_aperture_mm": H_APERTURE_MM,
}
with open(os.path.join(os.path.dirname(out), "scene_params.json"), "w") as f:
    json.dump(params, f, indent=2)
print("saved", out)

# ---------------------------------------------------------------- settle check (checklist items 2 and 3)
from omni.timeline import get_timeline_interface  # noqa: E402

get_timeline_interface().play()
cache = UsdGeom.XformCache()
for _ in range(240):
    simulation_app.update()
cache.Clear()
bz = cache.GetLocalToWorldTransform(block).ExtractTranslation()[2]
hz = cache.GetLocalToWorldTransform(hand).ExtractTranslation()
expected = TABLE_SIZE[2] + BLOCK_SIZE[2] / 2
print("block z after 240 frames: %.4f (expected ~%.4f)" % (bz, expected))
print("hand world position: (%.3f, %.3f, %.3f)" % tuple(hz))
ok = abs(bz - expected) < 0.01
print("SETTLE CHECK:", "PASS" if ok else "FAIL (block fell through or moved)")

if args.gui:
    while simulation_app.is_running():
        simulation_app.update()
simulation_app.close()
