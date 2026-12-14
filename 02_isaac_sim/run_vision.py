#!/usr/bin/env python3
"""One vision-first grasp run in Isaac Sim (FR3, eye-in-hand). The grasp comes only from the camera.

    <isaac-sim>/python.sh run_vision.py --scene scene/franka_grasp.usd --run-id 1 --seed 1001 --outdir NEW_DIR
    (--debug uses the single fixed Stage 1 pose instead of the seed)

Writes run_NN.mp4, run_NN.json (log), run_NN_views.npz (depth + joints, for the ROS check), or error.txt.
The simulator's true block pose is used only to place the block and to score the result.
"""
import argparse
import json
import math
import os
import subprocess
import traceback

ap = argparse.ArgumentParser()
ap.add_argument("--scene", required=True)
ap.add_argument("--outdir", required=True)
ap.add_argument("--run-id", type=int, required=True)
ap.add_argument("--seed", type=int, required=True)
ap.add_argument("--debug", action="store_true")
ap.add_argument("--trim", type=float, default=0.05, help="integral correction gain per step while settling")
ap.add_argument("--ik-tol", type=float, help="IK position (m) and orientation tolerance; default: the library's")
args = ap.parse_args()
os.makedirs(args.outdir)

from isaacsim import SimulationApp  # noqa: E402

app = SimulationApp({"headless": True, "width": 1280, "height": 720})

HZ = 60
TCP = 0.1034
RES = (1280, 720)
STANDOFF = 0.35  # proposed for D435i (was 0.25, assumption #5): its minimum depth is about 0.28 m
MIN_DEPTH = 0.28  # ASSUMED D435i minimum depth at 1280x720; closer pixels return nothing
VIEW0_HEIGHT = 0.40  # assumption #21
HALT_ABOVE = 0.20  # assumption #25
LIFT = 0.04  # assumption #25
TIP_CLEARANCE = 0.005  # assumption #26
SLOW = 0.5  # rad/s, peak-ish joint speed (proposed)
SAFE_Z = 0.10  # m above the table: no part of the hand or wrist goes below this on a free move (proposed)
# third view (tilt, azimuth): -45 towards the base, else 45 from a side (approved by Aditya 2026-12-07)
SECOND_VIEWS = [(45, 0), (45, 90), (45, -90)]  # proposed: a side view when +45 (camera beyond the block) is out of reach
THIRD_VIEWS = [(-45, 0), (45, 90), (45, -90)]
VIEW_NAMES = {(45, 0): "+45 away from base", (-45, 0): "-45 towards base", (45, 90): "45 from left (+y)",
              (45, -90): "45 from right (-y)"}
TOP_ROLL = 45.0  # deg, wrist roll at the top view so the object visibly turns in the live image (proposed)
LIMITS = [(-2.90074, 2.90074), (-1.83609, 1.83609), (-2.90074, 2.90074), (-3.07702, -0.11694),
          (-2.87630, 2.87630), (0.43982, 4.62163), (-3.05083, 3.05083)]  # assumption #28


def T_from(R, t):
    import numpy as np
    T = np.eye(4)
    T[:3, :3] = R
    T[:3, 3] = t
    return T


def main():
    import sys

    import numpy as np
    import omni.replicator.core as rep
    import omni.usd
    import psutil
    from PIL import Image, ImageDraw, ImageFont
    from pxr import Gf, Usd, UsdGeom, UsdPhysics
    from isaacsim.core.utils.extensions import enable_extension, get_extension_path_from_name

    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import vision_core as vc

    enable_extension("isaacsim.robot_motion.motion_generation")
    app.update()
    from isaacsim.robot_motion.motion_generation import LulaKinematicsSolver
    from omni.physx import get_physx_interface
    from omni.timeline import get_timeline_interface

    with open(os.path.join(os.path.dirname(args.scene), "scene_params.json")) as f:
        params = json.load(f)
    ctx = omni.usd.get_context()
    ctx.open_stage(args.scene)
    for _ in range(60):
        app.update()
    stage = ctx.get_stage()
    base = np.array(params["franka_base"], float)  # base frame = world axes, shifted
    table_z = 0.0  # table top in the base frame (the base stands on it)
    L, W, H = params["block_size"]

    # ---- place the block
    if args.debug:
        bx, by, byaw = 0.45, 0.0, 30.0
    else:
        rng = np.random.default_rng(args.seed)
        bx = rng.uniform(vc.WORKSPACE_X[0] + L / 2, vc.WORKSPACE_X[1] - L / 2)
        by = rng.uniform(vc.WORKSPACE_Y[0] + L / 2, vc.WORKSPACE_Y[1] - L / 2)
        byaw = rng.uniform(0, 180)
    block = stage.GetPrimAtPath("/World/Block")
    xf = UsdGeom.Xformable(block)
    xf.ClearXformOpOrder()
    xf.AddTranslateOp().Set(Gf.Vec3d(bx + base[0], by + base[1], base[2] + H / 2 + 0.0005))
    xf.AddRotateXYZOp().Set(Gf.Vec3f(0, 0, float(byaw)))
    xf.AddScaleOp().Set(Gf.Vec3f(L, W, H))

    # ---- robot handles
    franka = stage.GetPrimAtPath("/World/Franka")
    prims = {p.GetName(): p for p in Usd.PrimRange(franka)}
    arm = ["fr3_joint%d" % i for i in range(1, 8)]
    fingers = ["fr3_finger_joint1", "fr3_finger_joint2"]
    hand_path = str(prims["fr3_hand"].GetPath())

    def command(q, finger):
        for n, v in zip(arm, q):
            UsdPhysics.DriveAPI.Get(prims[n], "angular").GetTargetPositionAttr().Set(float(math.degrees(v)))
        for n in fingers:
            d = UsdPhysics.DriveAPI.Get(prims[n], "linear")
            if d:  # the second finger mimics the first and has no drive of its own
                d.GetTargetPositionAttr().Set(float(finger))

    def joints():
        q = [math.radians(prims[n].GetAttribute("state:angular:physics:position").Get()) for n in arm]
        f = [prims[n].GetAttribute("state:linear:physics:position").Get() for n in fingers]
        return q, f

    def pose(path):
        t = get_physx_interface().get_rigidbody_transformation(path)
        if not t["ret_val"]:
            raise RuntimeError("no rigid body at " + path)
        x, y, z, w = t["rotation"]
        R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                      [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                      [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
        return T_from(R, np.array(list(t["position"]), float) - base)  # base frame

    def tcp_actual():
        T = pose(hand_path)
        return T[:3, 3] + T[:3, 2] * TCP, math.degrees(math.atan2(T[1, 0], T[0, 0]))

    # hand-eye: depth camera optical frame in the hand frame (x_opt = hand +Y, y_opt = hand -X, z_opt = hand +Z)
    offset = np.array(params["hand_eye_xyz_in_panda_hand"], float)
    T_hand_cam = T_from(np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]], float), offset)

    # how far the fingertips reach past the TCP, measured on the model before physics starts
    bounds = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ["default", "render"])
    tip = bounds.ComputeRelativeBound(prims["fr3_leftfinger"], prims["fr3_hand"]).ComputeAlignedRange()
    tip_below = tip.GetMax()[2] - TCP
    if not 0.0 < tip_below < 0.03:
        raise RuntimeError("fingertip measurement looks wrong: %s" % tip_below)

    # ---- inverse kinematics
    cfg = os.path.join(get_extension_path_from_name("isaacsim.robot_motion.motion_generation"), "motion_policy_configs", "FR3")
    descr = os.path.join(cfg, "rmpflow", "fr3_robot_description.yaml")
    ik = LulaKinematicsSolver(descr, os.path.join(cfg, "fr3.urdf"))
    ik.set_robot_base_pose(np.zeros(3), np.array([1.0, 0.0, 0.0, 0.0]))
    ik_default = [ik.get_default_position_tolerance(), ik.get_default_orientation_tolerance()]
    if args.ik_tol:
        ik.set_default_position_tolerance(args.ik_tol)
        ik.set_default_orientation_tolerance(args.ik_tol)
    import yaml
    with open(descr) as f:
        HOME = [float(v) for v in yaml.safe_load(f)["default_q"]][:7]

    def within(q):
        return all(lo <= v <= hi for v, (lo, hi) in zip(q, LIMITS))

    rs = np.random.default_rng(0)

    def solve(T_base_hand, seed_q):
        for attempt in range(10):  # assumption #17
            start = np.array(seed_q) if attempt == 0 else np.array([rs.uniform(lo, hi) for lo, hi in LIMITS])
            q, ok = ik.compute_inverse_kinematics("fr3_hand", T_base_hand[:3, 3], vc.quat_wxyz(T_base_hand[:3, :3]), warm_start=start)
            if ok and within(q[:7]):
                return [float(v) for v in q[:7]]
        return None

    def view_pose(target, tilt_deg, dist, seed_q, roll_deg=0.0, azimuth_deg=0.0):
        """Hand pose that puts the camera `dist` from `target`, tilted from vertical towards `azimuth_deg`
        (0 = base +x)."""
        t, a = math.radians(tilt_deg), math.radians(azimuth_deg)
        position = target + dist * np.array([math.sin(t) * math.cos(a), math.sin(t) * math.sin(a), math.cos(t)])
        z = (target - position) / dist
        best = (None, None, -1e9)
        for flip in (-1.0, 1.0):  # either roll about the optical axis
            x = flip * np.array([-math.sin(a), math.cos(a), 0.0])
            c, s = math.cos(math.radians(roll_deg)), math.sin(math.radians(roll_deg))
            R = np.stack([x, np.cross(z, x), z], 1) @ np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
            T_cam = T_from(R, position)
            for start in (seed_q, HOME):  # different starts can give different arm postures
                q = solve(T_cam @ np.linalg.inv(T_hand_cam), start)
                if q is None:
                    continue
                low = lowest(q, q)
                if low >= SAFE_Z:
                    return q, T_cam
                if low > best[2]:
                    best = (q, T_cam, low)
        return best[0], best[1]  # none is clear: safe_move will refuse it

    def grasp_hand(xy, z, yaw_deg, seed_q):
        for yaw in (yaw_deg, yaw_deg - 180):  # a parallel jaw grasp is the same at both
            h = math.radians(yaw)
            R = np.array([[math.cos(h), math.sin(h), 0], [math.sin(h), -math.cos(h), 0], [0, 0, -1]], float)
            q = solve(T_from(R, np.array([xy[0], xy[1], z + TCP])), seed_q)
            if q is not None:
                return q, yaw
        return None, None

    def hand_fk(q):
        p, R = ik.compute_forward_kinematics("fr3_hand", np.array(q, float))
        return T_from(R, p)

    # outline of fingertips, hand body and both ends of the D435i (90 mm wide), in the hand frame
    outline = [(0, sy * 0.045, TCP + tip_below) for sy in (-1, 1)]
    outline += [(sx * 0.035, sy * 0.105, z) for sx in (-1, 1) for sy in (-1, 1) for z in (0.0, 0.07)]
    outline += [tuple(offset + np.array([0, sy * 0.045, 0])) for sy in (-1, 1)]

    def lowest(q0, q1):
        low = 1e9
        for s in np.linspace(0, 1, 60):
            q = [a + (b - a) * s for a, b in zip(q0, q1)]
            T = hand_fk(q)
            low = min(low, min(float((T[:3, :3] @ np.array(p) + T[:3, 3])[2]) for p in outline))
            for link in ("fr3_link5", "fr3_link6", "fr3_link7"):
                low = min(low, float(ik.compute_forward_kinematics(link, np.array(q, float))[0][2]) - 0.06)
        return low

    # ---- cameras and resource use
    cam_path = params["cameras"]["depth"]
    cam = UsdGeom.Camera(stage.GetPrimAtPath(cam_path))
    focal = cam.GetFocalLengthAttr().Get()
    K = (focal / cam.GetHorizontalApertureAttr().Get() * RES[0], focal / cam.GetVerticalApertureAttr().Get() * RES[1],
         RES[0] / 2, RES[1] / 2)  # read from the simulated camera at run time
    rp = rep.create.render_product(cam_path, RES)
    rgb_cam = rep.AnnotatorRegistry.get_annotator("rgb")
    rgb_cam.attach(rp)
    depth_cam = rep.AnnotatorRegistry.get_annotator("distance_to_image_plane")
    depth_cam.attach(rp)
    over = rep.AnnotatorRegistry.get_annotator("rgb")
    over.attach(rep.create.render_product("/World/ViewCam", (800, 450)))
    proc = psutil.Process()
    psutil.cpu_percent()
    usage = []

    def sample():
        out = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True).stdout.splitlines()[0].split(",")
        usage.append((psutil.cpu_percent(), proc.memory_info().rss / 1e9, float(out[0]), float(out[1])))

    # ---- log and video
    tag = "run_%02d" % args.run_id
    log = {"run_id": tag, "seed": "fixed debug pose" if args.debug else args.seed, "result": "fail", "reason": "",
           "frames": "base frame (world = base + %s)" % params["franka_base"],
           "true_xy": [bx, by], "true_yaw_deg": byaw, "intrinsics_fx_fy_cx_cy": list(K),
           "settle_trim_gain": args.trim, "ik_tolerance_default": ik_default, "ik_tolerance_set": args.ik_tol,
           "T_hand_camera": T_hand_cam.tolist(), "block_size_m": [L, W, H], "home_q_cmd": HOME,
           "not_measured": ["antipodal / friction-cone checks", "collision and clearance (R-013, R-014)", "depth noise (none injected)"]}
    font = ImageFont.load_default(size=15)
    panel = {"locked": None, "cloud": None, "locked_text": []}
    ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1600x900", "-r", "30",
                           "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23",
                           os.path.join(args.outdir, tag + ".mp4")], stdin=subprocess.PIPE)
    state = {"step": 0, "last": None, "phase": "start", "vf": 0, "overlay": None, "guard": None}

    def fmt(v):
        if v is None:
            return "-"
        if isinstance(v, (list, tuple)):
            return "(" + ", ".join("%.4f" % x for x in v) + ")"
        return "%.4f" % v if isinstance(v, float) else str(v)  # same decimals as the CSV

    def text_lines():
        g = log.get
        left = ["%s   seed %s   phase: %s" % (tag, log["seed"], state["phase"]),
                "TRUE block xy %s  yaw %s" % (fmt(g("true_xy")), fmt(float(byaw))),
                "VISION centroid %s" % fmt(g("vision_centroid")),
                "PCA yaw %s   ratio %s" % (fmt(g("pca_yaw_deg")), fmt(g("pca_ratio"))),
                "grasp centre %s" % fmt(g("grasp_centre")),
                "home hand xyz %s" % fmt(g("home_hand_xyz")),
                "result: %s %s" % (log["result"] if state["phase"] == "end" else "running", log["reason"])]
        right = ["TCP above  cmd %s" % fmt(g("cmd_above")), "       actual %s" % fmt(g("actual_above")),
                 "TCP grasp  cmd %s" % fmt(g("cmd_grasp")), "       actual %s" % fmt(g("actual_grasp")),
                 "TCP lift   cmd %s" % fmt(g("cmd_lift")), "       actual %s" % fmt(g("actual_lift")),
                 "CPU %.0f%%  RAM %.1f GB  GPU %.0f%%  %.0f MB" % usage[-1] if usage else ""]
        return left, right

    def live_panel():
        data = np.asarray(rgb_cam.get_data())
        if data.ndim != 3:
            return None
        im = Image.fromarray(data[..., :3].copy())
        o = state["overlay"]
        if o is not None:  # only while the arm is still at a capture pose
            d = ImageDraw.Draw(im)
            for u, v in o["pixels"]:
                d.point((u, v), fill=(0, 255, 0))
            d.line([tuple(o["axis_px"][0]), tuple(o["axis_px"][1])], fill=(255, 0, 0), width=5)
            u, v = o["centre_px"]
            d.ellipse([u - 8, v - 8, u + 8, v + 8], fill=(255, 255, 0))
        return im.resize((400, 225))

    def frame():
        img = np.asarray(over.get_data())
        live = live_panel()
        if img.ndim != 3 or live is None:
            return
        if state["step"] % 30 == 0 or not usage:
            sample()
        canvas = Image.new("RGB", (1600, 900), (0, 0, 0))
        canvas.paste(Image.fromarray(img[..., :3].copy()), (0, 0))
        canvas.paste(live, (1200, 0))
        d = ImageDraw.Draw(canvas)
        red, white, yellow = (255, 60, 60), (255, 255, 255), (255, 255, 0)
        d.text((8, 4), "EXTERNAL scene camera", fill=(0, 0, 0), font=font)
        if panel["locked"] is not None:
            canvas.paste(panel["locked"], (800, 0))
        d.text((808, 4), "First seen - locked" if panel["locked"] is not None else "First seen: not yet", fill=red, font=font)
        d.text((1208, 4), "Live wrist camera (D435i, assumed mount)", fill=red, font=font)
        for i, t in enumerate(panel["locked_text"]):
            d.text((808, 230 + 21 * i), t, fill=white, font=font)
        o = state["overlay"]
        T = hand_fk(joints()[0])
        hand = o["hand_xyz"] if o is not None else T[:3, 3].tolist()
        lines = ["frame %d" % state["vf"], "hand (FK) %s" % fmt(hand)]
        if o is not None:
            lines += ["this view centroid %s" % fmt(o["centroid"]), "this view PCA yaw %s" % fmt(o["yaw_deg"])]
        for i, t in enumerate(lines):
            d.text((1208, 230 + 21 * i), t, fill=white, font=font)
        if panel["cloud"] is not None:
            canvas.paste(panel["cloud"], (960, 330))
        d.text((968, 334), "merged cloud, base frame (top / side)" + ("" if panel["cloud"] is not None else ": not yet"), fill=red, font=font)
        left, right = text_lines()
        for i, t in enumerate(left):
            d.text((10, 465 + 22 * i), t, fill=white, font=font)
        for i, t in enumerate(right):
            d.text((10, 640 + 22 * i), t, fill=yellow, font=font)
        state["last"] = canvas
        state["vf"] += 1
        ff.stdin.write(canvas.tobytes())

    def block_pose():
        t = get_physx_interface().get_rigidbody_transformation("/World/Block")
        return np.array(list(t["position"]), float), np.array(list(t["rotation"]), float)

    def tick(record=True):
        app.update()
        state["step"] += 1
        if record and state["step"] % 2 == 0:
            frame()
        if state["guard"] is not None:  # the object must not be touched before the grasp
            (p0, q0), (p, q) = state["guard"], block_pose()
            moved = float(np.linalg.norm(p - p0))
            turned = math.degrees(2 * math.acos(min(1.0, abs(float(np.dot(q, q0))))))
            log["object_moved_before_grasp_m"] = max(moved, log.get("object_moved_before_grasp_m", 0.0))
            if moved > 0.002 or turned > 2.0:
                state["guard"] = None
                raise RunFail("object moved before the grasp (during %s)" % state["phase"])

    def clear_route(start, q1, back=None):
        """(route name, path, lowest per route tried). Path is None if every route dips below SAFE_Z."""
        routes = [("direct", [q1]), ("via home", [HOME, q1])]
        if back is not None:
            routes += [("via further out", [back, q1]), ("via home and further out", [HOME, back, q1])]
        tried = {}
        for route, path in routes:
            tried[route] = min(lowest(a, b) for a, b in zip([start] + path[:-1], path))
            if tried[route] >= SAFE_Z:
                return route, path, tried
        return None, None, tried

    def safe_move(q1, finger, label, back=None):
        """Joint-space move, checked first by forward kinematics. If the direct path dips, go by way of home
        and/or `back` (the same view from further out)."""
        route, path, tried = clear_route(joints()[0], q1, back)
        if path is None:
            log["rejected_paths_lowest_m"] = dict(tried, endpoint=lowest(q1, q1))
            raise RunFail("no clear path: " + label)
        log.setdefault("path_lowest_m", {})[label] = [tried[route], route]
        for q in path:
            move_joints(q, finger, label)

    def move_joints(q1, finger, label):
        state["phase"] = label
        q0, _ = joints()
        seconds = max(1.5, 1.5 * max(abs(b - a) for a, b in zip(q0, q1)) / SLOW)
        n = int(seconds * HZ)
        for i in range(1, n + 1):
            s = i / n
            s = s * s * (3 - 2 * s)
            command([a + (b - a) * s for a, b in zip(q0, q1)], finger)
            tick()
        for _ in range(60):  # settle
            tick()
            if max(abs(a - b) for a, b in zip(joints()[0], q1)) < 0.003:
                break

    def move_line(p0, p1, yaw, q, finger, seconds, label):
        """Straight TCP line. Returns (q, steps until the arm is within 2 mm of the end)."""
        state["phase"] = label
        n = int(seconds * HZ)
        steps = 0
        for i in range(1, n + 1):
            s = i / n
            s = s * s * (3 - 2 * s)
            p = p0 + (p1 - p0) * s
            q2, _ = grasp_hand(p[:2], p[2], yaw, q)
            if q2 is None:
                raise RunFail("IK failed during " + label)
            q = q2
            command(q, finger)
            tick()
            steps += 1
        trim = [0.0] * 7
        for _ in range(120):
            if np.linalg.norm(tcp_actual()[0] - p1) < 0.002:
                break
            if args.trim:
                trim = [t + args.trim * (a - b) for t, a, b in zip(trim, q, joints()[0])]
                command([a + t for a, t in zip(q, trim)], finger)
            tick()
            steps += 1
        T = hand_fk(q)  # where the commanded joints put the TCP, and how well the joints follow them
        log.setdefault("move_end", {})[label] = {
            "tcp_error_m": float(np.linalg.norm(tcp_actual()[0] - p1)),
            "ik_residual_m": float(np.linalg.norm(T[:3, 3] + T[:3, 2] * TCP - p1)),
            "joint_error_max_rad": max(abs(a - b) for a, b in zip(joints()[0], q)),
            "joint_error_rad": [round(b - a, 5) for a, b in zip(q, joints()[0])]}
        return q, steps

    def capture(label):
        state["phase"] = label
        for _ in range(20):
            tick()
        depth = np.asarray(depth_cam.get_data(), float).copy()
        rgb = np.asarray(rgb_cam.get_data())[..., :3].copy()
        depth[depth < MIN_DEPTH] = np.inf
        if depth.shape != (RES[1], RES[0]):
            raise RunFail("no depth frame")
        q, f = joints()
        return depth, rgb, q, f, pose(hand_path) @ T_hand_cam

    def to_pixels(points, T_cam):
        local = (np.atleast_2d(points) - T_cam[:3, 3]) @ T_cam[:3, :3]
        return np.stack([K[0] * local[:, 0] / local[:, 2] + K[2], K[1] * local[:, 1] / local[:, 2] + K[3]], 1)

    def save_still(name, rgb, q):
        file = "%s_view_%s.png" % (tag, name)
        Image.fromarray(rgb).save(os.path.join(args.outdir, file))
        log.setdefault("view_frames", {})[name] = {"file": file, "video_frame": state["vf"]}
        log.setdefault("hand_fk_xyz", {})[name] = hand_fk(q)[:3, 3].tolist()

    def show_view(name, depth, T_cam, rough):
        """Cluster, centroid and PCA axis of this view, held on the live panel while the arm is still."""
        o = vc.view_object(depth, K, T_cam, rough)
        if o is None:
            raise RunFail("view %s sees no object" % name)
        r = vc.pca(o["points"], table_z)
        half = np.array([r["axis"][0], r["axis"][1], 0.0]) * r["length"] / 2
        log.setdefault("view_overlay", {})[name] = {"centroid": r["centroid"].tolist(), "pca_yaw_deg": float(r["yaw_deg"]),
                                                    "image_angle_deg": vc.line_angle_deg(o["pixels"])}
        state["overlay"] = {"pixels": o["pixels"], "centre_px": to_pixels(r["centroid"], T_cam)[0],
                            "axis_px": to_pixels(np.array([r["centroid"] - half, r["centroid"] + half]), T_cam),
                            "centroid": r["centroid"].tolist(), "yaw_deg": float(r["yaw_deg"]),
                            "hand_xyz": log["hand_fk_xyz"][name]}
        for _ in range(90):
            tick()
        state["overlay"] = None

    def table_direction_in_image(T_cam):
        local = np.array([1.0, 0.0, 0.0]) @ T_cam[:3, :3]
        return math.degrees(math.atan2(local[1], local[0]))

    def draw_cloud(points, result):
        im = Image.new("RGB", (480, 270), (25, 25, 25))
        d = ImageDraw.Draw(im)
        c = points.mean(0)
        scale = 1700.0
        for axis, ox, oy in ((1, 125, 145), (2, 360, 190)):
            for p in points:
                u = ox + (p[0] - c[0]) * scale
                v = oy - ((p[1] - c[1]) if axis == 1 else (p[2] - table_z)) * scale
                d.point((u, v), fill=(90, 220, 90))
        if result is not None:
            a = result["axis"] * result["length"] / 2
            d.line([125 - a[0] * scale, 145 + a[1] * scale, 125 + a[0] * scale, 145 - a[1] * scale], fill=(255, 60, 60), width=2)
            d.ellipse([122, 142, 128, 148], fill=(255, 255, 0))
            d.line([260, 190, 470, 190], fill=(120, 120, 120))
        return im

    def finish():
        state["phase"] = "end"
        frame()
        if state["last"] is not None:
            for _ in range(75):
                ff.stdin.write(state["last"].tobytes())
        ff.stdin.close()
        ff.wait()
        if usage:
            u = np.array(usage)
            log["usage_mean_cpu_ram_gpu_gpumem"] = u.mean(0).tolist()
        with open(os.path.join(args.outdir, tag + ".json"), "w") as f:
            json.dump(log, f, indent=2)

    # ================================================================ run
    views = {}
    try:
        command(HOME, 0.04)
        get_timeline_interface().play()
        for _ in range(240):
            tick(record=False)
        for _ in range(600):
            if np.asarray(over.get_data()).ndim == 3:
                break
            app.update()
        move_joints(HOME, 0.04, "home")
        state["guard"] = block_pose()
        log["home_q_actual"] = joints()[0]
        log["home_hand_xyz"] = pose(hand_path)[:3, 3].tolist()
        log["home_hand_xyz_world"] = (pose(hand_path)[:3, 3] + base).tolist()
        log["home_hand_T"] = pose(hand_path).tolist()
        truth = np.array(list(get_physx_interface().get_rigidbody_transformation("/World/Block")["position"])) - base
        log["true_xy"] = truth[:2].tolist()

        # ---- View 0
        centre = np.array([sum(vc.WORKSPACE_X) / 2, 0.0, table_z])
        q, T_cmd = view_pose(centre, 0, VIEW0_HEIGHT, HOME)
        if q is None:
            raise RunFail("View 0 pose unreachable")
        safe_move(q, 0.04, "move to View 0")
        depth, rgb, qa, fa, T_cam = capture("View 0 capture")
        views["view0"] = (depth, qa, fa, T_cam, T_cmd)
        save_still("0", rgb, qa)
        T_view0 = T_cam
        v0 = vc.view0(depth, K, T_cam)
        mark = Image.fromarray(rgb)
        if v0["clusters"] == 1:
            local = (v0["points"] - T_cam[:3, 3]) @ T_cam[:3, :3]
            u = K[0] * local[:, 0] / local[:, 2] + K[2]
            v = K[1] * local[:, 1] / local[:, 2] + K[3]
            ImageDraw.Draw(mark).rectangle([u.min(), v.min(), u.max(), v.max()], outline=(255, 0, 0), width=6)
        panel["locked"] = mark.resize((400, 225))
        log["view0_clusters"] = v0["clusters"]
        if v0["clusters"] != 1:
            raise RunFail("View 0 found %d clusters" % v0["clusters"])
        rough = v0["centroid"]
        log["view0_centroid"] = rough.tolist()
        seen = log["view_frames"]["0"]["video_frame"]
        panel["locked_text"] = ["video frame %d  t = %s s" % (seen, fmt(seen / 30.0)), "rough centroid %s" % fmt(rough.tolist())]
        view0_angle = vc.line_angle_deg(to_pixels(v0["points"], T_view0))
        show_view("0", depth, T_view0, rough)

        # ---- three recentred views
        target = np.array([rough[0], rough[1], table_z + 0.015])
        merged_in = []
        prev = q
        for name, options in (("top", [(0, 0)]), ("plus45", SECOND_VIEWS), ("third", THIRD_VIEWS)):
            if name == "third":  # never the direction the second view already used
                options = [o for o in options if o != second]
            q = None
            for tilt, azimuth in options:  # first option the arm can reach by a clear path
                for roll in ((TOP_ROLL, -TOP_ROLL) if name == "top" else (0.0,)):
                    cand, T_cand = view_pose(target, tilt, STANDOFF, prev, roll, azimuth)
                    if cand is not None:
                        break
                if cand is None:
                    continue
                back = view_pose(target, tilt, STANDOFF + 0.12, cand, roll, azimuth)[0]
                q, T_cmd, chosen = cand, T_cand, (tilt, azimuth, back)
                if clear_route(joints()[0], cand, back)[1] is not None:
                    break
            if q is None:
                raise RunFail("view %s unreachable" % name)
            tilt, azimuth, back = chosen
            label = "move to view " + name
            if name != "top":
                if name == "plus45":
                    second = (tilt, azimuth)
                key = "second_view" if name == "plus45" else "third_view"
                log[key] = VIEW_NAMES[(tilt, azimuth)]
                label = "move to view %s: %s" % ("second" if name == "plus45" else "third", log[key])
            safe_move(q, 0.04, label, back)
            prev = q
            depth, rgb, qa, fa, T_cam = capture("capture " + name)
            save_still(name, rgb, qa)
            views[name] = (depth, qa, fa, T_cam, T_cmd)
            err = float(np.linalg.norm(T_cam[:3, 3] - T_cmd[:3, 3]) / STANDOFF)
            log.setdefault("camera_position_error_frac", {})[name] = err
            merged_in.append((depth, T_cam))
            show_view(name, depth, T_cam, rough)
            if name == "top":  # is the wrist image really turning with the arm?
                turn = (table_direction_in_image(T_cam) - table_direction_in_image(T_view0)) % 180
                seen_turn = (log["view_overlay"]["top"]["image_angle_deg"] - view0_angle) % 180
                miss = abs(turn - seen_turn) % 180
                log["live_camera_check"] = {"arm_turn_deg": turn, "object_turn_in_image_deg": seen_turn,
                                            "difference_deg": min(miss, 180 - miss)}
                if min(miss, 180 - miss) > 10 or min(turn, 180 - turn) < 20:
                    raise RunFail("live camera check failed: video invalid")
        log["merged_views"] = ["top", "plus45", "third"]

        m = vc.merge(merged_in, K, rough)
        log.update(merged_clusters=m["clusters"], plane_z=m["plane_z"], plane_tilt_deg=m["plane_tilt_deg"],
                   plane_spread_m=m["plane_spread_m"], depth_bias_m=max((abs(z - table_z) for z in m["plane_z"]), default=None))
        if m["plane_tilt_deg"] > 0.5 or m["plane_spread_m"] > 0.002:
            raise RunFail("merge quality: table planes disagree")
        if m["clusters"] != 1:
            raise RunFail("merged cloud has %d clusters" % m["clusters"])
        r = vc.pca(m["points"], float(np.mean(m["plane_z"])))
        panel["cloud"] = draw_cloud(m["points"], r)
        log.update(vision_centroid=r["centroid"].tolist(), vision_centroid_world=(r["centroid"] + base).tolist(),
                   pca_axis=r["axis"].tolist(), pca_yaw_deg=float(r["yaw_deg"]), pca_ratio=float(r["ratio"]),
                   measured_length_width_height=[float(r["length"]), float(r["width"]), r["height"]],
                   grasp_centre=r["grasp_xy"].tolist() + [r["height"] / 2])
        yaw_err = abs(r["yaw_deg"] - byaw) % 180
        log["yaw_error_deg"] = float(min(yaw_err, 180 - yaw_err))
        log["centre_error_m"] = float(np.linalg.norm(r["centroid"][:2] - truth[:2]))
        log["grasp_error_pct_of_length"] = float(100 * np.linalg.norm(r["grasp_xy"] - truth[:2]) / L)
        if r["ratio"] < vc.RATIO_REJECT:
            raise RunFail("PCA ratio %.2f below 1.5 (false reject)" % r["ratio"])
        if r["width"] + 0.02 > 0.08:  # assumption #14
            raise RunFail("object too wide for the gripper")

        # ---- grasp, from vision only
        log["fingertip_below_tcp_m"] = tip_below
        gz = max(r["height"] / 2, TIP_CLEARANCE + tip_below)
        xy = r["grasp_xy"]
        above = np.array([xy[0], xy[1], r["height"] + HALT_ABOVE])
        grasp = np.array([xy[0], xy[1], gz])
        high = grasp + np.array([0, 0, LIFT])
        q_above, yaw = grasp_hand(xy, above[2], r["yaw_deg"], prev)
        if q_above is None or grasp_hand(xy, grasp[2], yaw, q_above)[0] is None:
            raise RunFail("grasp unreachable")
        log.update(cmd_above=above.tolist(), cmd_grasp=grasp.tolist(), cmd_lift=high.tolist(), cmd_hand_yaw_deg=float(yaw))
        safe_move(q_above, 0.04, "move above object")
        log["actual_above"], log["actual_above_yaw_deg"] = tcp_actual()[0].tolist(), tcp_actual()[1]
        q = q_above

        state["phase"] = "halt 0.5 s"
        halt = int(0.5 * HZ)
        for _ in range(halt):
            tick()
        state["guard"] = None  # from here the fingers are meant to reach the object
        q, n_down = move_line(above, grasp, yaw, q, 0.04, 3.0, "descend")
        log["actual_grasp"] = tcp_actual()[0].tolist()
        state["phase"] = "close gripper"
        n_close, prev_f = 0, None
        for i in range(1, 181):
            command(q, max(0.0, 0.04 * (1 - i / 45)))
            tick()
            n_close += 1
            f = sum(joints()[1])
            if i > 45 and prev_f is not None and abs(f - prev_f) < 1e-5:
                break
            prev_f = f
        log["gripper_width_after_close_m"] = sum(joints()[1])
        q, n_up = move_line(grasp, high, yaw, q, 0.0, 1.5, "lift")
        log["actual_lift"] = tcp_actual()[0].tolist()
        log["lift_error_m"] = float(np.linalg.norm(tcp_actual()[0] - high))
        z_block = lambda: get_physx_interface().get_rigidbody_transformation("/World/Block")["position"][2] - base[2]
        after = z_block()
        state["phase"] = "hold 2 s"
        for _ in range(2 * HZ):
            tick()
        end = z_block()
        log["tcp_error_after_hold_m"] = float(np.linalg.norm(tcp_actual()[0] - high))
        actual_t = (halt + n_down + n_close + n_up) / HZ
        nominal_t = 0.5 + 3.0 + 1.5 + n_close / HZ
        log.update(motion_time_s=actual_t, motion_time_nominal_s=nominal_t, gripper_close_s=n_close / HZ,
                   motion_time_excess_frac=(actual_t - nominal_t) / nominal_t,
                   block_rise_m=end - H / 2, slip_during_hold_m=after - end)
        problems = []
        if end - H / 2 < 0.03:
            problems.append("block not lifted")
        if after - end > 0.005:
            problems.append("slipped")
        if max(log["camera_position_error_frac"].values()) > 0.10:
            problems.append("camera position gate")
        if log["motion_time_excess_frac"] > 0.10:
            problems.append("motion time gate")
        if log["grasp_error_pct_of_length"] > 10:
            problems.append("grasp point gate")
        if log["depth_bias_m"] > 0.005:
            problems.append("depth bias gate")
        log["result"] = "fail" if problems else "pass"
        log["reason"] = ", ".join(problems)
    except RunFail as e:
        log["reason"] = str(e)
        state["guard"] = state["overlay"] = None
    finally:
        if views:
            data = {}
            for k, (depth, q, f, T_cam, T_cmd) in views.items():
                data.update({k + "_depth": depth.astype(np.float32), k + "_q": q, k + "_f": f, k + "_T_isaac": T_cam, k + "_T_cmd": T_cmd})
            np.savez_compressed(os.path.join(args.outdir, tag + "_views.npz"), **data)
    finish()


class RunFail(Exception):
    """A pipeline failure: counted, logged and kept in the video."""


try:
    main()
except BaseException:
    with open(os.path.join(args.outdir, "error.txt"), "w") as f:
        f.write(traceback.format_exc())
app.close()
