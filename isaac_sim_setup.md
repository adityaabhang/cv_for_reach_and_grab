# Isaac Sim Setup — Franka + ZED, Grasp Pipeline

Companion to requirements.md. Menu names vary slightly between Isaac Sim versions (4.x / 5.x). The steps below use the current GUI names; where a name differs, the Asset Browser route always works.

## 0. Before you start

- Isaac Sim is installed and the ROS stack is ready (confirmed 2026-12-03).
- Simulation target only. Isaac Sim runs on the workstation. The Jetson AGX Orin 64GB is the deployment target for the finished pipeline, not the sim machine.
- Build order: scene first, Franka second, camera third, ROS 2 bridge last. Do not wire ROS until the scene renders and the arm moves in sim.

## 1. Launch and create the scene

1. Launch Isaac Sim from the Omniverse Launcher or the install folder (`isaac-sim.sh` on Linux).
2. File > New to create a fresh stage.
3. Create > Environment > Ground Plane. This is your floor reference.
4. Save the stage early, for example `franka_grasp.usd`, inside this project folder. Save after every major step below.

## 2. Add the table and the pilot object

1. Table: Create > Mesh > Cube. Scale it to table size (for example 1.2 m x 0.8 m top, 0.75 m tall) and position it in front of where the Franka base will sit. Or use a table USD from the Asset Browser if your install ships one.
2. Add physics to the table: select it, Add > Physics > Collider Preset, so the object rests on it instead of falling through.
3. Pilot object: Create > Mesh > Cube, scaled to one known elongated rectangular block (write its exact length, width, height into requirements.md once you fix them, ground truth matters for the 10% gates). Lay it flat on the table.
4. Add physics to the block: Collider Preset plus Rigid Body Preset, so the gripper can actually lift it.
5. Keep everything else off the table. The pipeline assumes one rigid body above the table plane and nothing else.

## 3. Add the Franka

Route A, GUI (fastest):
1. Create > Robots > Franka Emika Panda. The arm appears at the stage origin.

Route B, Asset Browser (works on every version):
1. Open the Isaac Sim Asset Browser (Window > Asset Browser, or the Content panel).
2. Find the Franka Panda USD, typically under Isaac Assets > Robots > FrankaRobotics > FrankaPanda (`franka.usd`; `franka_alt_fingers.usd` is the alternate-finger variant).
3. Drag it into the stage, or right-click > Open / add as reference.

Then:
4. Position the base: select the Franka root prim, use the Transform panel (or XForm tools) to place it behind the table edge, base at floor or table height, close enough that the block sits inside its reach. Fix this base pose relative to the workspace and do not move it between test runs.
5. Check the joints: open the joint state / property panel for the arm. Use the default joint angles Isaac Sim ships for the Franka for the pilot, per the locked decision. Vision pipeline first, joint tuning later.
6. Press Play. The arm should hold its pose under physics with no falling, jitter, or collision errors. Fix any red console errors before moving on.

## 4. Add the ZED camera (eye-in-hand)

Reality check first: Isaac Sim does not ship a native ZED model. You simulate the ZED as a stereo camera pair on the Franka flange, and the pipeline consumes its depth / point cloud the same way it will consume the real ZED output later. The ZED SDK itself only enters on the real hardware.

1. In the Stage tree, find the Franka hand / flange prim (the `panda_hand` link at the end of the arm).
2. Add a camera under it: right-click the hand prim > Create > Camera. This parents the camera to the hand, so it moves with the arm. That is the eye-in-hand mount.
3. Set the camera transform: point it along the gripper's approach direction (down the fingers), with a small fixed offset from the flange. This offset is your hand-eye transform in sim, keep it exact and record it, the point cloud merge depends on it.
4. For stereo / depth like the real ZED: use Isaac Sim's stereo camera setup (two camera prims separated by the ZED baseline, 120 mm on a ZED 2 / ZED 2i class device; confirm against your exact ZED model) or a single camera with a depth render product. The pipeline needs depth plus color per view, not a specific brand of sim camera.
5. Set resolution and clipping to sane working values (for example 1280x720, near clip about 0.1 m, far clip about 3 m for a tabletop workspace).
6. Move the arm by hand (drag joint values) and confirm the camera view shows the table and block from top, then from roughly +45 and -45 degrees. If the block leaves the frame at the side views, adjust the mount angle or offset now, not later.

## 5. Wire the ROS 2 bridge

1. Enable the ROS 2 Bridge extension: Window > Extensions, search "ROS 2 Bridge" (omni.isaac.ros2_bridge), enable it and set it to autoload.
2. Add an Action Graph (Create > Visual Scripting > Action Graph) that publishes, per capture view:
   - Color image
   - Depth image
   - Camera info
   - TF frames, including the camera frame relative to the Franka base
3. Your pipeline node then does the project work: depth to point cloud, transform each view into the Franka base frame using hand-eye calibration plus forward kinematics, merge the three views, remove the table plane, cluster, PCA. See requirements.md section 5.
4. Verify with `ros2 topic list` and one echo / RViz view of the point cloud topic before writing any grasp code. If the cloud is mirrored, offset, or in the wrong frame, the bug is in the transform, fix it here.

## 6. First run checklist

1. Play pressed, no console errors.
2. Franka holds default pose, base pose fixed against the table.
3. Block rests flat on the table, physics on.
4. Camera view shows the block from top, +45, and -45 degree arm poses.
5. ROS 2 topics publishing: image, depth, camera info, TF.
6. Point cloud visible in RViz in the Franka base frame, sitting on the table where the block actually is.

Pass all six and the scene is ready for View 0 and the capture sequence in requirements.md.

## 7. Known traps

- Wrong frame: point cloud merged in camera frame instead of base frame. Every grasp will be offset by the arm pose.
- No colliders: block falls through the table or the gripper passes through the block, and a "successful" grasp means nothing.
- Moving the base between runs: the 20-run test in requirements.md assumes one fixed base pose. Only the block position and yaw change.
- Sim camera treated as the real ZED: sim depth is clean. Real ZED depth has noise and dropout, which is why the camera bias / dropout checks are in requirements.md section 7.
