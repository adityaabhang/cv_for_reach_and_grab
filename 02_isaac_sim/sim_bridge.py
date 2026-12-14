"""Open the grasp scene in Isaac Sim and expose the FR3 on ROS 2.

Publishes /joint_states, listens on /joint_command (sensor_msgs/JointState). Simulation only.

    <isaac-sim>/python.sh sim_bridge.py --scene franka_grasp.usd --seconds 120
"""
import argparse
import time
import traceback

ap = argparse.ArgumentParser()
ap.add_argument("--scene", required=True)
ap.add_argument("--seconds", type=float, default=120.0)
ap.add_argument("--log", default="sim_bridge.txt")  # Isaac swallows stdout
ap.add_argument("--video", help="record the scene camera to this new .mp4, with joint angles and load")
args = ap.parse_args()

from isaacsim import SimulationApp  # noqa: E402

app = SimulationApp({"headless": True})


def say(*a):
    with open(args.log, "a") as f:
        print(*a, file=f, flush=True)


try:
    import omni.kit.app

    omni.kit.app.get_app().get_extension_manager().set_extension_enabled_immediate("isaacsim.ros2.bridge", True)
    app.update()

    import omni.graph.core as og
    import omni.timeline
    import omni.usd
    from pxr import Usd, UsdPhysics

    ctx = omni.usd.get_context()
    ctx.open_stage(args.scene)
    for _ in range(60):
        app.update()
    roots = [str(p.GetPath()) for p in Usd.PrimRange(ctx.get_stage().GetPrimAtPath("/World/Franka"))
             if p.HasAPI(UsdPhysics.ArticulationRootAPI)]
    if not roots:
        raise RuntimeError("no articulation root under /World/Franka")
    robot = roots[0]
    say("articulation root", robot)

    og.Controller.edit(
        {"graph_path": "/RosGraph", "evaluator_name": "execution"},
        {
            og.Controller.Keys.CREATE_NODES: [
                ("Tick", "omni.graph.action.OnPlaybackTick"),
                ("Time", "isaacsim.core.nodes.IsaacReadSimulationTime"),
                ("Pub", "isaacsim.ros2.bridge.ROS2PublishJointState"),
                ("Sub", "isaacsim.ros2.bridge.ROS2SubscribeJointState"),
                ("Ctrl", "isaacsim.core.nodes.IsaacArticulationController"),
            ],
            og.Controller.Keys.CONNECT: [
                ("Tick.outputs:tick", "Pub.inputs:execIn"),
                ("Tick.outputs:tick", "Sub.inputs:execIn"),
                ("Tick.outputs:tick", "Ctrl.inputs:execIn"),
                ("Time.outputs:simulationTime", "Pub.inputs:timeStamp"),
                ("Sub.outputs:jointNames", "Ctrl.inputs:jointNames"),
                ("Sub.outputs:positionCommand", "Ctrl.inputs:positionCommand"),
                ("Sub.outputs:velocityCommand", "Ctrl.inputs:velocityCommand"),
                ("Sub.outputs:effortCommand", "Ctrl.inputs:effortCommand"),
            ],
            og.Controller.Keys.SET_VALUES: [
                ("Ctrl.inputs:robotPath", robot),
                ("Pub.inputs:targetPrim", robot),
            ],
        },
    )
    capture = None
    if args.video:
        import math
        import os
        import subprocess

        import numpy as np
        import omni.replicator.core as rep
        import psutil
        from PIL import Image, ImageDraw, ImageFont

        if os.path.exists(args.video):
            raise RuntimeError("video already exists: " + args.video)
        from pxr import UsdGeom

        # wider than the grasp videos, so a raised arm stays in frame (this session only; the scene is not saved)
        UsdGeom.Camera(ctx.get_stage().GetPrimAtPath("/World/ViewCam")).GetFocalLengthAttr().Set(20.0)
        cam = rep.AnnotatorRegistry.get_annotator("rgb")
        cam.attach(rep.create.render_product("/World/ViewCam", (800, 450)))
        prims = {p.GetName(): p for p in Usd.PrimRange(ctx.get_stage().GetPrimAtPath(robot))}
        font = ImageFont.load_default(size=15)
        ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-use_wallclock_as_timestamps", "1",
                               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "800x450", "-i", "-", "-vf", "fps=10",
                               "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23", args.video], stdin=subprocess.PIPE)
        usage = [0.0, ""]

        def capture():
            img = np.asarray(cam.get_data())
            if img.ndim != 3:
                return
            if time.time() - usage[0] > 1.0:
                gpu = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used",
                                      "--format=csv,noheader,nounits"], capture_output=True, text=True).stdout
                util, mem = gpu.splitlines()[0].split(",")
                usage[:] = [time.time(), "CPU %.0f%%  RAM %.1f GB  GPU %s%%  %s MB" % (
                    psutil.cpu_percent(), psutil.Process().memory_info().rss / 1e9, util, mem.strip())]
            q = [math.radians(prims["fr3_joint%d" % i].GetAttribute("state:angular:physics:position").Get())
                 for i in range(1, 8)]
            im = Image.fromarray(img[..., :3].copy())
            d = ImageDraw.Draw(im)
            d.rectangle([0, 404, 800, 450], fill=(0, 0, 0))
            d.text((8, 408), "SIMULATED FR3   q = " + " ".join("%+.3f" % v for v in q), fill=(255, 255, 0), font=font)
            d.text((8, 429), usage[1], fill=(255, 255, 255), font=font)
            ff.stdin.write(im.tobytes())

    omni.timeline.get_timeline_interface().play()
    say("playing")
    end = time.time() + args.seconds
    drive = UsdPhysics.DriveAPI.Get(
        next(p for p in Usd.PrimRange(ctx.get_stage().GetPrimAtPath(robot)) if p.GetName().endswith("_joint1")), "angular")
    last, note, shot = 0.0, None, 0.0
    while time.time() < end and app.is_running():
        app.update()
        if capture and time.time() - shot >= 0.1:
            shot = time.time()
            capture()
        if time.time() - last > 0.5:  # log what arrived on /joint_command, only when it changes
            last = time.time()
            got = (list(og.Controller.get("/RosGraph/Sub.outputs:jointNames")),
                   [round(float(v), 3) for v in og.Controller.get("/RosGraph/Sub.outputs:positionCommand")],
                   round(float(drive.GetTargetPositionAttr().Get()), 2))
            if got != note:
                note = got
                say("received names=%s positions=%s joint1_drive_target_deg=%s" % got)
    if capture:
        ff.stdin.close()
        say("video written, ffmpeg exit %s" % ff.wait(timeout=120))
    say("done")
except Exception:
    say("FAILED\n" + traceback.format_exc())
finally:
    app.close()
