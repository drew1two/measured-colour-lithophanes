"""Checks for the raw-photo path (litho/cardread.bayer_to_bands, litho/rawcheck.analyse) on MADE-UP sensor data.

Written 13 Dec 2026 by Claude Fable 5.2. No real raw file exists yet: this shows the arithmetic is right and that
the rehearsal check notices the faults it is there to catch. It says nothing about a real phone.

Run:  python test_rawcheck.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from litho import cardread, rawcheck  # noqa: E402

ok_all = True


def check(name, cond, detail=""):
    global ok_all
    ok_all &= bool(cond)
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f": {detail}" if detail else ""))


rng = np.random.default_rng(7)
H, W = 600, 800                       # half-size picture; the made-up sensor is twice this each way
yy, xx = np.mgrid[0:H, 0:W]
# light per second in three bands: a soft gradient with a brighter middle, like paper on a window
scene = np.stack([0.9 + 0.5 * np.exp(-((xx - 400) ** 2 + (yy - 300) ** 2) / 2e5),
                  1.0 + 0.6 * np.exp(-((xx - 380) ** 2 + (yy - 310) ** 2) / 2e5),
                  0.7 + 0.4 * np.exp(-((xx - 420) ** 2 + (yy - 290) ** 2) / 2e5)], axis=2)
# and a smooth fall from full brightness on the left to 1/300 on the right, like a black-to-white ramp on a screen,
# so that photos 8 times apart always share a part of the scene that is within range in both
scene = scene * (10.0 ** (-2.5 * xx / W))[..., None]
BLACK, WHITE = [64.0, 64.0, 64.0, 64.0], 1023.0
PATTERN, DESC = np.array([[0, 1], [3, 2]]), "RGBG"      # red, green / green, blue


def sensor(scene_rate, t, gain=1.0, stripes=0.0):
    """Made-up sensor counts for shutter time t: linear, with noise, a black level and clipping."""
    sig = scene_rate * t * gain
    if stripes:
        sig = sig * (1 + stripes * np.sin(yy / 9.0))[..., None]
    raw = np.zeros((2 * H, 2 * W))
    for (dy, dx), band in (((0, 0), 0), ((0, 1), 1), ((1, 0), 1), ((1, 1), 2)):
        counts = sig[..., band] * (WHITE - 64) + 64
        raw[dy::2, dx::2] = counts + rng.normal(0, 1.5, counts.shape)
    return np.clip(np.round(raw), 0, WHITE).astype(np.uint16)


def bands(raw):
    return cardread.bayer_to_bands(raw, PATTERN, DESC, BLACK, WHITE)


print("sensor arithmetic")
T = 0.5                                            # shortest shutter: the brightest zone sits at 0.45 to 0.8 of full scale
flat = bands(sensor(np.full_like(scene, 0.4), 1.0))
check("a flat field of 0.4 reads 0.4 in every band", np.abs(np.median(flat.reshape(-1, 3), axis=0) - 0.4).max() < 0.002,
      str(np.round(np.median(flat.reshape(-1, 3), axis=0), 4).tolist()))
img = bands(sensor(scene, 0.3))[:, : W // 8]                     # the brightest strip only, where noise is small
ratio = np.median((img / (scene[:, : W // 8] * 0.3)).reshape(-1, 3), axis=0)
check("bands are in the right order", np.abs(ratio - 1).max() < 0.01, str(np.round(ratio, 4).tolist()))
try:
    cardread.bayer_to_bands(np.zeros((4, 4)), np.array([[0, 1], [2, 3]]), "CMYK", BLACK, WHITE)
    check("an unusual sensor is refused", False)
except ValueError as e:
    check("an unusual sensor is refused", True, str(e))
a = np.arange(24.0).reshape(2, 4, 3)
check("turn codes", cardread.apply_flip(a, 0).shape == (2, 4, 3) and cardread.apply_flip(a, 6).shape == (4, 2, 3)
      and np.array_equal(cardread.apply_flip(a, 6)[0, -1], a[0, 0]) and np.array_equal(cardread.apply_flip(a, 5)[-1, 0], a[0, 0])
      and np.array_equal(cardread.apply_flip(a, 3)[-1, -1], a[0, 0]), "6 puts the top-left pixel top-right, 5 bottom-left, 3 bottom-right")

print("rehearsal check: a well-behaved phone")
good = [(bands(sensor(scene, T * k)), T * k) for k in (1, 8, 64)]
r = rawcheck.analyse(good)
for p in r["pairs"]:
    print("   ", p)
check("three shutter times 8x apart pass", r["verdict"].startswith("PASS") and r["worst_off_by_pct"] < 1.5, r["verdict"])
near = [p for p in r["pairs"] if p["time_ratio"] == 8]
check("both neighbouring pairs could be compared", len(near) == 2 and all("error" not in p for p in near), str([p.get("usable_share") for p in near]))
check("no flicker note", not r["notes"], str(r["shortest_pair_ripple_pct"]))

print("rehearsal check: the faults it is there to catch")
# the brightest frame rescaled the way LibRaw's default does when its peak is 85% of full scale
bad = [good[0], good[1], (good[2][0] / 0.85, good[2][1])]
r = rawcheck.analyse(bad)
check("a rescaled frame fails", r["verdict"].startswith("FAIL"), f"{r['verdict']} (off by {r['worst_off_by_pct']}%)")
# shutter times written wrongly (7x instead of 8x)
r = rawcheck.analyse([(good[0][0], T), (good[1][0], T * 7), (good[2][0], T * 56)])
check("wrong shutter times fail", r["verdict"].startswith("FAIL"), f"off by {r['worst_off_by_pct']}%")
# a flickering light: stripes across the shortest frame
flick = [(bands(sensor(scene, T, stripes=0.15)), T)] + good[1:]
r = rawcheck.analyse(flick)
check("stripes in the shortest photo are noticed", any("flicker" in n for n in r["notes"]), str(r["shortest_pair_ripple_pct"]))
# shutter times too far apart to compare
# an evenly lit sheet: in range in one photo, clipped in the one 8 times longer
even = np.full_like(scene, 0.5)
r = rawcheck.analyse([(bands(sensor(even, 1.0)), 1.0), (bands(sensor(even, 8.0)), 8.0)])
check("photos with nothing in common say so", r["verdict"].startswith("NOT CHECKED") and "error" in r["pairs"][0], r["pairs"][0].get("error", ""))

print("ALL PASS" if ok_all else "SOMETHING FAILED")
sys.exit(0 if ok_all else 1)
