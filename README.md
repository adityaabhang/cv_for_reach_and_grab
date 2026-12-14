# Where should an FR3 parallel gripper grasp, using what a camera sees?

One grasp-selection core (`01_algorithm/curved_axis.py`) with three methods, used on real photos and in simulation.
**Same algorithm core, different sensing front ends.**

![A real banana with the curved centerline and the chosen grasp](01_algorithm/media/hero.jpg)

| Headline result | | Where |
|---|---|---|
| Real photos outlined | 60 of 60 (accuracy not measured) | `01_algorithm/` |
| Photos with a reliable angle | 16 of 60 | `01_algorithm/` |
| Seven objects, pick and place in sim: `centroid`, `box`, `centerline` | 26, 29, 31 of 35 | `02_isaac_sim/` |
| Block grasp and lift in sim (earlier `box` code) | 20 of 20 | `02_isaac_sim/` |
| Our method on the real arm | not run | `UNVERIFIED.md` |

To understand the whole project, read **[PROJECT_GUIDE.md](PROJECT_GUIDE.md)**.

| Method | What it picks |
|---|---|
| `centroid` | mask centroid, jaws across the straight PCA axis (the photo method) |
| `box` | midpoint of the straight PCA box, same jaws (the earlier sim baseline) |
| `centerline` | middle of the curved centerline for elongated objects (ratio 1.5 or more), otherwise `box` |

| Front end | Input | Mask |
|---|---|---|
| Photos (`01_algorithm/photo_pca.py`) | one phone image | colour threshold, pixels, assumed scale |
| Simulation (`02_isaac_sim/grasp3d.py`) | three simulated D435i depth views | point cloud rasterised top-down at 2.5 mm, metres |

## Results

Photos (REAL images, processed offline, no ground truth): object found in 60 of 60; an elongated shape, and so a
reliable angle, in 16 of 60. Millimetres on photos use an assumed scale, not ruler-checked. Details in
`01_algorithm/README.md`.

Synthetic images (Jacquard, an earlier script with the `centroid` rule): a proposed grasp matched any labelled grasp in
25 of 32 scenes and the nearest one in 16 of 32.

Simulation (SIM, noise-free depth, same object poses for all methods):

| method | all seven objects | three bananas |
|---|---|---|
| `centroid` | 26 of 35 | 7 of 15 |
| `box` | 29 of 35 | 9 of 15 |
| `centerline` | 31 of 35 | 11 of 15 |

A pass means grasp, lift, hold and place all succeeded. Five poses per object is a small sample, and repeating a seed
can change the outcome, so do not rank the methods on these totals. All four `centerline` failures are one banana
slipping out during the lift. Details in `02_isaac_sim/README.md`.

On three irregular shapes (15 runs per method), `centroid` and `centerline` passed 5 of 5 on a hammer and `box` 0 of 5.
No method could attempt a donut or a mug: their outline is wider than the gripper limit.

Real arm: **neither grasp method has run on it.**

Separate context (`03_vla_rollouts/`): a learned policy, recorded as pi0.5, succeeded in 7 of 41 real-arm rollouts
(banana 6 of 10). Its checkpoint and training are not recorded.

## Folders
- `01_algorithm/` shared core and photo front end
- `02_isaac_sim/` simulation front end and runners
- `03_vla_rollouts/` summary of real-arm policy rollouts
- `PROJECT_GUIDE.md` the whole project in one file
- `UNVERIFIED.md` what has not been checked

## Setup
    conda env create -f environment.yml && conda activate fr3-grasping
If the solver fails on a machine that also has the `defaults` channel, put `CONDA_CHANNEL_PRIORITY=strict` in front.
