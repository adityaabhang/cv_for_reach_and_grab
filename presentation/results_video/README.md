# Simulation result videos (latest runs only)

One mp4 per run, named `<object>_<method>_run_<n>.mp4`, with the per-run outcome in the `results.csv` beside it.

| Folder | Videos | What it shows |
|---|---|---|
| `three_methods/` | 105 | Centroid, box and centerline grasps on 35 scenes (bananas, carrot, block, Jacquard ball and bottle). Result: 26 / 29 / 31 of 35. |
| `irregular_shapes/` | 46 | Hammer, donut and mug, three methods, 5 seeds each (hammer centerline also has run 21). Result: hammer 5/0/5, donut 0, mug 0. |
| `block_v12/` | 21 | Block pick and place, 20 counted runs plus one debug run (run_00). The CSV holds the v12 rows only. |

Pass rules are our own (grasp opening >3 mm, lift >30 mm, hold drop <=10 mm after 2 s, place within 50 mm), not requirements R-004 to R-006.

Not included: the real-arm pi0.5 rollout videos other than the nine clips in `presentation/web/media`. Some of those frames show a person's legs, so they stay local until they are cropped or blurred. Older runs (v9 to v11, the superseded shape batch) are also left out.
