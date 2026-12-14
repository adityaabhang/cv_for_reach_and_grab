#!/usr/bin/env python3
"""Redo a run's geometry with ROS: forward kinematics by robot_state_publisher, transforms by TF.

    source /opt/ros/jazzy/setup.bash && python3 ros_check.py FR3_URDF RUN_DIR [RUN_DIR ...]

For each run it writes run_NN.csv (Isaac value next to ROS value) into the run folder.
p_base = T_base_hand (TF, from the joint angles) * T_hand_camera (static TF) * p_camera.
Discovery is limited to this machine and topics are namespaced, so nothing here can reach a robot.
"""
import csv
import glob
import json
import math
import os
import signal
import subprocess
import sys
import time

os.environ["ROS_AUTOMATIC_DISCOVERY_RANGE"] = "LOCALHOST"
os.environ["ROS_DOMAIN_ID"] = "87"

import numpy as np
import rclpy
from geometry_msgs.msg import TransformStamped
from rclpy.time import Time
from sensor_msgs.msg import JointState
from tf2_ros import Buffer, StaticTransformBroadcaster, TransformListener

import vision_core as vc

NS = "/ecet_check"
CAM = "d435i_depth_optical"


def matrix(t):
    q, p = t.transform.rotation, t.transform.translation
    x, y, z, w = q.x, q.y, q.z, q.w
    T = np.eye(4)
    T[:3, :3] = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                 [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                 [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
    T[:3, 3] = [p.x, p.y, p.z]
    return T


def main(urdf, run_dirs):
    params = os.path.join(run_dirs[0], "rsp_params_%d.yaml" % os.getpid())
    with open(urdf) as f:
        description = f.read()
    with open(params, "x") as f:
        json.dump({"/**": {"ros__parameters": {"robot_description": description, "publish_frequency": 100.0}}}, f)
    rsp = subprocess.Popen(["ros2", "run", "robot_state_publisher", "robot_state_publisher", "--ros-args",
                            "--params-file", params, "-r", "__ns:=" + NS, "-r", "/tf:=" + NS + "/tf",
                            "-r", "/tf_static:=" + NS + "/tf_static"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    rclpy.init(args=["--ros-args", "-r", "/tf:=" + NS + "/tf", "-r", "/tf_static:=" + NS + "/tf_static"])
    node = rclpy.create_node("ecet_check", namespace=NS)
    pub = node.create_publisher(JointState, NS + "/joint_states", 10)
    buf = Buffer()
    TransformListener(buf, node)
    static = StaticTransformBroadcaster(node)
    clock = {"sec": 1000}

    def fk(q, fingers, child):
        """TF fr3_link0 -> child at these joint angles. A fresh stamp makes sure it is not an old answer."""
        clock["sec"] += 1
        msg = JointState()
        msg.header.stamp.sec = clock["sec"]
        msg.name = ["fr3_joint%d" % i for i in range(1, 8)] + ["fr3_finger_joint1", "fr3_finger_joint2"]
        msg.position = [float(v) for v in q] + [float(v) for v in fingers]
        stamp = Time(seconds=clock["sec"], clock_type=node.get_clock().clock_type)
        deadline = time.time() + 20
        while time.time() < deadline:
            pub.publish(msg)
            rclpy.spin_once(node, timeout_sec=0.05)
            if buf.can_transform("fr3_link0", child, stamp):
                return matrix(buf.lookup_transform("fr3_link0", child, stamp))
        raise RuntimeError("TF did not arrive for " + child)

    try:
        for run in run_dirs:
            logs = glob.glob(os.path.join(run, "run_*.json"))
            if not logs:
                print(run, "has no log")
                continue
            with open(logs[0]) as f:
                log = json.load(f)
            tag = log["run_id"]
            data = np.load(os.path.join(run, tag + "_views.npz"))
            t = TransformStamped()
            t.header.frame_id, t.child_frame_id = "fr3_hand", CAM
            T_hc = np.array(log["T_hand_camera"])
            t.transform.translation.x, t.transform.translation.y, t.transform.translation.z = [float(v) for v in T_hc[:3, 3]]
            r = t.transform.rotation
            r.w, r.x, r.y, r.z = [float(v) for v in vc.quat_wxyz(T_hc[:3, :3])]
            static.sendTransform(t)
            base = np.array([0.0, 0.0, 0.75])

            rows = []
            chain = {}

            def add(name, isaac, ros, unit="m"):
                diff = ""
                if isaac is not None and ros is not None:
                    diff = float(np.linalg.norm(np.atleast_1d(np.subtract(isaac, ros))))
                    if name == "pca_axis":  # an axis is a line: v and -v are the same answer
                        diff = min(diff, float(np.linalg.norm(np.add(isaac, ros))))
                    if unit == "deg":
                        diff = min(diff % 180, 180 - diff % 180)
                show = lambda v: "" if v is None else " ".join("%.4f" % x for x in np.atleast_1d(v))
                world = ""
                if unit == "m" and isaac is not None and len(np.atleast_1d(isaac)) == 3:
                    world = show(np.add(isaac, base))
                rows.append([name, unit, show(isaac), world, show(ros), diff if diff == "" else "%.5f" % diff])

            hand_home = fk(log["home_q_actual"], [0.04, 0.04], "fr3_hand")
            add("home_q_rad", log["home_q_actual"], log["home_q_actual"], "rad")
            add("home_hand_xyz", log["home_hand_xyz"], hand_home[:3, 3])
            chain["T_base_hand_home"] = hand_home.tolist()

            clouds = {}
            for name in ("view0", "top", "plus45", "third"):
                if name + "_depth" not in data:
                    continue
                T = fk(data[name + "_q"], data[name + "_f"], CAM)
                chain["T_base_camera_" + name] = T.tolist()
                chain["T_base_hand_" + name] = (T @ np.linalg.inv(T_hc)).tolist()
                clouds[name] = (data[name + "_depth"], T)
                add("camera_xyz_" + name, data[name + "_T_isaac"][:3, 3], T[:3, 3])
                short = "0" if name == "view0" else name
                if short in log.get("hand_fk_xyz", {}):
                    add("hand_xyz_view_" + short, log["hand_fk_xyz"][short], (T @ np.linalg.inv(T_hc))[:3, 3])

            K = tuple(log["intrinsics_fx_fy_cx_cy"])
            result = None
            if "view0" in clouds:
                v0 = vc.view0(clouds["view0"][0], K, clouds["view0"][1])
                add("view0_centroid", log.get("view0_centroid"), v0.get("centroid"))
                if all(n in clouds for n in ("top", "plus45", "third")) and v0["clusters"] == 1:
                    m = vc.merge([clouds[n] for n in ("top", "plus45", "third")], K, v0["centroid"])
                    if m["clusters"] == 1:
                        result = vc.pca(m["points"], float(np.mean(m["plane_z"])))
            for name, o in log.get("view_overlay", {}).items():  # the numbers shown on the live panel
                key = "view0" if name == "0" else name
                seen = vc.view_object(clouds[key][0], K, clouds[key][1], np.array(log["view0_centroid"]))
                r = None if seen is None else vc.pca(seen["points"], 0.0)
                add("view_%s_centroid" % name, o["centroid"], None if r is None else r["centroid"])
                add("view_%s_pca_yaw" % name, o["pca_yaw_deg"], None if r is None else r["yaw_deg"], "deg")
            if result is not None:
                grasp = list(result["grasp_xy"]) + [result["height"] / 2]
                add("vision_centroid", log.get("vision_centroid"), result["centroid"])
                add("pca_axis", log.get("pca_axis"), result["axis"], "unit")
                add("pca_yaw", log.get("pca_yaw_deg"), result["yaw_deg"], "deg")
                add("pca_ratio", log.get("pca_ratio"), result["ratio"], "ratio")
                add("grasp_centre", log.get("grasp_centre"), grasp)
            for k in ("above", "grasp", "lift"):
                add("tcp_cmd_" + k, log.get("cmd_" + k), log.get("cmd_" + k))
                add("tcp_actual_" + k, log.get("actual_" + k), None)
            true = log["true_xy"] + [log["block_size_m"][2] / 2]
            add("true_block_xyz", true, None)
            add("true_block_yaw", log["true_yaw_deg"], None, "deg")

            length = log["block_size_m"][0]
            problems = []
            for name, unit, _, _, _, diff in rows:
                if diff == "":
                    continue
                limit = {"m": 0.1 * length, "deg": 18.0, "unit": 0.1, "rad": 1e-9,
                         "ratio": 0.1 * (log.get("pca_ratio") or 1.0)}[unit]
                if float(diff) > limit:
                    problems.append("%s differs by %s %s" % (name, diff, unit))
            has_vision = log.get("vision_centroid") is not None
            if has_vision != (result is not None):
                problems.append("one side found the object and the other did not")
            suffix = "_recheck" if os.path.exists(os.path.join(run, tag + ".csv")) else ""  # never overwrite a check
            with open(os.path.join(run, tag + suffix + ".csv"), "x", newline="") as f:
                w = csv.writer(f)
                w.writerow(["quantity", "unit", "isaac_base", "isaac_world", "ros_base", "difference"])
                w.writerows(rows)
                for k in ("second_view", "third_view", "seed", "intrinsics_fx_fy_cx_cy", "camera_position_error_frac", "centre_error_m", "yaw_error_deg",
                          "grasp_error_pct_of_length", "motion_time_s", "motion_time_nominal_s", "depth_bias_m",
                          "block_rise_m", "slip_during_hold_m", "result", "reason"):
                    w.writerow([k, "", log.get(k, "not measured")])
                w.writerow(["ros_isaac_parity", "", "; ".join(problems) or "agree"])
            with open(os.path.join(run, tag + "_transforms" + suffix + ".json"), "x") as f:
                json.dump({"algebra": "p_base = T_base_hand * T_hand_camera * p_camera", "T_hand_camera": T_hc.tolist(), **chain}, f, indent=1)
            diffs = {u: max([float(r[5]) for r in rows if r[5] != "" and r[1] == u], default=None) for u in ("m", "deg")}
            print(tag, log["result"], log["reason"], "| max ROS-Isaac diff", diffs, "|", "; ".join(problems) or "parity ok")
    finally:
        os.killpg(rsp.pid, signal.SIGTERM)  # `ros2 run` is only a wrapper: stop its child too
        rsp.wait(timeout=10)
        rclpy.shutdown()


main(sys.argv[1], sys.argv[2:])
