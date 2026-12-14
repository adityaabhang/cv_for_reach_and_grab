"""60 fps version of a rollout .npz (external | wrist side by side). Never overwrites.

The camera frames are ~1.9 per second, so almost every output frame is synthesized:
  blend  = cross-fade between two real frames (ghosting, but nothing is invented)
  motion = motion-compensated interpolation (moves pixels; can warp the arm and objects)

Usage: python3 smooth_video.py OUT_DIR {blend|motion} FILE.npz [FILE.npz ...]
"""
import subprocess
import sys
from pathlib import Path

import numpy as np

SRC_FPS = "15/8"  # one frame per policy call: 15 Hz control, horizon 8
FILTERS = {
    "blend": "minterpolate=fps=60:mi_mode=blend",
    "motion": "minterpolate=fps=60:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1",
}

out_dir, mode = Path(sys.argv[1]), sys.argv[2]
out_dir.mkdir(exist_ok=True)
for name in sys.argv[3:]:
    d = np.load(name)  # only the image arrays are read, so no pickle
    frames = np.concatenate([d["ext"], d["wrist"]], axis=2)
    _, h, w, _ = frames.shape
    out = out_dir / f"{Path(name).stem}_60fps_{mode}.mp4"
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-n", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{w}x{h}", "-r", SRC_FPS, "-i", "-",
         "-vf", f"{FILTERS[mode]},scale={w * 2}:{h * 2}:flags=lanczos",
         "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", str(out)],
        input=frames.tobytes(), check=True)
    print(out, flush=True)
