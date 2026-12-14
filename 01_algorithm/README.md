# Shared core and photo front end

- `curved_axis.py` the shared core: `select(mask, method, scale, max_width)` returns grasp point, jaw angle, width.
- `photo_pca.py` photo front end: finds the fruit by colour, then calls the core with all three methods.

    python 01_algorithm/photo_pca.py PHOTO_DIR NEW_OUT_DIR

Writes `results.csv`, `summary.md` and one overlay per photo. The 60 photos are not in the repository (a person is
visible in them).

## Results on 60 photos (REAL images, OFFLINE, no ground truth)

![four steps](media/chain_banana.jpg)

![three methods](media/three_methods_banana.jpg)

Round fruit have no long side, so their angle is not reliable:

![round fruit](media/round_fruit_no_axis.jpg)

All 13 bananas with the centerline:

![bananas](media/all_bananas_centerline.jpg)

photos 60, object found 60, reliable angle (ratio >= 1.5) 16 of 60

| group | method | n | point inside raw / filled mask | off middle of width, median / max mm | width median / max mm | jaw turned from straight axis, median / max deg | reliable angle |
|---|---|---|---|---|---|---|---|
| all | centroid | 60 | 57 / 60 | 0.8 / 9.8 | 40.5 / 51.2 | 0.0 / 0.0 | 16 |
| all | box | 60 | 51 / 55 | 0.4 / 12.5 | 40.5 / 50.8 | 0.0 / 0.0 | 16 |
| all | centerline | 60 | 56 / 60 | 0.4 / 1.8 | 40.3 / 50.8 | 0.0 / 10.1 | 16 |
| banana | centroid | 13 | 13 / 13 | 8.8 / 9.8 | 23.3 / 27.4 | 0.0 / 0.0 | 13 |
| banana | box | 13 | 8 / 8 | 11.4 / 12.5 | 24.4 / 27.0 | 0.0 / 0.0 | 13 |
| banana | centerline | 13 | 13 / 13 | 0.4 / 1.2 | 22.9 / 27.8 | 7.7 / 10.1 | 13 |
| apple | centroid | 16 | 15 / 16 | 0.5 / 1.4 | 48.9 / 51.2 | 0.0 / 0.0 | 0 |
| apple | box | 16 | 14 / 16 | 0.2 / 0.8 | 48.3 / 50.8 | 0.0 / 0.0 | 0 |
| apple | centerline | 16 | 14 / 16 | 0.2 / 0.8 | 48.3 / 50.8 | 0.0 / 0.0 | 0 |
| lemon | centroid | 13 | 13 / 13 | 0.4 / 0.6 | 38.9 / 47.5 | 0.0 / 0.0 | 2 |
| lemon | box | 13 | 13 / 13 | 0.2 / 0.6 | 39.3 / 47.5 | 0.0 / 0.0 | 2 |
| lemon | centerline | 13 | 13 / 13 | 0.4 / 0.6 | 40.1 / 47.5 | 0.0 / 5.5 | 2 |
| pear | centroid | 18 | 16 / 18 | 1.0 / 2.0 | 40.5 / 45.8 | 0.0 / 0.0 | 1 |
| pear | box | 18 | 16 / 18 | 0.7 / 1.8 | 40.3 / 44.2 | 0.0 / 0.0 | 1 |
| pear | centerline | 18 | 16 / 18 | 0.7 / 1.8 | 39.9 / 44.2 | 0.0 / 5.4 | 1 |

Read with care:
- Millimetres are **estimates**. The scale (about 0.204 mm per full-size pixel) comes from one 5 mm rivet read by eye in
  one photo. It is not measured from the photo metadata; the EXIF focus distance varies from 0.24 to 0.86 m although
  the camera height stayed nearly the same, so it is not used.
- The camera was not fixed: between photos it shifted by up to about 3 cm and rolled by up to 6 degrees (estimated by
  matching features on the table lid). Arm X,Y from photos carry at least that error.
- Fruit stand a few centimetres above the surface used for scale, so their widths read somewhat large.
- The count of 16 is sensitive to the threshold: four photos have a ratio within 0.05 of 1.5, and filling glare holes
  before measuring would make it 17 (one pear, 1.48 to 1.51).
- `centerline` aims at the middle of the width by design, so its small off-middle value is not proof of better grasps.
- "Off middle" is measured across the object only, not along it.
