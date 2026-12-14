"""Move one FR3 joint in Isaac Sim from a ROS 2 node, then bring it back. Simulation only.

It speaks the Isaac bridge topics (/joint_states, /joint_command). Do not point it at a real
robot: franka_ros2 takes trajectories, not these messages, and this has no safety checks.

    python3 ros_joint_node.py --joint fr3_joint1 --delta 0.3
"""
import argparse
import math
import time

import rclpy
from sensor_msgs.msg import JointState

SPEED = 0.25  # rad/s
RATE = 50.0

ap = argparse.ArgumentParser()
ap.add_argument("--joint", default="fr3_joint1")
ap.add_argument("--delta", type=float, default=0.3)
args = ap.parse_args()

rclpy.init()
node = rclpy.create_node("ecet_joint_node")
state = {}
node.create_subscription(JointState, "joint_states", lambda m: state.update(zip(m.name, m.position)), 10)
pub = node.create_publisher(JointState, "joint_command", 10)


def spin(seconds):
    end = time.time() + seconds
    while time.time() < end:
        rclpy.spin_once(node, timeout_sec=0.01)


def move(start, goal):
    steps = max(1, int(abs(goal - start) / SPEED * RATE))
    for i in range(1, steps + 1):
        s = 0.5 - 0.5 * math.cos(math.pi * i / steps)  # smooth start and stop
        msg = JointState(name=[args.joint], position=[start + (goal - start) * s])
        pub.publish(msg)
        spin(1.0 / RATE)
    for _ in range(int(2 * RATE)):  # hold the goal while it settles
        pub.publish(msg)
        spin(1.0 / RATE)


deadline = time.time() + 240
while args.joint not in state and time.time() < deadline:
    spin(0.2)
if args.joint not in state:
    raise SystemExit("no /joint_states with %s: is the bridge playing, same ROS_DOMAIN_ID?" % args.joint)

while pub.get_subscription_count() == 0 and time.time() < deadline:
    spin(0.2)
print("subscribers on joint_command:", pub.get_subscription_count())
spin(1.0)

q0 = state[args.joint]
print("joints seen:", sorted(state))
print("start  %.4f rad" % q0)
move(q0, q0 + args.delta)
print("goal   %.4f  actual %.4f" % (q0 + args.delta, state[args.joint]))
move(state[args.joint], q0)
print("back   %.4f  actual %.4f" % (q0, state[args.joint]))
rclpy.shutdown()
