#!/bin/bash
# usage: ./run_batch.sh FIRST LAST      run 0 is the fixed debug pose, 1..20 use seeds 6001..6020
# Run from a COPY of this folder that has no run_* folders yet. Needs docker + GPU, and ROS 2 Jazzy on the host.
# IMAGE = an Isaac Sim 6.0.0-rc image;  PYLIBS = folder holding the PyTorch that Isaac needs.
IMAGE=${IMAGE:-isaaclab_arena:latest}
PYLIBS=$(realpath "${PYLIBS:?set PYLIBS to the folder that holds torch}")
CORE=""; [ -d ../01_algorithm ] && CORE=$(realpath ../01_algorithm)   # repository layout: the shared core lives there
isaac() {
  docker run --rm --gpus all --entrypoint bash -e ACCEPT_EULA=Y -e PRIVACY_CONSENT=Y -e PYTHONPATH=/pylibs \
    -v "$PWD:/work" -v "$PYLIBS:/pylibs:ro" ${CORE:+-v "$CORE:/01_algorithm:ro"} -w /work "$IMAGE" -c "$1; chown -R $(id -u):$(id -g) /work"
}
if [ ! -e fr3.urdf ]; then
  isaac "cp /isaac-sim/exts/isaacsim.robot_motion.motion_generation/motion_policy_configs/FR3/fr3.urdf /work/"
fi
if [ ! -e scene ]; then
  isaac "mkdir scene; timeout 600 /isaac-sim/python.sh build_scene.py --robot fr3 --out /work/scene/franka_grasp.usd --block 0.08 0.02 0.03 --mass 0.05 > scene/log.txt 2>&1"
fi
for i in $(seq "$1" "$2"); do
  tag=$(printf "run_%02d" "$i")
  extra=""; [ "$i" -eq 0 ] && extra="--debug"
  one() { isaac "timeout 900 /isaac-sim/python.sh run_vision.py --scene /work/scene/franka_grasp.usd --outdir /work/$tag --run-id $i --seed $((6000 + i)) $extra > $tag.log 2>&1"; }
  one
  if [ ! -e "$tag/$tag.json" ] && [ ! -e "$tag/error.txt" ] && grep -aq "Segmentation fault" "$tag.log"; then
    echo "$(date +%T) $tag: Isaac Sim segfault, kept as ${tag}_isaac_crash, re-rolled once" | tee -a isaac_crashes.log
    mv "$tag" "${tag}_isaac_crash"; mv "$tag.log" "${tag}_isaac_crash.log"
    one
  fi
  if [ -e "$tag/error.txt" ] || [ ! -e "$tag/$tag.json" ]; then echo "$tag CRASH"; tail -3 "$tag/error.txt" 2>/dev/null; continue; fi
  line=$(bash -c "source /opt/ros/jazzy/setup.bash; timeout 600 python3 ros_check.py fr3.urdf $tag" 2>&1 | grep "^run_")
  echo "$(date +%T) $line"
  case "$line" in *"parity ok"*) ;; *) echo "STOP: ROS/Isaac mismatch or ROS check failed on $tag"; break;; esac
done
echo ALLDONE
