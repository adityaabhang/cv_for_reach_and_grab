"""Single source for both decks (PowerPoint and website). One dict per slide.
kinds: title hook arm video img many two stat bars table text flow thumbs end
sec: 1..7 = main talk sections, 8 = appendix.  secs = seconds spoken (0 in appendix).
Colour roles: ours / base / fail (red, failures only)."""

TITLE = "Where Should the Gripper Grasp?"
SUBTITLE = "PCA and Centerline Grasp Selection from Camera Images, Tested on Photos and in Simulation"
COURSE = "ECET 549 · Advanced Computer Vision for Sensing and Automation · Fall 2026"
AUTHORS = "Aditya Abhang · Kevin Biju Mathew"
SECTIONS = ["The problem", "Our idea", "Real photos", "Simulation", "Why it fails", "Limits", "Close"]
APPENDIX = "Appendix"

EV6 = "validation/6_three_methods/"
EV7 = "validation/7_irregular_shapes/sim"
R = 1548 / 600          # simulator clip aspect
BASE = "base"

SLIDES = []


def S(kind, sec, title, src="", kick="", notes="", secs=0, thread=False, **p):
    SLIDES.append(dict(kind=kind, sec=sec, title=title, src=src, kick=kick, notes=notes, secs=secs, thread=thread, **p))


# =============================================================== 1 THE PROBLEM
S("title", 1, TITLE, "", "", secs=8,
  notes="OPENING (30 s, slides 1 and 2). Good afternoon, we are Aditya and Kevin. One question: where should a two-finger gripper grasp, using only a camera?")
S("hook", 1, "Where would you grasp this banana?", "photo 20261208 (REAL), processed offline", "Hold that thought: we come back to it at slide 11",
  secs=25, thread=True, image="raw.jpg",
  notes="[PAUSE 6 s. ASK THE CLASS] Point to where you would pinch this banana. Most pick the middle of the body, along the curve. The average of its pixels is not there; this talk measures how far.")
S("arm", 1, "Hard-code where the object is, and its size", "illustration", "Conventional way 1", secs=15, miss=False,
  notes="The oldest way: store x, y and width, and replay. It works in a factory where the object and its pose never change.")
S("arm", 1, "Move the object and the program misses", "illustration", "Its limit", secs=15, miss=True,
  notes="Move the box and the arm closes on empty air. It knows coordinates, not the object. So the arm needs to see.")
S("video", 1, "Imitation learning: copy demonstrations", "pi05_rollouts/20261209_120948_ep0 · 224×224 source, Lanczos upscale, recorded speed",
  "Conventional way 2 · a success", secs=25, thread=True, name="roll_banana_success", ratio=2.0,
  caption="Real arm, pi0.5: room camera and wrist camera",
  notes="The second way: a network copies demonstrations. Here is pi0.5-DROID driving our real arm, picking the banana into the bowl. "
        "We did not train this policy; we evaluated it, and no file records which checkpoint ran. Let it play for about fifteen seconds, then move on.")
S("video", 1, "But on most runs the gripper closes beside the banana", "pi05_rollouts/20261209_121306_ep2 · rollout_failures.csv", "A failure, same banana, same day",
  secs=25, thread=True, fail=True, name="roll_banana_fail", ratio=2.0, caption="Five closes, none around the banana",
  notes="Same banana, same day, a failure: the gripper closes five times beside it. We cannot say why; the policy's inputs and settings are not recorded. "
        "Watch for ten seconds. What we can say is how often this happened.")
S("stat", 1, "pi0.5 succeeded in 7 of 41 real-arm runs", "presentation/rollout_tally.csv · rollout_failures.csv", "All 41 runs; the settings were not all the same",
  secs=20, number="17%", under="7 of 41 rollouts, all runs pooled", image="roll_hammer_fail.jpg", caption="hammer: the gripper never closes",
  reason=["34 failures:", "24 closed without the object", "7 never commanded the gripper to close", "3 commands logged, joints did not move"],
  notes="Seventeen percent, seven of forty-one, pooled over two days. Of the 34 failures, 24 closed on nothing, 7 never closed, and in 3 runs commands were "
        "logged but the joints never moved, so those look like system failures, not decisions by the policy. "
        "The failure reasons are observations from sampled video frames, checked by an AI assistant, not by a person.")
S("bars", 1, "Same day, same settings: banana 6 of 10, hammer 1 of 10", "presentation/rollout_tally.csv · 9 Dec only · 10 runs each",
  "The fair comparison · small samples", secs=30,
  rows=[("banana  6/10", 60, "ours", "60%"), ("hammer  1/10", 10, BASE, "10%")], maximum=60,
  foot="95% Wilson intervals: banana 31–83%, hammer 2–40%. Exact Fisher test p = 0.057, not significant at 0.05.",
  notes="[PAUSE 8 s. ASK] Six of ten against one of ten, same day, same settings. Is that enough to say bananas are easier than hammers? "
        "The intervals overlap and the exact test gives p of 0.057, so it is suggestive, not shown. Ten runs each is small.")
S("table", 1, "We compare banana and hammer only: the 7 Dec runs differ", "presentation/rollout_tally.csv · logged speed in each run file",
  "Why carrot 0 of 16 is left out", secs=25,
  data=[["", "7 Dec", "9 Dec"], ["runs", "21", "20"], ["objects", "carrot 16, block 4, bowl 1", "banana 10, hammer 10"],
        ["successes", "0 of 21", "7 of 20"], ["logged joint speed vs policy output", "0.25, 0.6, about 0.75 (mostly)", "1.0 in all 20"],
        ["room-camera image", "letterboxed (black bars)", "fills the square"]],
  widths=[.32, .36, .32], row=0.6, size=18, best=(),
  notes="Why not quote carrot at zero of sixteen against banana at sixty percent? Because on 7 December the logged speed was often a quarter to three-quarters of "
        "the policy output, and the images were letterboxed. On 9 December both were at full. Object, day, speed and image format are mixed together, so the carrot comparison is not fair. "
        "We do not know which factor mattered.")

# =============================================================== 2 OUR IDEA
S("many", 2, "Let the camera tell the arm where to grasp", "01_algorithm · photo processed offline", "Four steps on one banana photo", secs=20, thread=True,
  items=[("raw.jpg", "1 · camera image"), ("step_mask.jpg", "2 · outline"), ("step_axis.jpg", "3 · PCA direction"), ("step_grasp.jpg", "4 · grasp point")],
  notes="Our idea has four steps: take the image, cut out the object with a colour rule, find its long axis with principal component analysis, and choose a grasp point and jaw angle. "
        "The arm part ran in simulation only.")
S("img", 2, "On a curve, the centroid sits toward the inner edge", "01_algorithm · one banana photo", "Centroid: the average of all mask pixels", secs=20, thread=True,
  image="centroid_big.jpg",
  notes="The centroid averages every pixel of the mask. On a curved body it stays inside the fruit but slides toward the inner edge, off the middle. "
        "Here is the answer to the opening question: the obvious rule is not the middle of the banana.")
S("img", 2, "The centerline follows the middle of the body", "01_algorithm · the same photo", "Centerline: follow the spine, close the jaws across it", secs=20, thread=True,
  image="centerline_big.jpg",
  notes="Instead, trace the spine of the mask, take a point near its middle, and close the jaws across the spine's tangent. Same banana, different point.")
S("bars", 2, "Off the banana's middle: 8.8 mm against 0.4 mm", EV6 + "photos/results.csv · 13 bananas · scale assumed", "Before and after · median over 13 photos",
  secs=30, thread=True, rows=[("centroid", 8.8, BASE, "8.8 mm"), ("centerline", 0.4, "ours", "0.4 mm")], maximum=8.8,
  foot="0.4 mm is small by design: the point is placed on the middle line. It shows where the point lands, not that the grasp is better.",
  notes="[PAUSE 6 s. ASK] Which point would you trust? On thirteen banana photos the centroid is 8.8 millimetres off the middle, the centerline 0.4. "
        "Be careful: 0.4 is small by construction, because we put the point on the middle. It is not an accuracy, and it does not prove a better grasp. The millimetre scale comes from one 5 millimetre rivet and was not checked with a ruler.")
S("flow", 2, "One shared core: outline in, grasp out", "01_algorithm/curved_axis.py", "Same function on photos and in simulation", secs=15,
  notes="Both front ends feed the same function, curved axis select: a real photo through a colour rule, or three simulated depth views merged into a top-down mask. "
        "Out come a point, a jaw angle and a width. All 105 simulation runs logged the same file hash.")
S("many", 2, "Three ways to choose the grasp point", "01_algorithm · same photo, three methods", "Centroid and box are baselines; centerline needs spread ratio ≥ 1.5", secs=20, thread=False,
  items=[("m_centroid.jpg", "centroid · average of the mask"), ("m_box.jpg", "box · middle of the PCA box"), ("m_centerline.jpg", "centerline · middle of the spine")],
  notes="Three rules on the same photo: centroid, the middle of the PCA box, and centerline. The centerline switches on when the spread ratio, the square root of the ratio of the two eigenvalues, is at least 1.5. "
        "The simulator also logs a second ratio, length over width; the two differ on a banana. That is on an appendix slide.")

# =============================================================== 3 REAL PHOTOS
S("img", 3, "60 photos of plastic fruit, one colour rule", EV6 + "photos · 60 phone photos", "Crops only: the full photos show a person", secs=15,
  image="grid60.jpg",
  notes="Sixty phone photos of plastic fruit: 13 bananas, 16 apples, 13 lemons, 18 pears, one fixed colour rule, no per-photo tuning.")
S("stat", 3, "Outline found on all 60 photos", EV6 + "photos · every overlay", "Found means an outline was produced", secs=15,
  number="60 / 60", under="objects outlined", image="grid60.jpg",
  reason="A detection count, not an accuracy: these photos have no ground truth.",
  notes="All sixty outlined. That is a count of detections. It says nothing about how accurate the grasp point is.")
S("bars", 3, "Reliable angle on 16 of 60: the rest are round", EV6 + "photos/results.csv · spread ratio ≥ 1.5", "Reason: 44 of 60 have no long side", secs=20, thread=True,
  rows=[("banana", 13, "ours", "13 / 13"), ("apple", 0, BASE, "0 / 16"), ("lemon", 2, BASE, "2 / 13"), ("pear", 1, BASE, "1 / 18")], maximum=13,
  notes="An angle needs a long side. Every banana passes, no apple does, because as the two eigenvalues approach each other the axis angle is undefined. "
        "That is why only 16 of 60 photos get a reliable angle. For a round fruit that fits the hand, any angle works.")
S("stat", 3, "Photo accuracy is not measured", "01_algorithm · scale from one 5 mm rivet", "Said plainly", secs=15,
  number="n/a", under="no accuracy figure for photos", image="step_grasp.jpg",
  reason="No ground truth was recorded. Millimetres come from an assumed scale, not a ruler.",
  notes="So there is no accuracy number for photos. No ground truth was recorded and the scale is assumed. Anything in millimetres is rough.")
S("stat", 3, "Jacquard: 25 of 32 (78%) match a labelled grasp", "presentation/jacquard_offline_summary.md · synthetic scenes", "Offline check · earlier centroid script", secs=20,
  number="78%", under="25 of 32 proposals match any label", image="jac_pass.jpg", caption="a match",
  reason="Against the single nearest label: 16 of 32 (50%). 14 of 48 scenes were rejected as round and 2 split in two. The predicted rectangle copies the label's size, which makes the overlap easier.",
  notes="An offline check on a public synthetic grasp dataset. Twenty-five of thirty-two proposals match some label, sixteen against the nearest label. "
        "Over all 48 scenes it is 25 of 48. The proposal copies the label's size, so treat it as a sanity check.")

# =============================================================== 4 SIMULATION
S("two", 4, "FR3 and a simulated D435i in Isaac Sim", "02_isaac_sim/build_scene.py", "Three depth views merged, table removed, top-down mask", secs=15,
  a="sim_overview_0.jpg", b="sim_overview_2.jpg", cap_a="look from one side", cap_b="look from another",
  notes="Now simulation: an FR3 arm and a simulated depth camera in Isaac Sim. Three views are merged, the table plane removed, and the top-down mask goes to the same core. The camera mount is assumed.")
S("video", 4, "Centerline on a banana: pick and place", EV6 + "sim/out/banana_c_centerline_run_11", "A pass needs grasp, lift, hold and place", secs=30, thread=True,
  name="sim_banana_c_pick_place_view", ratio=R, caption="banana_c, simulated",
  notes="The banana again, in simulation: the arm sees it, picks along the centerline, lifts, holds and places. "
        "Pass means four simulator checks. These pass rules are ours, chosen in our run code; they are not the written requirements R-004 to R-006, which these runs do not test.")
S("bars", 4, "Seven objects: 74%, 83% and 89% pick-and-place", EV6 + "sim/results.csv · same poses", "5 poses × 7 objects per method · no method proven better", secs=30,
  rows=[("centroid  26/35", 26, BASE, "74%"), ("box  29/35", 29, BASE, "83%"), ("centerline  31/35", 31, "ours", "89%")], maximum=35,
  foot="Paired on the same poses: centerline beat centroid on 5 and lost 0 (exact p = 0.06); against box 2 and 0 (p = 0.5). 9 of 70 repeated poses changed result.",
  notes="[PAUSE 6 s. ASK] Thirty-one against twenty-six of thirty-five. Proven? No. Paired on identical poses the centerline wins five and loses none, p of 0.06; against box, p of 0.5. "
        "And nine of seventy repeated poses flipped between batches. So: more passes, not proven better.")
S("bars", 4, "On bananas the centerline helped: 7, 9, 11 of 15", EV6 + "sim/results.csv · banana a, b, c", "Before and after · small samples", secs=30, thread=True,
  rows=[("centroid  7/15", 7, BASE, "47%"), ("box  9/15", 9, BASE, "60%"), ("centerline  11/15", 11, "ours", "73%")], maximum=15,
  foot="Fifteen runs per method (five per banana). Low mainly because of banana_b, which is too wide or slips.",
  notes="On the three bananas, centerline passed 11 of 15, centroid 7. It helped, on fifteen runs each, a small sample. All three numbers are held down by one banana, banana b, which is next.")

# =============================================================== 5 WHY IT FAILS
S("video", 5, "banana_b slips during the lift: 1 pass in 5", EV6 + "sim/out/banana_b_centerline_run_11", "Failure clip", secs=30, thread=True, fail=True,
  name="sim_banana_b_slip_view", ratio=R, caption="centerline on banana_b: fingers close, the banana rises, then drops",
  notes="[PAUSE 6 s. ASK] Watch the lift. Why do you think it drops? Fingers close, the banana rises, then it falls. Four of five centerline runs fail like this. "
        "Hold the thought for the next slide.")
S("bars", 5, "Why: the grasp moves 51 mm along banana_b", "02_isaac_sim/banana_grasp_position.csv", "Inferred cause, not measured", secs=25, thread=True,
  rows=[("banana b (slips)", 51, "fail", "51 mm"), ("banana c (holds)", 6, BASE, "1–6 mm")], maximum=51,
  foot="banana_b is 64–68 mm wide in the middle, over our 60 mm limit, so the point moves. Torque m·g·d ≈ 0.12 × 9.81 × 0.051 = 0.06 N·m. Contact forces were not logged.",
  notes="Banana b is wider than the gripper limit in the middle, so the rule moves the grasp 51 millimetres along the fruit. Its weight then acts off the grasp line, about 0.06 newton-metres. "
        "That is our inference. Contact forces were not logged, so it is not measured.")
S("video", 5, "Hammer with box midpoint: 0 of 5", EV7 + "/out/hammer_box_run_11", "Before · grasp 29 mm from the weight centre", secs=20, fail=True,
  name="sim_hammer_box_slip_view", ratio=R, caption="box: lost at lift or place",
  notes="A different failure: the hammer, grasped at the box midpoint, 29 millimetres from the weight centre. Zero of five. One shape only, so the link to weight is suggestive.")
S("video", 5, "Same hammer, centroid or centerline: 5 of 5", EV7 + "/out/hammer_centerline_run_12", "After · 2 mm from the weight centre", secs=20,
  name="sim_hammer_centerline_success_view", ratio=R, caption="centerline: 2 mm from the weight centre",
  notes="Same hammer, centerline: two millimetres from the weight centre, five of five. The centroid, eleven millimetres, also passed five of five, so centroid did as well here.")
S("two", 5, "Donut and mug: wider than the gripper", EV7, "Reason for 0 of 5 on every method", secs=20, fail=True,
  a="obj_donut.jpg", b="obj_mug.jpg", cap_a="donut · 112–116 mm, limit 60 mm", cap_b="mug · 99–106 mm, limit 60 mm",
  notes="[PAUSE 6 s. ASK] What grasp would work on a mug? Both are wider than the hand: 99 to 116 millimetres against 80, our limit 60. No grasp was attempted. "
        "A rim or handle grasp would work, but our rule only searches for a chord through one centre point.")

# =============================================================== 6 LIMITS
S("img", 6, "The simulated depth camera has no noise", "02_isaac_sim/grasp3d.py", "Real-to-sim gap", secs=12, image="sim_overview_2.jpg",
  notes="Limits. The simulated depth is perfect: no noise, no holes. A real D435i has a few millimetres of error at 0.35 metres and our table threshold is 4. So simulation numbers are not real accuracy.")
S("cards", 6, "Our algorithm has not run on the real FR3", "UNVERIFIED.md", "Where this stops", secs=18,
  items=[("Photos", "offline", "a phone and a laptop", "ours"), ("Simulation", "Isaac Sim", "FR3 and a simulated D435i", "ours"), ("Real arm", "not run", "our algorithm never moved it", "base")],
  notes="Said once, plainly: our algorithm has not run on the real arm. The photos were offline, the arm ran in simulation, and the real-arm videos you saw are a pretrained policy. "
        "The camera mount, scale, mass and friction are assumed.")
S("two", 6, "What worked: one core on photos and in simulation", "01_algorithm · 02_isaac_sim", "What worked", secs=15,
  a="step_grasp.jpg", b="sim_hammer_centerline_success_view.jpg", cap_a="real photo", cap_b="simulation",
  notes="What worked: one function gave a grasp on real photos and in simulation, and the centerline helped on bananas.")
S("many", 6, "What failed: wide and lopsided objects", EV7, "What failed", secs=15, fail=True,
  items=[("obj_donut.jpg", "too wide"), ("obj_mug.jpg", "too wide"), ("obj_banana_b.jpg", "slips")],
  notes="What failed: objects wider than the hand, and objects whose weight is off the grasp line. The method is a shape rule: it does not reason about rims, handles or weight.")
S("stat", 6, "Next: ruler ground truth for the photos", "next step 1", "Turns an unmeasured accuracy into a number", secs=12,
  number="1", under="measure real widths", image="step_grasp.jpg", reason="Compare them with what the camera reports. Then fix the two known failure causes, then calibrate the camera mount and try one real-arm grasp.",
  notes="Next, in order: measure real widths with a ruler, fix banana b and the hammer, and then calibrate the camera mount for one careful real-arm grasp.")

# =============================================================== 7 CLOSE
S("cards", 7, "Three things to remember", "report ECET549_report_latex.pdf", "Close", thread=True,
  items=[("Curved fruit", "8.8 → 0.4 mm", "centroid vs centerline, off the middle, 13 bananas", "ours"),
         ("Simulation", "11 vs 7 of 15", "bananas: centerline vs centroid, small samples", "ours"),
         ("Not shown yet", "real FR3", "photo accuracy is unmeasured", "base")],
  notes="Three things to remember. One: on a curved fruit the average of the pixels is the wrong place, 8.8 millimetres off, against 0.4 for the spine. "
        "Two: in simulation the centerline helped on bananas, 11 of 15 against 7, on small samples. Three: not yet shown on the real arm, and photo accuracy is unmeasured.")
S("end", 7, "Questions", "", "",
  notes="CLOSING (30 s, with the previous slide). So, where should the gripper grasp? Near the middle of the body, not at the average of the pixels. "
        "We measured where each rule lands, not yet on the real arm. Thank you. Questions? The appendix holds the numbers behind every claim.")

# =============================================================== APPENDIX
A = 8
S("thumbs", A, "Ten objects, easy to hard", "ShapeNetSem renders and a modelled block", "Seven main objects plus hammer, donut and mug",
  items=[("obj_banana_a", "banana a"), ("obj_banana_b", "banana b"), ("obj_banana_c", "banana c"), ("obj_carrot", "carrot"), ("obj_bottle_jacquard", "bottle"),
         ("obj_ball_jacquard", "ball"), ("obj_block", "block"), ("obj_hammer", "hammer"), ("obj_donut", "donut"), ("obj_mug", "mug")],
  notes="Appendix. Ten simulated objects: seven main objects plus hammer, donut and mug. Masses and friction are guessed.")
S("video", A, "Block: seen, grasped and lifted from vision", "runs/v12/run_02 · earlier box-midpoint code", "Simulation video", name="sim_B_pca_grasp_lift_view", ratio=R,
  caption="Scene camera and the point cloud", notes="The arm uses only the vision result.")
S("stat", A, "Block: 20 of 20 (100%) grasped, lifted and held", "runs/v12/summary.md · earlier code", "Simulation result · objective O3 partly met", number="100%",
  under="20 of 20 block grasps in sim", image="obj_block.jpg",
  reason="Two earlier batches failed (11/20, 14/20) from motion time and arm reach; fixed, then 20/20 on new seeds. Pass = grasp, lift, hold. The 10% grasp-point clause of objective O3 was not measured, so O3 is partly met.",
  notes="Block 20 of 20 on new seeds, after two failed batches were fixed. The target was 18 of 20 with the grasp point within 10 percent of the object length. The first part passed; the 10 percent clause was not measured, so we say partly met.")
S("table", A, "Object by object (passes of 5)", EV6 + "sim + 7_irregular_shapes/sim", "Highlighted cells are the best in the row",
  data=[["object", "centroid", "box", "centerline"], ["banana a", 3, 4, 5], ["banana b", 0, 0, 1], ["banana c", 4, 5, 5], ["carrot", 5, 5, 5], ["bottle", 4, 5, 5],
        ["ball", 5, 5, 5], ["block", 5, 5, 5], ["hammer", 5, 0, 5], ["donut", 0, 0, 0], ["mug", 0, 0, 0]],
  widths=[.34, .22, .22, .22], row=0.42, size=15, w=9.0, x=2.2,
  best={(1, 3), (3, 2), (3, 3), (4, 1), (4, 2), (4, 3), (5, 2), (5, 3), (6, 1), (6, 2), (6, 3), (7, 1), (7, 2), (7, 3), (8, 1), (8, 3)},
  notes="Per object. Five poses each, so one flip changes a cell by 20 points.")
S("table", A, "Why sim runs failed: seven objects, 19 of 105", EV6 + "sim/results.csv, column 'reason'", "Every failed run, with its cause",
  data=[["object · method", "failed", "logged cause", "why"], ["banana_b · centroid, box", 10, "too wide at the grasp point", "seen 64–68 mm, limit 60 mm"],
        ["banana_b · centerline", 4, "failed at lift", "grasp 51 mm along the banana; weight turns it (inferred)"],
        ["banana_a · centroid, box", 2, "too wide at the grasp point", "seen 61 and 62 mm, limit 60 mm"],
        ["banana_a · centroid", 1, "failed at lift", "grasped at the 60 mm limit, 20 mm off middle; fingers barely touching"],
        ["banana_c · centroid", 1, "failed at place", "lifted and held, then lost while carrying: 14 mm off middle (likely)"],
        ["bottle · centroid", 1, "cloud in 2 pieces", "segmentation split the object, so no grasp was made"]],
  widths=[.21, .07, .23, .49], row=0.56, size=14, notes="Every failed run is counted once.")
S("table", A, "Why sim runs failed: irregular shapes, 35 of 45", EV7 + "/results.csv", "Every failed run, with its cause",
  data=[["object · method", "failed", "logged cause", "why"], ["donut · all three", 15, "too wide", "112–116 mm across, limit 60 mm"],
        ["mug · all three", 12, "too wide", "99–106 mm across, limit 60 mm"], ["mug · all three", 3, "2 pieces in one view", "handle and body seen as two objects"],
        ["hammer · box", 5, "4 at lift, 1 at place", "grasp 29 mm from the weight centre (centroid 11, centerline 2)"]],
  widths=[.21, .07, .23, .49], row=0.6, size=14, notes="Donut and mug are physically too wide.")
S("img", A, "Contact, mass and friction are simplified", "02_isaac_sim", "Real-to-sim gap", image="sim_banana_b_slip_view.jpg",
  notes="Masses 0.05 to 0.20 kg and friction 0.8 and 0.6 are guessed. Marginal grasps such as banana b depend on them. Sensitivity was not run.")
S("img", A, "The camera mount in sim is assumed", "02_isaac_sim/build_scene.py", "Real-to-sim gap", image="sim_overview_0.jpg",
  notes="Mount (0.07, 0, 0.02) metres is assumed. In simulation it causes no error; on a real arm one degree of tilt at 0.35 metres is about 6 millimetres.")
S("table", A, "Two ratio definitions in the code", "curved_axis.py · vision_core.py", "Which one decides what",
  data=[["name", "formula", "decides", "where logged"], ["spread ratio r", "√(λ1/λ2) from PCA", "reliable angle; centerline switch (≥ 1.5)", "photos and curved_axis.py"],
        ["box ratio r′", "length / width of trimmed box", "nothing in the grasp", "simulator log pca_ratio"]],
  widths=[.2, .26, .32, .22], row=0.8, size=16, notes="They agree for a rectangle or ellipse, not for a banana. In simulation the logged ratio is r′ but the switch uses r.")
S("table", A, "Pass rules: ours, not requirements R-004 to R-006", "run_shapes.py · VIVA_answers.md", "Used to score every simulator run",
  data=[["stage", "rule (true simulator state)"], ["grasp", "finger opening after closing > 3 mm"], ["lift", "lowest vertex > 30 mm above the table"],
        ["hold", "2 s later still > 30 mm, dropped ≤ 10 mm"], ["place", "within 50 mm of target, height < 10 mm, at rest"]],
  widths=[.2, .8], row=0.6, size=18,
  notes="Who chose these numbers is not recorded. R-004 (camera position within 10 percent), R-005 (motion time within 10 percent) and R-006 (grasp point within 10 percent of length) are not tested by these runs.")
S("stat", A, "pi0.5 on the real arm: all 41 runs by object (settings differed)", "presentation/rollout_tally.csv", "Pooled over two days · not a fair ranking", number="7 / 41",
  under="17% overall", image="roll_hammer_fail.jpg",
  reason=["banana 6/10, hammer 1/10 (9 Dec, full speed)", "carrot 0/16, block 0/4, bowl 0/1 (7 Dec, slowed, letterboxed)", "Only the 9 Dec pair is a fair comparison."],
  notes="Pooled counts by object. Only banana and hammer share settings.")
S("table", A, "Why 34 pi0.5 runs failed: what the frames show", "presentation/rollout_failures.csv · sampled frames, AI-reviewed", "Observed behaviour, by task; not a cause",
  data=[["what happened", "carrot", "hammer", "banana", "block", "bowl", "total"], ["closed without the object", 16, 3, 3, 1, 1, 24],
        ["never commanded the gripper to close", 0, 6, 1, 0, 0, 7], ["commands logged, joints did not move", 0, 0, 0, 3, 0, 3], ["failures", 16, 9, 4, 4, 1, 34]],
  widths=[.40, .1, .1, .1, .1, .1, .1], row=0.55, size=17,
  notes="What happened is observed. Why the policy did it is not established: the checkpoint and settings are not recorded. No person has verified these labels yet.")
S("table", A, "Three runs: commands logged, joints never moved", "pi05_rollouts · 7 Dec block runs", "System failure, not policy failure (inferred)",
  data=[["run set", "what the log shows", "inference"], ["3 block runs, 7 Dec", "two joints exactly 0, one 0.13 rad; logged velocity integrates to about 2.5 rad", "commands did not reach the arm"]],
  widths=[.22, .46, .32], row=0.9, size=17, notes="These are probably system failures. The control script is not on this laptop.")
S("video", A, "Banana: 6 of 10 on 9 Dec", "pi05_rollouts/20261209_120948_ep0", "A success at recorded speed", name="roll_banana_success", ratio=2.0,
  caption="pick up the banana and place it in the bowl", notes="The same clip as earlier.")
S("video", A, "Carrot: 0 of 16 on 7 Dec, closes in the air", "pi05_rollouts/20261207_193009_ep2 · rollout_failures.csv", "Not comparable with banana (different settings)", fail=True,
  name="roll_carrot_fail_view", ratio=1792 / 504, caption="repeated closes, never on the carrot",
  notes="All 16 closed without the carrot; the carrot did not move in sampled frames. Settings differ from 9 Dec.")
S("video", A, "Hammer: 1 of 10, mostly never closes", "pi05_rollouts/20261209_123759_ep2 · rollout_failures.csv", "6 never closed, 3 closed on the wide head", fail=True,
  name="roll_hammer_fail", ratio=2.0, caption="the arm reaches the hammer and never closes", notes="Same settings as banana on 9 Dec.")
S("many", A, "Four kinds of fruit", EV6 + "photos/results.csv", "Outline and long axis on each",
  items=[("fruit_banana.jpg", "banana · 13"), ("fruit_apple.jpg", "apple · 16"), ("fruit_lemon.jpg", "lemon · 13"), ("fruit_pear.jpg", "pear · 18")], notes="Outline and long axis on each.")
S("many", A, "Why: round fruit have no direction", EV6 + "photos", "Any angle works for a round object that fits the gripper",
  items=[("round_apple.jpg", "apple"), ("round_lemon.jpg", "lemon"), ("round_pear.jpg", "pear")], notes="Eigenvalues nearly equal, so the axis is undefined.")
S("table", A, "Why the 7 Jacquard misses happened", "Jacquard per-scene results (offline_v2)", "Every miss has a measured cause",
  data=[["scenes", "what was measured", "reason"], ["5 (one rack-shaped object)", "angle right (within 3°), point 53–63 px away", "the average of an open frame falls where no grasp is labelled"],
        ["2 (one object)", "point close (12–18 px), angle 70–82° off", "barely elongated (ratio 1.5–1.6), so PCA picks the wrong axis"]],
  widths=[.22, .34, .44], row=0.8, size=15, extra_image="jac_fail.jpg", notes="Five misses are one rack-like object; two are barely elongated.")
S("stat", A, "Then: fix the two known failure causes", "next step 2", "Next", number="2", under="banana_b slip, hammer box", image="obj_banana_b.jpg",
  reason="Limit how far the point may move along an object, weigh toward the centre of mass, then test on new seeds with many more trials.", notes="Next step two.")
S("stat", A, "Then: measured camera mount and a real-arm run", "next step 3", "Next", number="3", under="close the loop on hardware", image="sim_overview_0.jpg",
  reason="One careful grasp with the shared core. Needs time on the shared robot and Aditya's go-ahead.", notes="Next step three.")


# ---- timing: derived from the script itself (2.3 words/s, 6 s per pause, 2 s change-over, 22 s minimum for a clip)
import math as _m
import re as _re
cum = 0
for _s in SLIDES:
    if _s["sec"] < 8:
        _w = len(_re.sub(r"\[[^\]]*\]", "", _s["notes"]).split())
        _t = _m.ceil(_w / 2.3) + 6 * _s["notes"].count("[PAUSE") + 2
        if _s["kind"] == "video":
            _t = max(_t, 22)
        _s["secs"] = _t
        cum += _t
    _s["cum"] = cum
MAIN = [s for s in SLIDES if s["sec"] < 8]
BACK = [s for s in SLIDES if s["sec"] == 8]
TOTAL_S = sum(s["secs"] for s in MAIN)
