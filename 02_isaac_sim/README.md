# Simulation front end (SIM)

`run_shapes.py` looks at one object with a simulated D435i from three poses, merges the depth into a cloud, rasterises
it top-down, asks the shared core (`../01_algorithm/curved_axis.py`) for a grasp, then grasps, lifts, holds and places.
The simulator's true pose is used only to place the object and to score.

## Requirements
- Isaac Sim 6.0.0-rc in Docker (image name in `IMAGE`), an NVIDIA GPU, and a folder holding PyTorch (`PYLIBS`).
- A scene made by `build_scene.py` in `scene/`, and shape files in `shapes/`.
- ROS 2 Jazzy on the host for `ros_check.py` only.

## Shapes (not included)
ShapeNetSem is non-commercial and may not be redistributed. Request it from the ShapeNet site, then:

    python3 -I make_shapes.py SHAPENET_DIR shapes

## Run
    PYLIBS=/path/to/pylibs ./run_shapes_batch.sh GPU jobs.txt      # each line: run_id shape method seed

`method` is `centroid`, `box` or `centerline`; `shape` is `block` or a name from `shapes/`.
`run_batch.sh` and `run_vision.py` are the earlier block-only batch (box midpoint method).

## Pass rules (chosen during development, not an external standard)
grasp: finger gap over 3 mm after closing. lift: lowest point over 30 mm. hold: still up after 2 s, slipped 10 mm at
most. place: within 50 mm of the target, on the table and still.

## Results
![the ten objects seen from above](media/sim_views.jpg)

The block, grasped from vision (earlier box-midpoint code):

![sim grasp](media/sim_grasp.gif)

Block batch: 20 of 20 grasped and lifted, after two earlier batches failed (11/20 and 14/20) and were fixed on new
seeds. That batch ran before the shared core and has not been rerun since.

105 runs on 13 Dec: seven objects x five seeds (7001 to 7005) x three methods. For every object and seed the settled
object pose was the same for all three methods (within 1 mm and 0.1 degrees). Raw rows: `results_three_methods.csv`.

**Read this first: the same seed does not always give the same outcome.** Seventy of these runs repeat poses run
earlier the same day with the previous code. Nine of the seventy changed between pass and fail, some with the same grasp
point and the same finger gap. A difference of a few runs between methods is therefore not meaningful. The clearest
difference is banana_b: `centroid` and `box` refuse it every time and `centerline` can attempt it.

### Bananas
Passes out of 5 (all four stages):

| object | `centroid` | `box` | `centerline` | what failed |
|---|---|---|---|---|
| banana_a | 3 | 4 | 5 | too wide at the grasp point (1 centroid, 1 box); 1 centroid slipped at lift |
| banana_b | 0 | 0 | 1 | centroid and box: too wide, 10 of 10; centerline: slipped at lift, 4 |
| banana_c | 4 | 5 | 5 | 1 centroid failed at place |

Some `banana_a` passes with `centroid` and `box` are weak grasps: the fingers closed to 22 to 40 mm on an object about
58 mm wide, so the banana moved while the fingers closed.

### Why banana_b slips
![approach, close, lift](media/banana_b_slip.jpg)

- Near its middle it is wider than the gripper limit (60 mm). `centroid` and `box` saw 64 to 68 mm there (true 64 to
  65 mm) and refused.
- `centerline` moves along the banana to the first place that fits. It saw 60.0 mm (the limit), true width 59 to
  61 mm, and the fingers closed to 54 to 57 mm, so they did hold it.
- That place is about 51 mm along the banana from the middle of its outline (`banana_grasp_position.csv`), against
  1 to 6 mm for `centerline` on banana_c.
- In the video of a failed run the banana is raised by the fingers, then drops. **Inferred, not proven:** its weight,
  that far from the jaws, turns it between the two fingers. One of five runs held with much the same numbers, so this
  grasp is on the edge. The earlier run of the same poses also passed 1 of 5, but there most drops came later, while
  carrying it.

"Off the middle" in the results is measured **across** the object only. It does not show how far along the object the
grasp is.

### Irregular shapes: hammer, donut, mug
45 more runs on 14 Dec: five seeds (7001 to 7005) x three methods, same core. The settled pose was the same for all
methods in all 15 shape and seed pairs. Raw rows: `results_irregular_shapes.csv`. One run was killed before writing a
result (cause not known) and was run again under run id 21 with the same seed.

| object (passes) | `centroid` | `box` | `centerline` |
|---|---|---|---|
| hammer (188 x 168 x 22 mm) | 5/5 | 0/5 | 5/5 |
| donut (114 x 114 x 44 mm) | 0/5 | 0/5 | 0/5 |
| mug (135 x 103 x 66 mm) | 0/5 | 0/5 | 0/5 |

**Hammer.** All three methods saw a similar width (26 to 31 mm) and closed on it, but at different places. Median
distance from the grasp point to the weight centre: `centerline` 2 mm, `centroid` 11 mm, `box` 29 mm. `box` lost the
hammer in all five runs (four at lift, one at place). The weight centre is computed from the mesh assuming even density;
it was not read from the simulator. This is one shape, so it does not show that `centerline` finds the weight centre in
general: none of the methods has a rule about weight.

**Donut and mug.** None of the runs attempted a grasp. In 27 of 30 the width at the grasp point was about 100 to 116 mm,
over the 60 mm limit (the gripper opens to 80 mm). In the other 3 (mug, seed 7003, all methods) the first view split
into two clusters. All three methods grasp across the whole outline: none can take one side of a ring, a rim or a
handle. These two shapes show that limit and do not compare the methods.

### Every object
| object | `centroid` | `box` | `centerline` |
|---|---|---|---|
| banana_a | 3/5 | 4/5 | 5/5 |
| banana_b | 0/5 | 0/5 | 1/5 |
| banana_c | 4/5 | 5/5 | 5/5 |
| carrot | 5/5 | 5/5 | 5/5 |
| bottle | 4/5 | 5/5 | 5/5 |
| ball | 5/5 | 5/5 | 5/5 |
| block | 5/5 | 5/5 | 5/5 |

Stage counts (of 35): `centroid` grasp 28, lift 27, hold 27, place 26. `box` 29, 29, 29, 29. `centerline` 35, 31, 31, 31.
The one bottle failure happened before any method was chosen (the merged point cloud split in two). The ball is compact,
so `centerline` used the `box` point there.
