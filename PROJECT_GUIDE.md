# Project guide: where should an FR3 gripper grasp, using what a camera sees?

Written 14 December 2026. Read this one file to understand the whole project. Paths starting `01_`, `02_`, `03_` are
in the GitHub repository. Other paths are in the working folder `~/ECET-cv` on your laptop, which holds the raw data
and evidence and is not all on GitHub.

**Labels used:** REAL = real hardware or camera. SIM = Isaac Sim. OFFLINE = run on stored images.

Contents: [1 Summary](#1-one-page-summary) · [2 History](#2-history) · [3 How the code moved](#3-how-the-code-moved) ·
[4 Folder map](#4-folder-map) · [5 Algorithm](#5-the-algorithm-in-plain-words) · [6 Data](#6-data) ·
[7 Results](#7-results) · [8 Proof](#8-where-each-claim-is-checked) · [9 Failures](#9-failure-analysis) ·
[10 Limits](#10-what-we-cannot-claim) · [11 Glossary](#11-glossary) · [12 Professor questions](#12-professor-questions) ·
[13 How to run](#13-how-to-run-everything)

---

## 1. One-page summary

**Question.** A two-finger gripper needs a point to grab, an angle to close at, and a width that fits. How do we get
those from a camera?

**Method.** Find the object's outline (from colour in a photo, or from a depth cloud in sim), then ask one shared
function for the grasp. It has three ways to choose the point:

| Method | Point | Jaws |
|---|---|---|
| `centroid` | average of the outline's pixels | across the straight PCA axis |
| `box` | middle of the straight PCA box | across the straight PCA axis |
| `centerline` | middle of the curved spine, if the object is elongated; otherwise same as `box` | across the local spine direction |

**Headline results.**

| What | Result | Label |
|---|---|---|
| Real photos outlined | 60 / 60 (accuracy not measured) | OFFLINE on REAL |
| Photos with a reliable angle | 16 / 60 | OFFLINE on REAL |
| Jacquard synthetic scenes | 25 / 32 matched any label, 16 / 32 the nearest | OFFLINE |
| Block grasp and lift | 20 / 20 | SIM |
| Seven objects, pick and place: centroid, box, centerline | 26, 29, 31 of 35 | SIM |
| Three bananas: centroid, box, centerline | 7, 9, 11 of 15 | SIM |
| Hammer: centroid, box, centerline | 5/5, 0/5, 5/5 | SIM |
| Donut and mug | 0/5 for every method | SIM |
| pi0.5 policy on the real arm (context) | 7 / 41, banana 6 / 10 | REAL |

**Limits in one line.** `centerline` helped on bananas, on small samples; round, wide and lopsided objects are hard;
photo scale is assumed, not ruler-checked; our algorithm has never moved the real arm.

---

## 2. History

Times are US Eastern.

| Date | What happened |
|---|---|
| Thu 3 Dec | Planning and first scene and bridge code in a separate project (`~/projects/franka-pca-grasp`). No grasp algorithm; it never ran in Isaac. |
| Sun 6 Dec | `build_scene.py` and the setup guide; first push to GitHub (commit 6b0c70a); GPU machine checked |
| Mon 7 Dec, night | Scripted pick videos (not vision). First grasp algorithm: PCA on 48 Jacquard scenes. First vision grasp in sim. |
| Mon 7 Dec, day | Block batches: v9 failed 11/20, v10 passed 20/20 |
| Tue 8 Dec | Camera found to be a RealSense; robot PC inspected read-only (it runs Polymetis); ROS link and mirror tests; 60 photos taken |
| Wed 9 Dec | Decision: demo uses a D435i camera model. First photo run (`photo_pca.py`, centroid). 41 rollout files turned into videos. |
| Sat 12 Dec | Everything to date committed and pushed to a branch (80af274) |
| Sun 13 Dec | v11 failed 14/20 (a view was out of reach), v12 passed 20/20. Audit and validation folder. Curved-banana method. First shape runs. One shared core with three methods; 105 sim runs. |
| Mon 14 Dec | Photo scale traced to one rivet. Hammer, donut, mug: 45 runs. Slides, this guide, repository update. |

---

## 3. How the code moved

1. **Jacquard, centroid.** The first script (`vision_loop.py`) took a synthetic depth image, removed the table, ran
   PCA on the object's pixels, and proposed a grasp at the pixel average, jaws across the long axis.
2. **Sim, box midpoint.** The same night the simulator version (`vision_core.py`, `run_vision.py`) followed the written
   rule "grasp at the midpoint of the longest side". That is a slightly different point.
3. **Photos, centroid again.** Two days later the photo script (`photo_pca.py`) used the pixel average. Nobody chose
   to split the methods; they grew separately.
4. **The banana curve.** On curved bananas a straight axis and an average point sit off the middle of the body.
   `curved_axis.py` was written to follow the spine instead.
5. **One shared core.** On 13 December all three rules went into `curved_axis.select`. Photos and sim both call it, so
   they can be compared fairly: **same algorithm core, different sensing front ends.**

---

## 4. Folder map

### Repository (GitHub)

| Path | Purpose | Status |
|---|---|---|
| `README.md`, `PROJECT_GUIDE.md`, `UNVERIFIED.md` | showcase, this guide, what is not checked | current |
| `environment.yml`, `.gitignore` | host environment; what must not be committed | current |
| `01_algorithm/curved_axis.py` | shared grasp core | current |
| `01_algorithm/photo_pca.py` | photo front end | current |
| `02_isaac_sim/grasp3d.py`, `run_shapes.py`, `run_shapes_batch.sh` | sim front end and shape runs | current |
| `02_isaac_sim/make_shapes.py`, `build_scene.py` | meshes to shape files; the FR3 scene | current |
| `02_isaac_sim/vision_core.py` | cloud, table removal, clustering | current |
| `02_isaac_sim/run_vision.py`, `run_batch.sh`, `summarize_runs.py`, `ros_check.py` | block-only batch | earlier experiment, still the source of 20/20 |
| `02_isaac_sim/reach_study.py`, `ros_joint_node.py`, `sim_bridge.py` | reach check and ROS link | supporting |
| `02_isaac_sim/results_*.csv`, `banana_grasp_position.csv` | latest result rows | current |
| `03_vla_rollouts/` | rollout tally, summary, one GIF, `smooth_video.py` | context only |

### Working folder `~/ECET-cv` (extra things not in the repository)

| Path | What | Status |
|---|---|---|
| `Photos-1-001 (1)/` | the 60 photos (a person is visible) | data |
| `pi05_rollouts/` | 41 rollout `.npz` and videos | data |
| `runs/v9` to `v12` | block batches | v12 is current; v9, v11 are kept failures |
| `validation/6_three_methods/` | photos and 105 sim runs on the shared core | **current** |
| `validation/7_irregular_shapes/` | hammer, donut, mug | **current** |
| `validation/1_images` to `3_rollout_video` | image panels, block evidence, rollout video | supporting |
| `validation/4_curved_axis/`, `5_sim_shapes/` | first curved-axis study and shape runs, previous code | **superseded**, do not quote |
| `runs/photo_outlines/` | first photo outputs | **superseded** |
| `presentation/deck/` | slides, PDF, speaker notes, clips | current |
| `presentation/AUDIT.md` | 13 Dec audit | partly superseded by the deck and this guide |
| `vision_loop.py` | Jacquard script | frozen |
| `mirror_*.py`, `pick_video.py` | live mirror and scripted picks | parked |
| `npz_to_video.py`, `smooth_video.py` | rollout videos | utilities |
| `HANDOFF.md`, `BUILD_WORKFLOW.md` | working notes | notes |
| `TELEOP_GUIDE.md`, `CONNECT_FR3_GUIDE.md`, `robot_pc_report.txt` | lab notes with internal addresses | never publish |

---

## 5. The algorithm in plain words

```
camera --> outline of the object --> PCA --> grasp point --> jaw angle, width --> arm coordinates
           photo: colour rule        |       3 methods
           sim: depth cloud,         +-- centre = average position
                top-down grid            long axis = direction of most spread
```

- **Outline.** Photo: keep strongly coloured, bright pixels; take the largest blob. Sim: merge three depth views into
  points, remove the table, keep the object's points, draw them on a 2.5 mm top-down grid.
- **PCA.** Finds the direction in which the object's pixels spread most (the long axis) and the one across it.
- **Ratio.** Spread along divided by spread across (standard deviations). At 1.5 or more the long axis is trusted.
  Below that the object is treated as round: an angle is still printed but means little.
- **Centerline.** Fill holes, measure each pixel's distance to the edge, thin the shape to a one-pixel spine, keep the
  longest path. Pick a point near its middle whose width fits the gripper. Close the jaws across the spine there.
- **Jaw angle.** 90 degrees to the long axis (or to the spine).
- **Width.** Length of the object along the jaw line through the point. Over 60 mm is refused (the gripper opens
  80 mm, less 20 mm clearance).
- **Coordinates.** Photo: pixels times one scale, about 0.204 mm per pixel, then an assumed camera pose gives arm X and
  Y; height is a constant. Sim: metres directly from the simulated depth, height measured from the cloud.

```
    centroid                         centerline
     .-""-.                           .-""-.
   /   x    \    x sits toward      /  ~~x~  \     x sits on the
  /  .-""-.  \   the inner edge    /  .-""-.  \    spine, mid-width
 (__/      \__)                   (__/      \__)
```

**Assumed, not measured:** photo scale, photo camera pose, flat table; in sim the camera mount and view angle, noise-free
depth, object masses, friction, and the pass thresholds.

---

## 6. Data

| Data | What it is | Size | Source | Limits |
|---|---|---|---|---|
| Phone photos | Pixel 10 Pro ultrawide, 8 Dec, plastic banana 13, apple 16, lemon 13, pear 18 | 60 | taken in the lab; photographer not recorded | a person is visible: crops only, not on GitHub |
| Jacquard sample | synthetic RGB-D scenes with grasp labels | 10 objects, 48 scenes | downloaded by you | terms not checked: not published |
| ShapeNetSem | 3D meshes with metadata | used: 3 bananas, carrot, bottle, ball, hammer, donut, mug | ShapeNet, downloaded by you | non-commercial, no redistribution: neither meshes nor converted files are published |
| Policy rollouts | two cameras, joints, gripper, prompt, success flag | 41 `.npz` (21 on 7 Dec, 20 on 9 Dec) | real arm; who recorded them is not recorded | checkpoint and training not recorded |

---

## 7. Results

Only the latest numbers. Older folders are marked superseded in section 4.

### 7.1 Photos (OFFLINE on REAL images, no ground truth)
Source: `validation/6_three_methods/photos/`. Scale assumed, not ruler-checked.

| Off the middle of width, median mm | centroid | box | centerline | reliable angle |
|---|---|---|---|---|
| banana (13) | 8.8 | 11.4 | 0.4 | 13 |
| apple (16) | 0.5 | 0.2 | 0.2 | 0 |
| lemon (13) | 0.4 | 0.2 | 0.4 | 2 |
| pear (18) | 1.0 | 0.7 | 0.7 | 1 |
| point inside the raw outline, of 60 | 57 | 51 | 56 | 16 in total |

`centerline` aims at the middle of the width by design, so its small number does not prove better grasps.

### 7.2 Jacquard (OFFLINE, synthetic; earlier script, not the shared core)
48 scenes: 14 rejected as not elongated, 2 split in two, 32 proposed. 25 matched any labelled grasp, 16 the nearest.
Mean centre error 19.9 px, mean angle error 10.7 degrees. Pass rule: angle within 30 degrees, overlap over 25 %.

### 7.3 Simulation, pick and place (SIM, noise-free depth)
Source: `validation/6_three_methods/sim/RESULTS.md` and `7_irregular_shapes/sim/RESULTS.md`. Passes of 5, same poses
for all methods. A pass needs grasp (finger gap over 3 mm), lift (over 30 mm), hold (2 s, slip 10 mm at most) and place
(within 50 mm, still).

| Object | centroid | box | centerline |
|---|---|---|---|
| banana_a | 3 | 4 | 5 |
| banana_b | 0 | 0 | 1 |
| banana_c | 4 | 5 | 5 |
| carrot | 5 | 5 | 5 |
| bottle | 4 | 5 | 5 |
| ball | 5 | 5 | 5 |
| block | 5 | 5 | 5 |
| **seven objects, of 35** | **26** | **29** | **31** |
| hammer | 5 | 0 | 5 |
| donut | 0 | 0 | 0 |
| mug | 0 | 0 | 0 |

Stage counts of 35: centroid grasp 28, lift 27, hold 27, place 26; box 29 at every stage; centerline 35, 31, 31, 31.

**Repeatability:** nine of seventy repeated poses changed between pass and fail. Do not rank the methods on totals.

### 7.4 Block baseline (SIM)
`runs/v12`: 20 of 20 grasped, lifted 4 cm and held; no place step. Earlier box-midpoint code, run before the shared
core and not rerun since. Before it: v9 11/20, v10 20/20 (ZED-like camera), v11 14/20.

### 7.5 pi0.5 rollouts (REAL, context only)
Source: `presentation/rollout_tally.csv`.

| Task object | Successes |
|---|---|
| Banana | 6 / 10 |
| Hammer | 1 / 10 |
| Block to bowl | 0 / 4 |
| Carrot | 0 / 16 |
| Bowl | 0 / 1 |
| **Total** | **7 / 41** |

The files flag 8; one is wrong (`20261207_183233_ep0`, the joints never moved).

---

## 8. Where each claim is checked

| Claim | Look here | How to check by eye |
|---|---|---|
| 60/60, 16/60 | `validation/6_three_methods/photos/` | open the overlays; `results.csv` has one row per photo and method |
| Jacquard | `presentation/jacquard_offline_summary.md` | counts and pass rule |
| Block 20/20 | `runs/v12/summary.md`, run videos | watch a few `run_*.mp4` |
| 26/29/31 | `validation/6_three_methods/sim/` | `results.csv`; each folder in `out/` has JSON, images, video |
| Hammer, donut, mug | `validation/7_irregular_shapes/sim/` | same layout |
| Same core in sim | `core_sha256` column | `8b2d6991014f3f30` on every row |
| 7/41 | `presentation/rollout_tally.csv` | watch the videos in `pi05_rollouts/` |
| Image panels | `validation/1_images/` | original, outline, centroid and axes side by side |

`validation/` is on your laptop only (the photos show a person). One run in the hammer set was killed before writing a
result and was repeated under a new run id with the same seed.

---

## 9. Failure analysis

| Failure | What happens | Why | What would fix it |
|---|---|---|---|
| Round fruit (44 of 60) | no trustworthy angle | no long side exists | none needed if it fits: any angle works |
| Banana curve | centroid 8.8 mm off the middle (scale assumed) | the average of an arc sits inside the bend | `centerline` |
| banana_b | centroid and box refuse it 10/10; centerline 1/5 | middle seen 64 to 68 mm wide, limit 60; centerline moves about 51 mm toward the stem and it slips at lift | cause of slip inferred (weight turns it); a rule that limits distance from the middle |
| Hammer with `box` | 0/5, lost at lift or place | grasp 29 mm from the weight centre (centroid 11, centerline 2) | a weight-aware rule. One shape, so only suggestive |
| Donut, mug | no grasp attempted | wider than the limit (donut 112 to 116 mm, mug 99 to 106 mm); 3 mug runs saw two blobs | rim or handle grasps |
| v9, v11 block batches | 11/20, 14/20 | motion time, reach, one view out of reach | fixed and passed on new seeds |
| Rollouts | 34 of 41 failed | 24 closed without finishing, 7 never closed, 3 barely moved; causes unknown | needs the checkpoint and settings first |

---

## 10. What we cannot claim

| Do not say | Because |
|---|---|
| "Verified" or "accurate" on photos | no ground truth |
| Photo millimetres come from the focal length or metadata | they come from one 5 mm rivet read by eye; the focal length cancels |
| `centerline` is better | five poses per object, repeats vary |
| Our algorithm ran on the real arm | it never has |
| The centroid method's failures led to pi0.5 | no link is shown; the centroid never ran on the arm |
| We tried the Franka Control Interface | never attempted |
| We trained pi0.5 or know its checkpoint | neither is recorded |
| Real-to-sim or sim-to-real | nothing measured from the real setup enters the sim |
| Sub-millimetre accuracy | sim depth has no noise |

---

## 11. Glossary

| Term | Meaning |
|---|---|
| PCA | principal component analysis: finds the direction in which points spread most |
| centroid | average position of the object's pixels or points |
| centerline | the spine of a shape, followed along its curve |
| Jacquard | synthetic grasp dataset with labelled grasp rectangles |
| ShapeNetSem | library of 3D object models with size metadata |
| Polymetis | robot control software running on the lab's robot PC (not ROS 2) |
| pi0.5 | a vision-language-action policy by Physical Intelligence: cameras and a sentence in, actions out |
| DROID | a large real-robot manipulation dataset and hardware setup; some pi0.5 checkpoints are fine-tuned on it. Which checkpoint ran here is not recorded |
| D435i | Intel RealSense depth camera |

---

## 12. Professor questions

**Did your algorithm run on the robot?**
No. It ran on photos and in Isaac Sim. The real-arm videos are a pretrained pi0.5 policy, shown as context. The robot is
shared and the camera mount has not been measured.

**How accurate is it?**
On real photos we have not measured accuracy: there is no ground truth. In sim the depth has no noise, so I would not
quote its errors as real accuracy.

**So is centerline better?**
It helped on bananas, 11 of 15 against 7 and 9, and on the hammer it matched centroid. The samples are small and the
same seed can change outcome, so I would not call it proven.

**Is it really the same algorithm in both?**
The grasp selection is the same function, and every sim run logs its hash. The front ends differ: colour mask in pixels
versus depth cloud in metres.

**Where do your millimetres come from on photos?**
From one 5 mm rivet in one photo. The scale is assumed, not ruler-checked.

**Why pi0.5?**
As context: a learned policy on the real arm. It is not a comparison with our method and it did not fix any failure of
ours.

**Why not GraspNet or another learned grasp model?**
The task set for this project was a PCA method. Its limits are on the failure slide.

**What did you do yourself?**
Answer this one in your own words: the code was written with an AI assistant under your direction.

**What would you do next?**
Ruler ground truth, measured camera mount, then one careful real-arm grasp with the shared core.

---

## 13. How to run everything

**Host environment** (photos, video tools):

    conda env create -f environment.yml
    conda activate fr3-grasping

Python 3.14.7, numpy 2.5.4, Pillow 12.3.0, ffmpeg 9.1, OpenCV headless. Tested on one Linux machine for
`photo_pca.py`, `smooth_video.py` and importing the core.

**Photos:**

    python 01_algorithm/photo_pca.py PHOTO_DIR NEW_OUT_DIR

Expected on the 60 photos: `photos 60, object found 60, reliable angle (ratio >= 1.5) 16 of 60`, plus `results.csv`,
`summary.md` and one overlay per photo.

**Simulation** (needs an Isaac Sim 6.0.0-rc Docker image, an NVIDIA GPU, a folder with PyTorch, your own ShapeNetSem
copy). Work in a copy of `02_isaac_sim/`:

    python3 -I make_shapes.py SHAPENET_DIR shapes
    # build the scene once with build_scene.py inside the container: --robot fr3 --out scene/franka_grasp.usd --block 0.08 0.02 0.03 --mass 0.05
    PYLIBS=/path/to/pylibs ./run_shapes_batch.sh 0 jobs.txt     # each line: run_id shape method seed

Example job line: `11 banana_a centerline 7001`. Expected: a folder `out/banana_a_centerline_run_11/` with
`run_11.json`, views and a video, and a line `... banana_a centerline run_11 pass`.

**Block batch** (also needs ROS 2 Jazzy on the host):

    PYLIBS=/path/to/pylibs ./run_batch.sh 0 20

Run 0 is a debug pose; 1 to 20 are counted. Expected: a `run_NN/` folder per run and `ALLDONE`.

**Slides** (laptop only): `presentation/deck/make_assets.py` cuts the images, `build_deck.js` writes the `.pptx`
(needs Node with `pptxgenjs`), LibreOffice exports the PDF.
