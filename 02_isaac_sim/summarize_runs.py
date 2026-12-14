#!/usr/bin/env python3
"""Total the randomized runs: python summarize_runs.py BATCH_DIR  (writes BATCH_DIR/results.csv and summary.md).

Counts run_01..run_20. run_00 (fixed debug pose) is shown apart. A run with no log, no saved ROS check
or a ROS/Isaac mismatch is not a completed run and does not count as a pass. Refuses to overwrite.
"""
import csv
import json
import os
import sys

KEYS = ["run_id", "seed", "second_view", "third_view", "result", "reason", "ros_isaac_parity", "true_x", "true_y", "true_yaw_deg", "pca_yaw_deg",
        "yaw_error_deg", "centre_error_m", "grasp_error_pct_of_length", "camera_error_frac_worst",
        "motion_time_s", "motion_time_nominal_s", "depth_bias_m", "gripper_width_after_close_m",
        "block_rise_m", "slip_during_hold_m"]


def load(batch, i):
    tag = "run_%02d" % i
    row = dict.fromkeys(KEYS, "not measured")
    row.update(run_id=tag, result="fail", reason="no log (run did not finish)", ros_isaac_parity="not saved")
    path = os.path.join(batch, tag, tag + ".json")
    if not os.path.exists(path):
        return row
    with open(path) as f:
        log = json.load(f)
    row.update({k: log[k] for k in KEYS if k in log})
    row["true_x"], row["true_y"] = log["true_xy"]
    if log.get("camera_position_error_frac"):
        row["camera_error_frac_worst"] = max(log["camera_position_error_frac"].values())
    check = os.path.join(batch, tag, tag + "_recheck.csv")
    if not os.path.exists(check):
        check = os.path.join(batch, tag, tag + ".csv")
    if os.path.exists(check):
        with open(check) as f:
            for r in csv.reader(f):
                if r and r[0] == "ros_isaac_parity":
                    row["ros_isaac_parity"] = r[2]
    if row["result"] == "pass" and row["ros_isaac_parity"] != "agree":
        row.update(result="fail", reason="ROS check missing or disagrees")
    return row


def main(batch):
    rows = [load(batch, i) for i in range(1, 21)]
    debug = load(batch, 0)
    with open(os.path.join(batch, "results.csv"), "x", newline="") as f:
        w = csv.DictWriter(f, KEYS)
        w.writeheader()
        w.writerows(rows)
    passed = sum(r["result"] == "pass" for r in rows)

    def spread(key):
        v = [r[key] for r in rows if isinstance(r[key], (int, float))]
        return "median %.5g, worst %.5g (n=%d)" % (sorted(v)[len(v) // 2], max(v, key=abs), len(v)) if v else "not measured"

    crashes = os.path.join(batch, "isaac_crashes.log")
    with open(os.path.join(batch, "summary.md"), "x") as f:
        f.write("# Stage 1: 20 randomized runs, FR3, 80 x 20 x 30 mm block\n\n")
        f.write("- Passed: %d of 20 (bar: 18)\n- Debug run (not counted): %s %s\n" % (passed, debug["result"], debug["reason"]))
        for k in ("yaw_error_deg", "grasp_error_pct_of_length", "camera_error_frac_worst", "depth_bias_m",
                  "gripper_width_after_close_m", "block_rise_m", "slip_during_hold_m"):
            f.write("- %s: %s\n" % (k, spread(k)))
        f.write("\n## Failed runs\n\n")
        for r in rows:
            if r["result"] != "pass":
                f.write("- %s (seed %s): %s\n" % (r["run_id"], r["seed"], r["reason"]))
        f.write("\n## Isaac Sim crashes (re-rolled, logged apart)\n\n")
        if os.path.exists(crashes):
            with open(crashes) as c:
                f.write(c.read())
        else:
            f.write("none\n")
        f.write("\n## What a pass here does not show\n\n"
                "- Depth has no noise. Antipodal/friction, collision and clearance checks are not measured.\n"
                "- The gripper closes narrower than the block (finger penetration), so no-slip may be optimistic.\n"
                "- The motion is scripted, so the motion-time gate mainly tests that the arm settles within 2 mm.\n")
    print(passed, "of 20 passed")


main(sys.argv[1])
