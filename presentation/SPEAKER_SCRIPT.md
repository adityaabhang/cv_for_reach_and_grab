# Speaker script and timing: Where Should the Gripper Grasp?

Generated from `presentation/decks/spec.py`, the same source as the PowerPoint and the website deck. Rate used: 2.3 words per second, 6 s per class pause, 2 s change-over, 22 s minimum for a video. Planned talk: **12:20** over 36 main slides; the appendix (21 slides) is for questions.

Opening 30 s = slides 1 to 2. Closing 30 s = slides 35 to 36. **[PAUSE]** = ask the class, wait. Rollout videos last 53 to 63 s: let them play about 15 s, then advance.

| # | Section | Slide | Seconds | Cumulative |
|---|---|---|---|---|
| 1 | The problem | Where Should the Gripper Grasp? | 14 | 0:14 |
| 2 | The problem | Where would you grasp this banana? | 22 | 0:36 |
| 3 | The problem | Hard-code where the object is, and its size | 12 | 0:48 |
| 4 | The problem | Move the object and the program misses | 12 | 1:00 |
| 5 | The problem | Imitation learning: copy demonstrations | 22 | 1:22 |
| 6 | The problem | But on most runs the gripper closes beside the banana | 22 | 1:44 |
| 7 | The problem | pi0.5 succeeded in 7 of 41 real-arm runs | 29 | 2:13 |
| 8 | The problem | Same day, same settings: banana 6 of 10, hammer 1 of 10 | 27 | 2:40 |
| 9 | The problem | We compare banana and hammer only: the 7 Dec runs differ | 31 | 3:11 |
| 10 | Our idea | Let the camera tell the arm where to grasp | 19 | 3:30 |
| 11 | Our idea | On a curve, the centroid sits toward the inner edge | 22 | 3:52 |
| 12 | Our idea | The centerline follows the middle of the body | 13 | 4:05 |
| 13 | Our idea | Off the banana's middle: 8.8 mm against 0.4 mm | 36 | 4:41 |
| 14 | Our idea | One shared core: outline in, grasp out | 22 | 5:03 |
| 15 | Our idea | Three ways to choose the grasp point | 28 | 5:31 |
| 16 | Real photos | 60 photos of plastic fruit, one colour rule | 12 | 5:43 |
| 17 | Real photos | Outline found on all 60 photos | 11 | 5:54 |
| 18 | Real photos | Reliable angle on 16 of 60: the rest are round | 23 | 6:17 |
| 19 | Real photos | Photo accuracy is not measured | 12 | 6:29 |
| 20 | Real photos | Jacquard: 25 of 32 (78%) match a labelled grasp | 21 | 6:50 |
| 21 | Simulation | FR3 and a simulated D435i in Isaac Sim | 18 | 7:08 |
| 22 | Simulation | Centerline on a banana: pick and place | 23 | 7:31 |
| 23 | Simulation | Seven objects: 74%, 83% and 89% pick-and-place | 26 | 7:57 |
| 24 | Simulation | On bananas the centerline helped: 7, 9, 11 of 15 | 17 | 8:14 |
| 25 | Why it fails | banana_b slips during the lift: 1 pass in 5 | 22 | 8:36 |
| 26 | Why it fails | Why: the grasp moves 51 mm along banana_b | 23 | 8:59 |
| 27 | Why it fails | Hammer with box midpoint: 0 of 5 | 22 | 9:21 |
| 28 | Why it fails | Same hammer, centroid or centerline: 5 of 5 | 22 | 9:43 |
| 29 | Why it fails | Donut and mug: wider than the gripper | 28 | 10:11 |
| 30 | Limits | The simulated depth camera has no noise | 18 | 10:29 |
| 31 | Limits | Our algorithm has not run on the real FR3 | 20 | 10:49 |
| 32 | Limits | What worked: one core on photos and in simulation | 11 | 11:00 |
| 33 | Limits | What failed: wide and lopsided objects | 16 | 11:16 |
| 34 | Limits | Next: ruler ground truth for the photos | 14 | 11:30 |
| 35 | Close | Three things to remember | 26 | 11:56 |
| 36 | Close | Questions | 24 | 12:20 |
| 37 | Appendix | Ten objects, easy to hard | - | - |
| 38 | Appendix | Block: seen, grasped and lifted from vision | - | - |
| 39 | Appendix | Block: 20 of 20 (100%) grasped, lifted and held | - | - |
| 40 | Appendix | Object by object (passes of 5) | - | - |
| 41 | Appendix | Why sim runs failed: seven objects, 19 of 105 | - | - |
| 42 | Appendix | Why sim runs failed: irregular shapes, 35 of 45 | - | - |
| 43 | Appendix | Contact, mass and friction are simplified | - | - |
| 44 | Appendix | The camera mount in sim is assumed | - | - |
| 45 | Appendix | Two ratio definitions in the code | - | - |
| 46 | Appendix | Pass rules: ours, not requirements R-004 to R-006 | - | - |
| 47 | Appendix | pi0.5 on the real arm: all 41 runs by object (settings differed) | - | - |
| 48 | Appendix | Why 34 pi0.5 runs failed: what the frames show | - | - |
| 49 | Appendix | Three runs: commands logged, joints never moved | - | - |
| 50 | Appendix | Banana: 6 of 10 on 9 Dec | - | - |
| 51 | Appendix | Carrot: 0 of 16 on 7 Dec, closes in the air | - | - |
| 52 | Appendix | Hammer: 1 of 10, mostly never closes | - | - |
| 53 | Appendix | Four kinds of fruit | - | - |
| 54 | Appendix | Why: round fruit have no direction | - | - |
| 55 | Appendix | Why the 7 Jacquard misses happened | - | - |
| 56 | Appendix | Then: fix the two known failure causes | - | - |
| 57 | Appendix | Then: measured camera mount and a real-arm run | - | - |

## Script

**1. Where Should the Gripper Grasp?** (14 s)

OPENING (30 s, slides 1 and 2). Good afternoon, we are Aditya and Kevin. One question: where should a two-finger gripper grasp, using only a camera?

**2. Where would you grasp this banana?** (22 s)

[PAUSE 6 s. ASK THE CLASS] Point to where you would pinch this banana. Most pick the middle of the body, along the curve. The average of its pixels is not there; this talk measures how far.

**3. Hard-code where the object is, and its size** (12 s)

The oldest way: store x, y and width, and replay. It works in a factory where the object and its pose never change.

**4. Move the object and the program misses** (12 s)

Move the box and the arm closes on empty air. It knows coordinates, not the object. So the arm needs to see.

**5. Imitation learning: copy demonstrations** (22 s)

The second way: a network copies demonstrations. Here is pi0.5-DROID driving our real arm, picking the banana into the bowl. We did not train this policy; we evaluated it, and no file records which checkpoint ran. Let it play for about fifteen seconds, then move on.

**6. But on most runs the gripper closes beside the banana** (22 s)

Same banana, same day, a failure: the gripper closes five times beside it. We cannot say why; the policy's inputs and settings are not recorded. Watch for ten seconds. What we can say is how often this happened.

**7. pi0.5 succeeded in 7 of 41 real-arm runs** (29 s)

Seventeen percent, seven of forty-one, pooled over two days. Of the 34 failures, 24 closed on nothing, 7 never closed, and in 3 runs commands were logged but the joints never moved, so those look like system failures, not decisions by the policy. The failure reasons are observations from sampled video frames, checked by an AI assistant, not by a person.

**8. Same day, same settings: banana 6 of 10, hammer 1 of 10** (27 s)

[PAUSE 8 s. ASK] Six of ten against one of ten, same day, same settings. Is that enough to say bananas are easier than hammers? The intervals overlap and the exact test gives p of 0.057, so it is suggestive, not shown. Ten runs each is small.

**9. We compare banana and hammer only: the 7 Dec runs differ** (31 s)

Why not quote carrot at zero of sixteen against banana at sixty percent? Because on 7 December the logged speed was often a quarter to three-quarters of the policy output, and the images were letterboxed. On 9 December both were at full. Object, day, speed and image format are mixed together, so the carrot comparison is not fair. We do not know which factor mattered.

**10. Let the camera tell the arm where to grasp** (19 s)

Our idea has four steps: take the image, cut out the object with a colour rule, find its long axis with principal component analysis, and choose a grasp point and jaw angle. The arm part ran in simulation only.

**11. On a curve, the centroid sits toward the inner edge** (22 s)

The centroid averages every pixel of the mask. On a curved body it stays inside the fruit but slides toward the inner edge, off the middle. Here is the answer to the opening question: the obvious rule is not the middle of the banana.

**12. The centerline follows the middle of the body** (13 s)

Instead, trace the spine of the mask, take a point near its middle, and close the jaws across the spine's tangent. Same banana, different point.

**13. Off the banana's middle: 8.8 mm against 0.4 mm** (36 s)

[PAUSE 6 s. ASK] Which point would you trust? On thirteen banana photos the centroid is 8.8 millimetres off the middle, the centerline 0.4. Be careful: 0.4 is small by construction, because we put the point on the middle. It is not an accuracy, and it does not prove a better grasp. The millimetre scale comes from one 5 millimetre rivet and was not checked with a ruler.

**14. One shared core: outline in, grasp out** (22 s)

Both front ends feed the same function, curved axis select: a real photo through a colour rule, or three simulated depth views merged into a top-down mask. Out come a point, a jaw angle and a width. All 105 simulation runs logged the same file hash.

**15. Three ways to choose the grasp point** (28 s)

Three rules on the same photo: centroid, the middle of the PCA box, and centerline. The centerline switches on when the spread ratio, the square root of the ratio of the two eigenvalues, is at least 1.5. The simulator also logs a second ratio, length over width; the two differ on a banana. That is on an appendix slide.

**16. 60 photos of plastic fruit, one colour rule** (12 s)

Sixty phone photos of plastic fruit: 13 bananas, 16 apples, 13 lemons, 18 pears, one fixed colour rule, no per-photo tuning.

**17. Outline found on all 60 photos** (11 s)

All sixty outlined. That is a count of detections. It says nothing about how accurate the grasp point is.

**18. Reliable angle on 16 of 60: the rest are round** (23 s)

An angle needs a long side. Every banana passes, no apple does, because as the two eigenvalues approach each other the axis angle is undefined. That is why only 16 of 60 photos get a reliable angle. For a round fruit that fits the hand, any angle works.

**19. Photo accuracy is not measured** (12 s)

So there is no accuracy number for photos. No ground truth was recorded and the scale is assumed. Anything in millimetres is rough.

**20. Jacquard: 25 of 32 (78%) match a labelled grasp** (21 s)

An offline check on a public synthetic grasp dataset. Twenty-five of thirty-two proposals match some label, sixteen against the nearest label. Over all 48 scenes it is 25 of 48. The proposal copies the label's size, so treat it as a sanity check.

**21. FR3 and a simulated D435i in Isaac Sim** (18 s)

Now simulation: an FR3 arm and a simulated depth camera in Isaac Sim. Three views are merged, the table plane removed, and the top-down mask goes to the same core. The camera mount is assumed.

**22. Centerline on a banana: pick and place** (23 s)

The banana again, in simulation: the arm sees it, picks along the centerline, lifts, holds and places. Pass means four simulator checks. These pass rules are ours, chosen in our run code; they are not the written requirements R-004 to R-006, which these runs do not test.

**23. Seven objects: 74%, 83% and 89% pick-and-place** (26 s)

[PAUSE 6 s. ASK] Thirty-one against twenty-six of thirty-five. Proven? No. Paired on identical poses the centerline wins five and loses none, p of 0.06; against box, p of 0.5. And nine of seventy repeated poses flipped between batches. So: more passes, not proven better.

**24. On bananas the centerline helped: 7, 9, 11 of 15** (17 s)

On the three bananas, centerline passed 11 of 15, centroid 7. It helped, on fifteen runs each, a small sample. All three numbers are held down by one banana, banana b, which is next.

**25. banana_b slips during the lift: 1 pass in 5** (22 s)

[PAUSE 6 s. ASK] Watch the lift. Why do you think it drops? Fingers close, the banana rises, then it falls. Four of five centerline runs fail like this. Hold the thought for the next slide.

**26. Why: the grasp moves 51 mm along banana_b** (23 s)

Banana b is wider than the gripper limit in the middle, so the rule moves the grasp 51 millimetres along the fruit. Its weight then acts off the grasp line, about 0.06 newton-metres. That is our inference. Contact forces were not logged, so it is not measured.

**27. Hammer with box midpoint: 0 of 5** (22 s)

A different failure: the hammer, grasped at the box midpoint, 29 millimetres from the weight centre. Zero of five. One shape only, so the link to weight is suggestive.

**28. Same hammer, centroid or centerline: 5 of 5** (22 s)

Same hammer, centerline: two millimetres from the weight centre, five of five. The centroid, eleven millimetres, also passed five of five, so centroid did as well here.

**29. Donut and mug: wider than the gripper** (28 s)

[PAUSE 6 s. ASK] What grasp would work on a mug? Both are wider than the hand: 99 to 116 millimetres against 80, our limit 60. No grasp was attempted. A rim or handle grasp would work, but our rule only searches for a chord through one centre point.

**30. The simulated depth camera has no noise** (18 s)

Limits. The simulated depth is perfect: no noise, no holes. A real D435i has a few millimetres of error at 0.35 metres and our table threshold is 4. So simulation numbers are not real accuracy.

**31. Our algorithm has not run on the real FR3** (20 s)

Said once, plainly: our algorithm has not run on the real arm. The photos were offline, the arm ran in simulation, and the real-arm videos you saw are a pretrained policy. The camera mount, scale, mass and friction are assumed.

**32. What worked: one core on photos and in simulation** (11 s)

What worked: one function gave a grasp on real photos and in simulation, and the centerline helped on bananas.

**33. What failed: wide and lopsided objects** (16 s)

What failed: objects wider than the hand, and objects whose weight is off the grasp line. The method is a shape rule: it does not reason about rims, handles or weight.

**34. Next: ruler ground truth for the photos** (14 s)

Next, in order: measure real widths with a ruler, fix banana b and the hammer, and then calibrate the camera mount for one careful real-arm grasp.

**35. Three things to remember** (26 s)

Three things to remember. One: on a curved fruit the average of the pixels is the wrong place, 8.8 millimetres off, against 0.4 for the spine. Two: in simulation the centerline helped on bananas, 11 of 15 against 7, on small samples. Three: not yet shown on the real arm, and photo accuracy is unmeasured.

**36. Questions** (24 s)

CLOSING (30 s, with the previous slide). So, where should the gripper grasp? Near the middle of the body, not at the average of the pixels. We measured where each rule lands, not yet on the real arm. Thank you. Questions? The appendix holds the numbers behind every claim.

**37. Ten objects, easy to hard** (appendix)

Appendix. Ten simulated objects: seven main objects plus hammer, donut and mug. Masses and friction are guessed.

**38. Block: seen, grasped and lifted from vision** (appendix)

The arm uses only the vision result.

**39. Block: 20 of 20 (100%) grasped, lifted and held** (appendix)

Block 20 of 20 on new seeds, after two failed batches were fixed. The target was 18 of 20 with the grasp point within 10 percent of the object length. The first part passed; the 10 percent clause was not measured, so we say partly met.

**40. Object by object (passes of 5)** (appendix)

Per object. Five poses each, so one flip changes a cell by 20 points.

**41. Why sim runs failed: seven objects, 19 of 105** (appendix)

Every failed run is counted once.

**42. Why sim runs failed: irregular shapes, 35 of 45** (appendix)

Donut and mug are physically too wide.

**43. Contact, mass and friction are simplified** (appendix)

Masses 0.05 to 0.20 kg and friction 0.8 and 0.6 are guessed. Marginal grasps such as banana b depend on them. Sensitivity was not run.

**44. The camera mount in sim is assumed** (appendix)

Mount (0.07, 0, 0.02) metres is assumed. In simulation it causes no error; on a real arm one degree of tilt at 0.35 metres is about 6 millimetres.

**45. Two ratio definitions in the code** (appendix)

They agree for a rectangle or ellipse, not for a banana. In simulation the logged ratio is r′ but the switch uses r.

**46. Pass rules: ours, not requirements R-004 to R-006** (appendix)

Who chose these numbers is not recorded. R-004 (camera position within 10 percent), R-005 (motion time within 10 percent) and R-006 (grasp point within 10 percent of length) are not tested by these runs.

**47. pi0.5 on the real arm: all 41 runs by object (settings differed)** (appendix)

Pooled counts by object. Only banana and hammer share settings.

**48. Why 34 pi0.5 runs failed: what the frames show** (appendix)

What happened is observed. Why the policy did it is not established: the checkpoint and settings are not recorded. No person has verified these labels yet.

**49. Three runs: commands logged, joints never moved** (appendix)

These are probably system failures. The control script is not on this laptop.

**50. Banana: 6 of 10 on 9 Dec** (appendix)

The same clip as earlier.

**51. Carrot: 0 of 16 on 7 Dec, closes in the air** (appendix)

All 16 closed without the carrot; the carrot did not move in sampled frames. Settings differ from 9 Dec.

**52. Hammer: 1 of 10, mostly never closes** (appendix)

Same settings as banana on 9 Dec.

**53. Four kinds of fruit** (appendix)

Outline and long axis on each.

**54. Why: round fruit have no direction** (appendix)

Eigenvalues nearly equal, so the axis is undefined.

**55. Why the 7 Jacquard misses happened** (appendix)

Five misses are one rack-like object; two are barely elongated.

**56. Then: fix the two known failure causes** (appendix)

Next step two.

**57. Then: measured camera mount and a real-arm run** (appendix)

Next step three.
