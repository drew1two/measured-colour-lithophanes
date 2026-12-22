"""Make the picture for the phone rehearsal: a smooth grey ramp to show full-screen on the laptop.

Written 13 Dec 2026 by Claude Fable 5.2. The rehearsal photographs this ramp in raw at three shutter times and
runs `python -m litho.measure check-raw` on the files (see litho/rawcheck.py for why the scene must run smoothly
from bright to dim). Screen values 255 down to 16 give roughly a 400-to-1 range of light on an ordinary screen
(assuming a gamma near 2.2; the real range is whatever the screen does, and the check does not depend on it).

Run:  python make_rehearsal_image.py
"""
from pathlib import Path

import numpy as np
from PIL import Image

W, H = 1920, 1080
out = Path(__file__).resolve().parents[2] / "results" / "rehearsal"
out.mkdir(parents=True, exist_ok=True)
x = np.linspace(0, 1, W)
ramp = 255 - (255 - 16) * x                      # white on the left, near black on the right
img = np.repeat(np.round(ramp).astype(np.uint8)[None, :], H, axis=0)
img = np.stack([img] * 3, axis=2)
# a reversed ramp in the bottom fifth, so a photo shows at a glance which way round it is and both ends sit on both sides
img[int(H * 0.8):] = img[int(H * 0.8):, ::-1]
img[int(H * 0.8) - 3: int(H * 0.8) + 3] = 0
Image.fromarray(img).save(out / "ramp.png")
print("wrote", out / "ramp.png", img.shape[1], "x", img.shape[0])
