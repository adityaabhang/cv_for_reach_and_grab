#!/usr/bin/env python3
"""Build franka_grasp.usd: ground, table, pilot block, Franka, D435i depth camera on the hand.

Covers steps 1-4 of isaac_sim_setup.md. No ROS (step 5 comes after the scene checks pass).

Run with Isaac Sim's own Python, from this folder:
    <isaac-sim-install>/python.sh build_scene.py            # headless, saves franka_grasp.usd
    <isaac-sim-install>/python.sh build_scene.py --gui      # open the window afterwards

Run on Isaac Sim 6.0.0-rc (isaaclab_arena container), which also needs torch on PYTHONPATH.
"""
import argparse
import json
import math
import os

ap = argparse.ArgumentParser()
ap.add_argument("--gui", action="store_true", help="keep the window open after building")
ap.add_argument("--out", default="franka_grasp.usd")
ap.add_argument("--block", type=float, nargs=3, default=(0.12, 0.04, 0.03), metavar=("L", "W", "H"), help="metres")
ap.add_argument("--yaw", type=float, default=0.0, help="block long-axis yaw, degrees")
ap.add_argument("--mass", type=float, default=0.1, help="kg")
ap.add_argument("--robot", choices=("panda", "fr3"), default="panda")
args = ap.parse_args()

from isaacsim import SimulationApp  # noqa: E402  (must precede other omni/pxr imports)

simulation_app = SimulationApp({"headless": not args.gui})

import omni.usd  # noqa: E402
from pxr import Gf, PhysxSchema, Sdf, Usd, UsdGeom, UsdLux, UsdPhysics, UsdShade  # noqa: E402

try:
    from isaacsim.storage.native import get_assets_root_path
except ImportError:
    from omni.isaac.core.utils.nucleus import get_assets_root_path

# ---------------------------------------------------------------- parameters
# All lengths in metres. Change here only; the values are also written to scene_params.json.
TABLE_SIZE = (1.2, 0.8, 0.75)  # x, y, height
TABLE_CENTER_XY = (0.40, 0.0)  # table spans x -0.20..1.00, so the arm base sits on its back edge
FRANKA_BASE = (0.0, 0.0, TABLE_SIZE[2])  # base on the table top. FIXED: do not move between runs.
# Block size: the default is a PLACEHOLDER until requirements.md fixes it; override with --block.
BLOCK_SIZE = tuple(args.block)  # length, width, height
BLOCK_XY = (0.50, 0.0)
BLOCK_YAW_DEG = args.yaw
BLOCK_MASS = args.mass

# Hand-eye transform in the panda_hand frame (hand +Z = approach direction, down the fingers).
# Beside the hand (+X), clear of the hand body, which spans about +-0.03 in X and +-0.10 in Y.
HAND_EYE_XYZ = (0.07, 0.0, 0.02)  # ASSUMED mount: D435i depth origin in the hand frame, looking along the fingers
RES = (1280, 720)
CLIP = (0.1, 3.0)  # render clip only; run_vision.py drops depth below the D435i minimum
HFOV_DEG = 87.0  # ASSUMED D435i depth field of view (nominal, from memory); square pixels
FOCAL_MM = 1.93
H_APERTURE_MM = 2 * FOCAL_MM * math.tan(math.radians(HFOV_DEG / 2))

FRANKA_CANDIDATES = [
    "/Isaac/Robots/FrankaRobotics/FrankaPanda/franka.usd",  # 5.x
    "/Isaac/Robots/Franka/franka.usd",  # 4.x
]
if args.robot == "fr3":
    FRANKA_CANDIDATES = ["/Isaac/Robots/FrankaRobotics/FrankaFR3/fr3.usd"]
HAND_NAME = "panda_hand" if args.robot == "panda" else "fr3_hand"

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

hand = next((p for p in Usd.PrimRange(franka) if p.GetName() == HAND_NAME), None)
if hand is None:
    raise RuntimeError("%s not found under /World/Franka: %s" % (HAND_NAME, [p.GetName() for p in Usd.PrimRange(franka)]))
print("hand prim:", hand.GetPath())

# ---------------------------------------------------------------- 4. depth camera on the hand
# USD cameras look down their own -Z. Rotate (180, 0, 90): view along hand +Z, image right along hand +Y.
path = str(hand.GetPath()) + "/d435i_depth"
cam = UsdGeom.Camera.Define(stage, path)
cam.GetFocalLengthAttr().Set(FOCAL_MM)
cam.GetHorizontalApertureAttr().Set(H_APERTURE_MM)
cam.GetVerticalApertureAttr().Set(H_APERTURE_MM * RES[1] / RES[0])
cam.GetClippingRangeAttr().Set(Gf.Vec2f(*CLIP))
set_pose(cam.GetPrim(), HAND_EYE_XYZ, (180, 0, 90))
cam_paths = {"depth": path}

# ---------------------------------------------------------------- grasp physics and recording view
# Block friction (assumed values).
mat = UsdShade.Material.Define(stage, "/World/GripMaterial")
friction = UsdPhysics.MaterialAPI.Apply(mat.GetPrim())
friction.CreateStaticFrictionAttr(0.8)
friction.CreateDynamicFrictionAttr(0.6)
UsdShade.MaterialBindingAPI.Apply(block).Bind(mat, UsdShade.Tokens.weakerThanDescendants, "physics")
# Arm links ignore gravity, standing in for the real controller's gravity compensation.
for p in Usd.PrimRange(franka):
    if p.HasAPI(UsdPhysics.RigidBodyAPI):
        PhysxSchema.PhysxRigidBodyAPI.Apply(p).CreateDisableGravityAttr(True)

# Joint state read-back, and a position drive on any joint the asset left without one.
drives = {}
for p in Usd.PrimRange(franka):
    kind = "angular" if p.IsA(UsdPhysics.RevoluteJoint) else "linear" if p.IsA(UsdPhysics.PrismaticJoint) else None
    if kind is None:
        continue
    PhysxSchema.JointStateAPI.Apply(p, kind)
    schemas = [str(a) for a in p.GetAppliedSchemas()]
    if any("Mimic" in a for a in schemas):
        drives[p.GetName()] = "mimic joint, follows its partner, no drive: %s" % schemas
        continue
    drive = UsdPhysics.DriveAPI.Apply(p, kind)
    stiffness, damping = drive.GetStiffnessAttr().Get(), drive.GetDampingAttr().Get()
    if not stiffness:
        stiffness, damping = (400.0, 80.0) if kind == "angular" else (2000.0, 100.0)
        drive.CreateStiffnessAttr(stiffness)
        drive.CreateDampingAttr(damping)
    drives[p.GetName()] = [stiffness, damping, drive.GetMaxForceAttr().Get()]

UsdLux.DomeLight.Define(stage, "/World/Dome").CreateIntensityAttr(250)
view = UsdGeom.Camera.Define(stage, "/World/ViewCam")
view.CreateFocalLengthAttr(28.0)
view.CreateHorizontalApertureAttr(36.0)
view.CreateVerticalApertureAttr(36.0 * 9 / 16)
view.CreateClippingRangeAttr(Gf.Vec2f(0.05, 100.0))  # the USD default near clip of 1 m cuts the scene open
look = Gf.Matrix4d().SetLookAt(Gf.Vec3d(1.35, -0.85, 1.35), Gf.Vec3d(0.30, 0.0, 1.05), Gf.Vec3d(0, 0, 1))
UsdGeom.Xformable(view).AddTransformOp().Set(look.GetInverse())

# ---------------------------------------------------------------- save + record
out = os.path.abspath(args.out)
stage.GetRootLayer().Export(out)
params = {
    "usd": out,
    "franka_usd": franka_usd,
    "robot": args.robot,
    "joint_drives_stiffness_damping_maxforce": drives,
    "block_friction_static_dynamic": [0.8, 0.6],
    "hand_prim": str(hand.GetPath()),
    "cameras": cam_paths,
    "table_size": TABLE_SIZE,
    "table_center_xy": TABLE_CENTER_XY,
    "franka_base": FRANKA_BASE,
    "block_size": BLOCK_SIZE,
    "block_xy": BLOCK_XY,
    "block_yaw_deg": BLOCK_YAW_DEG,
    "hand_eye_xyz_in_panda_hand": HAND_EYE_XYZ,
    "hand_eye_rot_xyz_deg": (180, 0, 90),
    "camera": "D435i depth (assumed mount and field of view)",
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
with open(os.path.join(os.path.dirname(out), "settle_check.json"), "w") as f:
    json.dump({"block_z": bz, "expected_z": expected, "hand_world_xyz": list(hz), "pass": bool(ok)}, f, indent=2)

if args.gui:
    while simulation_app.is_running():
        simulation_app.update()
simulation_app.close()
