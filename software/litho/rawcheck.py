"""Phone rehearsal: do raw photos from this phone behave the way the card reader needs?

Written 13 Dec 2026 by Claude Fable 5.2 (the judgement session from that day), before any real raw file existed.
Checked on made-up sensor data only (tests/test_rawcheck.py). The first real run is the test of this module too.

The reader assumes three things about a set of photos of one steady scene taken at different shutter times:
  1. the files open and give the shutter time
  2. the numbers are linear: eight times the shutter time gives eight times the signal
  3. the light is steady across the frame while the shutter runs (no bands from a flickering light)
analyse() checks 2 and 3 on frames that are already loaded; details() reads what a raw file says about itself.

The scene needs a smooth run from bright to dim, because two photos can only be compared where both are within
range (2% to 90% of full scale, the limits the reader uses) and the shutter times are 8 times apart. A black-to-white
ramp shown on a laptop screen does it (results/rehearsal/ramp.png, made by tests/make_rehearsal_image.py).
Photos 64 times apart share no usable part by design and are not compared.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from . import cardread

LO, HI = 0.02, 0.90            # the same limits merge_exposures uses for "neither lost in noise nor clipped"


def details(path) -> dict:
    """What a raw file says about itself, and how our numbers compare with LibRaw's two ways of scaling it."""
    import rawpy
    path = Path(path)
    with rawpy.imread(str(path)) as raw:
        d = {"file": path.name, "sensor_px": [int(raw.sizes.width), int(raw.sizes.height)],
             "pattern": "".join(raw.color_desc.decode()[i] for i in np.asarray(raw.raw_pattern).ravel()),
             "black": [float(b) for b in raw.black_level_per_channel], "white": float(raw.white_level),
             "flip": int(raw.sizes.flip), "sensor_max": int(np.asarray(raw.raw_image_visible).max())}
        ours = cardread.bayer_to_bands(raw.raw_image_visible, raw.raw_pattern, raw.color_desc.decode(),
                                       raw.black_level_per_channel, raw.white_level)
        ours = cardread.apply_flip(ours, raw.sizes.flip)
        fixed = cardread.libraw_linear(raw, adjust_maximum_thr=0.0)
        auto = cardread.libraw_linear(raw, adjust_maximum_thr=0.75)
    d["exposure_s"] = cardread._exif_exposure(path)
    d["iso"] = cardread.exif_iso(path)
    if fixed.shape == ours.shape:
        ok = (ours > 0.05).all(axis=2) & (ours < 0.85).all(axis=2)
        if ok.sum() > 1000:
            d["libraw_fixed_over_ours"] = [round(float(np.median(fixed[..., c][ok] / ours[..., c][ok])), 4) for c in range(3)]
            d["libraw_default_over_ours"] = [round(float(np.median(auto[..., c][ok] / ours[..., c][ok])), 4) for c in range(3)]
    else:
        d["shape_mismatch"] = [list(ours.shape), list(fixed.shape)]
    return d


def _bin(img: np.ndarray, n: int = 16) -> np.ndarray:
    h, w = img.shape[0] - img.shape[0] % n, img.shape[1] - img.shape[1] % n
    return img[:h, :w].reshape(h // n, n, w // n, n, -1).mean(axis=(1, 3))


def analyse(frames) -> dict:
    """frames: list of (linear image HxWx3 0-1, shutter seconds). Returns per-frame levels, the linearity of each
    neighbouring pair and a band check on the shortest frame."""
    frames = sorted(frames, key=lambda f: f[1])
    res = {"frames": [], "pairs": [], "notes": []}
    for img, t in frames:
        peak = img.max(axis=2)
        h, w = peak.shape
        mid = img[h // 4: 3 * h // 4, w // 4: 3 * w // 4]
        res["frames"].append({"exposure_s": t, "clipped_share": round(float((peak >= 0.98).mean()), 4),
                              "too_dark_share": round(float((peak <= LO).mean()), 4),
                              "middle_level": [round(float(v), 4) for v in np.median(mid.reshape(-1, 3), axis=0)]})
    pairs = [(frames[i], frames[j]) for i in range(len(frames)) for j in range(i + 1, len(frames))]
    for (a, ta), (b, tb) in pairs:                 # every pair: a scene with bright and dim parts lets each be compared
        if a.shape != b.shape:
            res["pairs"].append({"times": [ta, tb], "error": "the two photos are different sizes"})
            continue
        A, B = _bin(a), _bin(b)
        ok = (A.max(axis=2) > LO) & (A.max(axis=2) < HI) & (B.max(axis=2) > LO) & (B.max(axis=2) < HI)
        pair = {"times": [ta, tb], "time_ratio": round(tb / ta, 3), "usable_share": round(float(ok.mean()), 3)}
        if ok.sum() < 50:
            if tb / ta > 0.9 * HI / LO:            # further apart than the usable range itself: nothing to compare, by design
                continue
            pair["error"] = ("no part of the scene is within range in both photos: the scene needs a smooth run from "
                             "bright to dim (a black-to-white ramp on a screen), or shutter times closer together")
        else:
            ratio_bands = [float(B[..., c][ok].sum() / A[..., c][ok].sum()) for c in range(3)]
            per_block = (B.sum(axis=2)[ok] / A.sum(axis=2)[ok])
            pair["signal_ratio"] = [round(r, 3) for r in ratio_bands]
            pair["off_by_pct"] = [round(100 * (r / (tb / ta) - 1), 2) for r in ratio_bands]
            pair["block_spread_pct"] = round(100 * float(np.percentile(per_block, 84) - np.percentile(per_block, 16)) / 2 / float(np.median(per_block)), 2)
        res["pairs"].append(pair)
    # bands: a flickering light under a rolling shutter gives stripes across the picture in one direction.
    # Looked for in the ratio of the two shortest photos, so the scene itself cancels out.
    ripple = {}
    if len(frames) >= 2 and frames[0][0].shape == frames[1][0].shape:
        A, B = _bin(frames[0][0]).sum(axis=2), _bin(frames[1][0]).sum(axis=2)
        pa, pb = _bin(frames[0][0]).max(axis=2), _bin(frames[1][0]).max(axis=2)
        ok = (pa > LO) & (pa < HI) & (pb > LO) & (pb < HI)
        ratio = np.where(ok, B / np.maximum(A, 1e-12), np.nan)
        if ok.sum() >= 50:
            ratio = ratio / np.nanmedian(ratio)
            for name, axis in (("rows", 1), ("columns", 0)):
                enough = ok.sum(axis=axis) >= 4
                if enough.sum() >= 8:
                    lines = ratio[enough] if axis == 1 else ratio[:, enough].T
                    prof = np.array([np.nanmedian(line) for line in lines])
                    ripple[name] = round(100 * float(np.percentile(prof, 98) - np.percentile(prof, 2)), 2)
    res["shortest_pair_ripple_pct"] = ripple
    worst = max((abs(v) for p in res["pairs"] for v in p.get("off_by_pct", [])), default=None)
    res["worst_off_by_pct"] = worst
    if worst is None:
        res["verdict"] = "NOT CHECKED: no pair of photos could be compared"
    elif worst <= 3:
        res["verdict"] = "PASS: signal follows shutter time within 3%"
    elif worst <= 6:
        res["verdict"] = "DOUBTFUL: signal is off shutter time by 3 to 6%"
    else:
        res["verdict"] = "FAIL: signal does not follow shutter time (off by more than 6%)"
    if len(ripple) == 2:
        big, small = max(ripple.values()), min(ripple.values())
        if big > 4 and big > 2.5 * small:
            res["notes"].append(f"stripes across the picture ({max(ripple, key=ripple.get)}: {big}% against {small}% the other way) between the "
                                "two shortest photos: the light may be flickering; try longer shutter times or another light")
    else:
        res["notes"].append("stripes could not be checked: the two shortest photos share too little of the scene")
    return res
