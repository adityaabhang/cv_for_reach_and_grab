#!/bin/bash
# usage: ./run_shapes_batch.sh GPU JOBFILE      each job line: run_id shape method seed
# Needs scene/, shapes/, the python files, PYLIBS and docker. Every run gets a new folder under out/.
IMAGE=${IMAGE:-isaaclab_arena:latest}
PYLIBS=$(realpath "${PYLIBS:?set PYLIBS to the folder that holds torch}")
CORE=""; [ -d ../01_algorithm ] && CORE=$(realpath ../01_algorithm)   # repository layout: the shared core lives there
while read -r id shape method seed; do
  tag=$(printf "run_%02d" "$id"); dir="out/${shape}_${method}_$tag"
  [ -e "$dir" ] && continue
  arg="shapes/$shape.json"; [ "$shape" = block ] && arg=block
  one() { docker run --rm --gpus "device=$1" --entrypoint bash -e ACCEPT_EULA=Y -e PRIVACY_CONSENT=Y -e PYTHONPATH=/pylibs \
    -v "$PWD:/work" -v "$PYLIBS:/pylibs:ro" ${CORE:+-v "$CORE:/01_algorithm:ro"} -w /work "$IMAGE" \
    -c "timeout 900 /isaac-sim/python.sh run_shapes.py --scene /work/scene/franka_grasp.usd --shape $arg --method $method --run-id $id --seed $seed --outdir /work/$dir > out/${shape}_${method}_$tag.log 2>&1; chown -R $(id -u):$(id -g) /work/out" < /dev/null; }
  one "$1"
  if [ ! -e "$dir/$tag.json" ] && [ ! -e "$dir/error.txt" ] && grep -aq "Segmentation fault" "$dir.log"; then
    mv "$dir" "${dir}_isaac_crash"; mv "$dir.log" "${dir}_isaac_crash.log"; one "$1"
  fi
  if [ -e "$dir/$tag.json" ]; then
    python3 -c "import json,sys;d=json.load(open(sys.argv[1]));print(sys.argv[2],d['result'],d['reason'])" "$dir/$tag.json" "$(date +%T) $shape $method $tag"
  else echo "$shape $method $tag CRASH"; fi
done < "$2"
echo ALLDONE
