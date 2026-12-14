# Real-arm policy rollouts (context only)

This is not part of the grasp-selection comparison, and nothing here was trained for this project.

| Task object | Successes |
|---|---|
| Banana (to bowl or plate) | 6 / 10 |
| Hammer (to plate or bowl) | 1 / 10 |
| Block to blue bowl | 0 / 4 |
| Carrot | 0 / 16 |
| Bowl | 0 / 1 |
| **Total** | **7 / 41** |

- The policy is recorded as pi0.5 (from folder names). **Checkpoint: unrecorded. Training: unrecorded.**
- The arm computer runs Polymetis. The rollout, server and teleoperation scripts are external and are not copied here.
- The files flag 8 successes; one (`20261207_183233_ep0`) is wrong because the joints never moved.
- 7 Dec: 0 of 21. 9 Dec: 7 of 20. Framing, objects and tasks differ between the days, so this is not an improvement.
- Successes were checked from saved frames by an AI assistant and have not been confirmed by a person.

`rollout_tally.csv` has one row per rollout. `smooth_video.py` turns a rollout `.npz` into a cross-faded or
interpolated video; frames between the saved ones are synthesised.

![banana to bowl](media/pi05_banana_to_bowl.gif)

![outcomes of the 41 rollouts](media/rollout_outcomes.png)
