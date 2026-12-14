# Not verified

- **Real arm:** neither grasp method has sent any command to the robot.
- **Photos:** no ground truth; focal length, camera height and camera pose are assumed; no depth.
- **Photo scale:** not checked against a ruler. Measuring the table lid would fix it.
- **Simulation:** depth has no noise; camera mount and field of view are assumed; object masses and friction are
  assumed; collision shape is a convex decomposition; five poses per shape is a small sample; no friction-cone or
  clearance check. Pass rules were chosen during development.
- **Repeatability:** nine of 70 repeated poses changed between pass and fail. The cause (physics or the code change
  between the two sets) was not separated.
- **banana_b slip:** the cause (weight far from the jaws turns the object) is inferred from geometry and one video. It
  was not tested by moving the grasp. The `centerline` rule does not look at how far along the object it grasps.
- **Hammer weight centre:** computed from the mesh at even density, not read from the simulator.
- **Rollouts:** checkpoint, training data, server settings, who ran them and how the success flag was set are not
  recorded. Successes were not confirmed by a person.
- **Environment:** `environment.yml` was tested on 14 December in a new environment on one Linux x86_64 machine:
  the four pinned versions installed; `photo_pca.py` on the 60 photos gave a `results.csv` identical to the saved one;
  `smooth_video.py` rendered one rollout; the core imported; all Python files parsed. **Not tested:** anything needing
  Isaac Sim or ROS 2 from this copy (`run_shapes.py`, `run_vision.py`, `build_scene.py`, `make_shapes.py`,
  `ros_check.py`, `ros_joint_node.py`, `sim_bridge.py`, `reach_study.py`, `run_batch.sh`). The sim results here were
  produced on the GPU machine from a copy with this folder layout.
- **Block batch code:** the 20 of 20 block batch ran before the shared core existed and has not been rerun.
- **Licence:** no licence file has been chosen.
