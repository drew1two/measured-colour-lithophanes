"""Reading swatch cards from hand-held phone photos: every photo is located and read on its own.

Written 20 Dec 2026 by Claude Fable 5.2, the day the author said he could only hold the phone over the light box
by hand ("This is as good as it gets, I have to manually hold the phone above the box"). The method until
then (cardread.read_card) wanted a fixed phone: three shutter times merged pixel by pixel, and a photo of
the bare backlight read at the card's own place in the picture. Neither survives a phone that moves.

What this does instead, with ONE camera setting for every photo:
  1. Each card photo: find the four open cells, work out where every cell is, and take the mean light in
     the middle of each cell (trimmed mean, not the median: at one shutter time a dark cell is only a few
     sensor steps above black, and a median of whole steps is too coarse).
  2. Stray light and any error in the black level are taken from the mask band beside the card, in sensor
     units, BEFORE the lens-shading correction. Light that strays inside the lens lands on the sensor, so
     that is where it has to be taken off.
  3. The phone's own lens-shading map (cardread.load_raw) is applied. Hand-held, the card sits at a
     different place in every photo, and this lens passes over four times less light at the corners.
  4. The shape of the backlight (brighter in the middle) comes from photos of the bare window: the card
     lifted out, the mask pieces left where they are. The lit window is found as a bright four-sided area
     and taken to be where the card was.
  5. How bright the light is, and any tilt left over, comes from the card photo's own four open cells:
     a plane in log light through (open cell / window shape). So the card and window photos need not match
     in brightness, and light the card throws back into the box is allowed for at its corners.
  6. Several photos of one card are averaged cell by cell; the spread between them is reported.

Checked on computer-generated photos only (tests/test_handheld.py) when written. A lens-shading map that is
off by a few percent, the card's own effect on the backlight away from the open cells, and stray light that
is stronger in the middle of the card than at the mask are not corrected; see the test for their size.
"""
from __future__ import annotations

import math

import numpy as np
from scipy import ndimage

from . import cardread, cards

DIFFUSER = (157.2, 121.2)        # mm: the light box's diffuser plate (reader/lightbox.py), for a window photo with no mask
TRIM = 0.1


def tmean(vals: np.ndarray, trim: float = TRIM):
    """Mean of the middle (1 - 2 x trim) of the values in each column, and their spread (as a standard deviation)."""
    s = np.sort(vals, axis=0)
    k = int(len(s) * trim)
    mid = s[k:len(s) - k] if len(s) > 2 * k + 2 else s
    return mid.mean(axis=0), mid.std(axis=0) * 1.51


def _at(img: np.ndarray, px: np.ndarray) -> np.ndarray:
    return np.stack([ndimage.map_coordinates(img[..., ch], [px[:, 1], px[:, 0]], order=1, mode="nearest")
                     for ch in range(img.shape[2])], axis=1)


def _inside(px: np.ndarray, shape) -> np.ndarray:
    return (px[:, 0] >= 0) & (px[:, 0] <= shape[1] - 1) & (px[:, 1] >= 0) & (px[:, 1] <= shape[0] - 1)


def cell_points(cell, frac: float = 0.5, n: int = 31) -> np.ndarray:
    """An n x n grid of points over the middle `frac` of a cell, in view millimetres."""
    g = (np.arange(n) + 0.5) / n - 0.5
    du, dv = np.meshgrid(g * cards.CELL * frac, g * cards.CELL * frac)
    u0, v0 = cards.cell_origin_view(cell)
    pts = np.c_[(u0 + cards.CELL / 2 + du).ravel(), (v0 + cards.CELL / 2 + dv).ravel()]
    if cell.black and cell.black["pattern"] == "half":            # read the dark half only
        pts[:, 0 if cell.black["arg"] == "v" else 1] += cards.CELL / 4
        pts = pts[::2]
    return pts


def band(lin: np.ndarray, h: np.ndarray, size, ring=(5.0, 8.0), step: float = 0.5) -> dict:
    """Trimmed-mean light in a band `ring` mm outside each edge of a w x h mm rectangle (the middle 80% of
    the edge): {side: (rgb or None, points used)}. In whatever units `lin` is in."""
    w, hgt = size
    ds = np.arange(ring[0], ring[1] + 0.01, step)
    xs, ys = np.arange(0.1 * w, 0.9 * w + 0.01, step), np.arange(0.1 * hgt, 0.9 * hgt + 0.01, step)
    sides = {"top": [np.c_[xs, np.full_like(xs, -d)] for d in ds],
             "bottom": [np.c_[xs, np.full_like(xs, hgt + d)] for d in ds],
             "left": [np.c_[np.full_like(ys, -d), ys] for d in ds],
             "right": [np.c_[np.full_like(ys, w + d), ys] for d in ds]}
    out = {}
    for name, pts in sides.items():
        px = cardread.apply_h(h, np.vstack(pts))
        ok = _inside(px, lin.shape)
        if ok.sum() < 0.8 * len(px):
            out[name] = (None, int(ok.sum()))
            continue
        out[name] = (tmean(_at(lin, px[ok]))[0], int(ok.sum()))
    return out


def zero_from_band(bd: dict, open_level: np.ndarray):
    """The stray-light level from the mask band: (rgb in the band's units, basis text, {side: share of the
    open level}). A side showing light (a mask piece out of place, or no mask) is left out."""
    frac = {k: (None if v[0] is None else (v[0] / open_level)) for k, v in bd.items()}
    have = {k: v for k, v in frac.items() if v is not None}
    shares = {k: (None if v is None else v.tolist()) for k, v in frac.items()}
    if not have:
        return np.zeros(3), "taken as 0: no mask band inside the photo", shares
    lowest = min(v.mean() for v in have.values())
    kept = [k for k, v in have.items() if v.mean() <= max(3 * lowest, 0.005) and v.mean() < cardread.BAND_MAX]
    if not kept:
        return np.zeros(3), "taken as 0: the band outside the card is lit on every side (no mask?)", shares
    z = np.median(np.array([bd[k][0] for k in kept]), axis=0)
    return z, "the mask band outside the card (sides used: " + ", ".join(kept) + ")", shares


def _edge_width(img: np.ndarray, h: np.ndarray, card: dict) -> float | None:
    """How blurred the photo is: the distance in mm over which the light falls from 90% to 10% at the outer
    edge of each open cell (towards the card's frame). Median of the open cells; about 0.2 when sharp."""
    widths = []
    for name in card["locators"]:
        r, c = "ABCDEFGHIJ".index(name[0]), int(name[1:]) - 1
        u0, v0 = cards.cell_origin_view((r, c))
        sx = cards.size(card["ncols"], card["nrows"])[0]
        out = -1.0 if (u0 + cards.CELL / 2) < sx / 2 else 1.0     # towards the nearer side of the card
        edge = u0 if out < 0 else u0 + cards.CELL
        d = np.arange(-3.5, 3.01, 0.05)                           # mm from the cell's edge, outwards positive
        prof = np.zeros(len(d))
        for dv in np.linspace(-1.5, 1.5, 7):
            pts = np.c_[edge + out * d, np.full_like(d, v0 + cards.CELL / 2 + dv)]
            prof += _at(img[..., 1:2], cardread.apply_h(h, pts))[:, 0]
        hi, lo = prof[d < -2.0].mean(), prof[d > 1.5].min()
        if hi - lo <= 0:
            continue
        rel = (prof - lo) / (hi - lo)
        below90, below10 = np.nonzero(rel < 0.9)[0], np.nonzero(rel < 0.1)[0]
        if len(below90) and len(below10):
            widths.append(float(d[below10[0]] - d[below90[0]]))
    return float(np.median(widths)) if widths else None


def locate(look: np.ndarray, card: dict, corners=None):
    """Where the card is in a photo: (view-mm -> pixel matrix, mirrored). The four open cells give several
    possible answers (the card either way up); the one kept is the one whose cells are evenest inside,
    because a wrong answer puts the sampling squares across cell walls."""
    pts = np.asarray(corners, dtype=np.float64) if corners is not None else cardread.find_locators(look)
    cands = [c for c in cardread.pose_candidates(pts, card) if c[0] < 1.0][:4]
    if not cands:
        raise RuntimeError("the four bright areas found do not match the card's open cells")
    best = None
    for cost, h, mirrored in cands:
        rough = []
        for cell in card["cells"]:
            v = _at(look[..., 1:2], cardread.apply_h(h, cell_points(cell, 0.5, 7)))[:, 0]
            rough.append((np.percentile(v, 90) - np.percentile(v, 10), v.mean()))
        rough = np.array(rough)
        score = float(rough[:, 0].mean() / max(rough[:, 1].max(), 1e-12))
        if best is None or score < best[0]:
            best = (score, h, mirrored)
    return best[1], best[2]


def read_photo(photo: dict, card: dict, corners=None, frac: float = 0.5) -> dict:
    """One photo of the card (from cardread.load_raw), read on its own. Returns the cell values after the
    zero level and the lens shading, and what was seen along the way."""
    lin, gain = photo["lin"], photo["gain"]
    look = lin * gain                                             # for finding things only
    h, mirrored = locate(look, card, corners)
    size = cards.size(card["ncols"], card["nrows"])
    q = cardread.apply_h(h, np.array([(0, 0), (size[0], 0), (size[0], size[1]), (0, size[1])], dtype=np.float64))
    e = [float(np.linalg.norm(q[(i + 1) % 4] - q[i])) for i in range(4)]           # top, right, bottom, left
    ppm = math.sqrt(0.5 * abs(float(np.dot(q[:, 0], np.roll(q[:, 1], -1)) - np.dot(q[:, 1], np.roll(q[:, 0], -1)))) / (size[0] * size[1]))
    n = int(np.clip(cards.CELL * frac * ppm, 9, 41))
    names = [c.name for c in card["cells"]]
    raw, spread, g, peak = [], [], [], []
    for cell in card["cells"]:
        px = cardread.apply_h(h, cell_points(cell, frac, n))
        v = _at(lin, px)
        m, sd = tmean(v)
        raw.append(m); spread.append(sd); g.append(_at(gain, px).mean(axis=0)); peak.append(float(np.percentile(v, 99)))
    raw, spread, g = np.array(raw), np.array(spread), np.array(g)
    holes = [i for i, c in enumerate(card["cells"]) if not c.stack]
    open_lin = raw[holes].mean(axis=0)
    z, basis, shares = zero_from_band(band(lin, h, size), open_lin)
    far = {k: (None if v[0] is None else (v[0] / open_lin).tolist()) for k, v in band(lin, h, size, ring=(10.0, 13.0)).items()}
    val = (raw - z) * g
    u_dir, v_dir = q[1] - q[0], q[3] - q[0]
    notes = []
    if not mirrored:                                              # the rule since 20 Dec is flat side down, so that way round is not worth a line
        notes.append("the card's flat (bed) side faces the camera; the rule is flat side down. Read as it lies")
    clipped = [names[i] for i, pk in enumerate(peak) if pk >= 0.97]       # the middle of the picture clips first: the lens is brightest there
    if clipped:
        notes.append(f"{len(clipped)} cell(s) are at the sensor's limit ({', '.join(clipped[:6])}): this photo is over-exposed, use a shorter shutter time")
    if not _inside(q, lin.shape).all():
        notes.append("part of the card is outside the photo")
    tilt = max(abs(math.log(e[0] / e[2])), abs(math.log(e[1] / e[3])))
    if tilt > 0.12:
        notes.append(f"the phone was tilted (opposite edges of the card differ by {math.expm1(tilt):.0%} in the photo)")
    blur = _edge_width(look, h, card)
    if blur is not None and blur > 1.2:
        notes.append(f"the photo is blurred (cell edges spread over {blur:.1f} mm); cells read from their middle 4.5 mm may pick up their neighbours")
    return {"names": names, "val": val, "raw": raw, "gain": g, "spread": spread * g, "zero_lin": z, "zero_basis": basis,
            "band_share": shares, "band_far_share": far, "holes": holes, "open_lin": open_lin.tolist(), "open_peak": max(peak), "clipped": clipped,
            "pose": h, "u_dir": (u_dir / np.linalg.norm(u_dir)).tolist(), "v_dir": (v_dir / np.linalg.norm(v_dir)).tolist(),
            "mirrored": mirrored, "px_per_mm": ppm, "blur_mm": blur,
            "gain_range": [float(g.min()), float(g.max())], "notes": notes}


def window_field(photo: dict, size, window: str = "auto", step: float = 1.0, margin: float = 0.0) -> dict:
    """A photo of the bare lit window (print lifted out, mask pieces left where they are) -> the shape of the
    backlight on a grid over where the print was, in view millimetres. size: the print's (width, height) in
    mm. window: "card" (the lit area is the hole the print left), "diffuser" (no mask: the lit area is the
    whole diffuser plate, the print taken to have been in its middle), or "auto" (whichever the lit area's
    proportions are nearer). margin: how far the lit hole reaches beyond `size` on every side, in the same
    units (a framed proof print: its rim and the play round it lie outside the picture)."""
    from . import proof
    lin, gain = photo["lin"], photo["gain"]
    look = lin * gain
    quad = proof.find_panel(look)                                 # clockwise on screen
    e = [float(np.linalg.norm(quad[(i + 1) % 4] - quad[i])) for i in range(4)]
    long_first = (e[0] + e[2]) >= (e[1] + e[3])
    aspect = max(e[0] + e[2], e[1] + e[3]) / min(e[0] + e[2], e[1] + e[3])
    sx, sy = size
    turn = sx < sy                                                # a print taller than it is wide: its long side is v
    if turn:
        sx, sy = sy, sx
    if window == "auto":
        window = "card" if abs(math.log(aspect / (sx / sy))) <= abs(math.log(aspect / (DIFFUSER[0] / DIFFUSER[1]))) else "diffuser"
    w, hgt = (sx + 2 * margin, sy + 2 * margin) if window == "card" else DIFFUSER
    off = (margin, margin) if window == "card" else ((w - sx) / 2, (hgt - sy) / 2)
    src = np.array([(0, 0), (w, 0), (w, hgt), (0, hgt)], dtype=np.float64)
    h = cardread.homography(src, quad if long_first else np.roll(quad, -1, axis=0))      # the long side runs along u
    notes = []
    if abs(math.log(aspect / (w / hgt))) > 0.06:
        notes.append(f"the lit window is {aspect:.2f} times as long as it is wide in the photo; "
                     f"{'the print' if window == 'card' else 'the diffuser'} is {w / hgt:.2f}. Mask pieces moved, or a tilted phone")
    us, vs = np.arange(0, sx + 0.01, step), np.arange(0, sy + 0.01, step)
    uu, vv = np.meshgrid(us, vs)
    px = cardread.apply_h(h, np.c_[uu.ravel() + off[0], vv.ravel() + off[1]])
    raw, g = _at(lin, px), _at(gain, px)
    level = raw.mean(axis=0)
    if window == "card":
        z, basis, shares = zero_from_band(band(lin, h, (w, hgt)), level)
    else:
        z, basis, shares = np.zeros(3), "taken as 0 (no mask in a whole-diffuser photo)", {}
    grid = ((raw - z) * g).reshape(len(vs), len(us), 3)
    sig = 3.0 / step                                              # smooth over about 3 mm: noise and dust, not the shape
    grid = np.stack([ndimage.gaussian_filter(grid[..., ch], sig, mode="nearest") for ch in range(3)], axis=2)
    if turn:                                                      # back to the print's own axes: u was its v
        grid = np.transpose(grid, (1, 0, 2))
    mean = grid.mean(axis=(0, 1))
    per_unit = (mean / (photo["exposure"] * photo["iso"])) if photo.get("exposure") and photo.get("iso") else None
    u_dir = cardread.apply_h(h, np.array([(w, hgt / 2)]))[0] - cardread.apply_h(h, np.array([(0, hgt / 2)]))[0]
    v_dir = cardread.apply_h(h, np.array([(w / 2, hgt)]))[0] - cardread.apply_h(h, np.array([(w / 2, 0)]))[0]
    if turn:
        u_dir, v_dir = v_dir, u_dir
    if float(raw.max()) >= 0.97:
        notes.append("the bare window is at the sensor's limit: over-exposed, use a shorter shutter time")
    return {"grid": grid / mean, "step": step, "u_dir": (u_dir / np.linalg.norm(u_dir)).tolist(),
            "v_dir": (v_dir / np.linalg.norm(v_dir)).tolist(), "window": window,
            "per_unit": None if per_unit is None else per_unit.tolist(),      # mean light of the window per second and ISO unit
            "aspect": aspect, "level_lin": level.tolist(), "peak_lin": float(raw.max()),
            "zero_basis": basis, "band_share": shares, "uneven": [float(grid[..., 1].min() / grid[..., 1].max())],
            "notes": notes}


def field_at(field: dict, pts_mm: np.ndarray, flip_u: bool, flip_v: bool) -> np.ndarray:
    """The window's light at points given in the card's view millimetres. flip_u / flip_v: the card's u / v
    axis runs the other way from the window's in the photos (both for a half turn, one for a card lying
    top side up)."""
    g = field["grid"][::-1] if flip_v else field["grid"]
    g = g[:, ::-1] if flip_u else g
    x, y = pts_mm[:, 0] / field["step"], pts_mm[:, 1] / field["step"]
    return np.stack([ndimage.map_coordinates(g[..., ch], [y, x], order=1, mode="nearest") for ch in range(3)], axis=1)


def field_on_print(field: dict, pts_mm: np.ndarray, u_dir, v_dir) -> np.ndarray:
    """The window's light at points given in a print's own millimetres, the print's u and v axes pointing along
    u_dir and v_dir in its photo. The window's grid is laid along the directions its own axes had in ITS photo,
    so this holds only if the phone was held the same way round over the box for both (within a quarter turn).
    A square window has no long side to tell its axes apart, so its grid may lie a quarter turn from the
    print's: the directions say which (added 21 Dec 2026; before that a square window was matched by the
    signs alone and could come out turned)."""
    g = field["grid"]
    wu, wv = np.asarray(field["u_dir"], dtype=np.float64), np.asarray(field["v_dir"], dtype=np.float64)
    u_dir, v_dir = np.asarray(u_dir, dtype=np.float64), np.asarray(v_dir, dtype=np.float64)
    if g.shape[0] == g.shape[1] and abs(float(wu @ v_dir)) > abs(float(wu @ u_dir)):
        turned = {"grid": np.transpose(g, (1, 0, 2)), "step": field["step"]}      # rows now run along the window's u, the print's v
        return field_at(turned, pts_mm, float(wv @ u_dir) < 0, float(wu @ v_dir) < 0)
    return field_at(field, pts_mm, float(wu @ u_dir) < 0, float(wv @ v_dir) < 0)


def _plane(uv: np.ndarray, logratio: np.ndarray, alluv: np.ndarray, how: str):
    """Fit log(open cell / shape) over the open cells: one level ("scale") or a tilted plane ("plane").
    Returns (the fit at every cell, the open cells' leftover differences from the fit)."""
    if how == "scale" or len(uv) < 4:
        lvl = np.median(logratio, axis=0)
        return np.repeat(lvl[None], len(alluv), axis=0), logratio - lvl
    a = np.c_[np.ones(len(uv)), uv]
    coef, *_ = np.linalg.lstsq(a, logratio, rcond=None)
    return np.c_[np.ones(len(alluv)), alluv] @ coef, logratio - a @ coef


def reduce_photo(rp: dict, card: dict, fields: list | None, ref: str = "plane") -> dict:
    """Cell values of one photo -> the share of the backlight each cell lets through."""
    cells = card["cells"]
    centre = np.array([cards.cell_origin_view(c) for c in cells]) + cards.CELL / 2
    holes = rp["holes"]
    notes = list(rp["notes"])
    if fields:
        shapes, turned = [], []
        for f in fields:                                          # each window photo, turned to face the way the card does
            fu = float(np.dot(f["u_dir"], rp["u_dir"])) < 0
            fv = float(np.dot(f["v_dir"], rp["v_dir"])) < 0
            both = [field_at(f, centre, a, b) for a, b in ((fu, fv), (not fu, not fv))]     # as matched, and half a turn on
            spread = [float(np.ptp(np.log(np.maximum(rp["val"][holes] / b[holes], 1e-12)).mean(axis=1))) for b in both]
            shapes.append(both[0]); turned.append((fu and fv, spread))
        shape = np.mean(shapes, axis=0)
        basis = f"shape from {len(fields)} photo(s) of the bare window, level and tilt from this photo's open cells"
        if all(sp[1] < 0.5 * sp[0] and sp[0] - sp[1] > 0.02 for _, sp in turned):
            notes.append("the open cells fit the window's light better with the window turned half a turn: "
                         "was the phone or the card turned round between the photos?")
    else:
        shape, turned = np.ones((len(cells), 3)), []
        basis = "the open cells only (no photo of the bare window): the backlight's shape is NOT corrected"
    logratio = np.log(np.maximum(rp["val"][holes] / shape[holes], 1e-12))
    fit, resid = _plane(centre[holes], logratio, centre, ref)
    open_ = shape * np.exp(fit)
    t = rp["val"] / np.maximum(open_, 1e-12)
    span = float(np.ptp(fit.mean(axis=1)))
    level_only = float(np.ptp(logratio.mean(axis=1)))
    if level_only > 0.08:
        notes.append(f"the open cells differ by {math.expm1(level_only):.0%} against the window's light before the tilt is allowed for")
    raw_frac = rp["raw"] / np.maximum(rp["raw"][holes].mean(axis=0), 1e-12)
    return {"T": t, "noise": rp["spread"] / np.maximum(open_, 1e-12), "open_basis": basis,
            "open_check": {rp["names"][i]: t[i].tolist() for i in holes},
            "open_spread_level_only": level_only, "tilt_span": span, "open_resid": float(np.abs(resid).max()),
            "window_turned": [(bool(f), [round(x, 4) for x in sp]) for f, sp in turned],
            "zero_level": (rp["zero_lin"] / np.maximum(np.array(rp["open_lin"]), 1e-12)).tolist(),
            "zero_basis": rp["zero_basis"], "surround": rp["band_share"], "surround_far": rp["band_far_share"],
            "darkest_raw": [(rp["names"][i], raw_frac[i].tolist()) for i in np.argsort(raw_frac.mean(axis=1))[:3]],
            "notes": notes}


def read_card(photos: list, card: dict, flats: list | None = None, ref: str = "plane", window: str = "auto",
              corners=None) -> dict:
    """photos / flats: lists of cardread.load_raw results, card photos and bare-window photos, hand-held,
    all at one camera setting. Returns a results dict that cardread.write_csv takes, with a "photos" list
    of what each photo gave and "between_photos", the spread of the cells between photos."""
    fields, field_notes = [], []
    for i, f in enumerate(flats or []):
        try:
            fields.append(window_field(f, cards.size(card["ncols"], card["nrows"]), window))
            field_notes += [f"window photo {i + 1}: {n}" for n in fields[-1]["notes"]]
        except RuntimeError as err:
            field_notes.append(f"window photo {i + 1} not used: {err}")
    each = []
    for i, ph in enumerate(photos):
        rp = read_photo(ph, card, corners=corners if i == 0 else None)
        red = reduce_photo(rp, card, fields)
        red.update({"px_per_mm": rp["px_per_mm"], "blur_mm": rp["blur_mm"], "open_lin": rp["open_lin"],
                    "open_peak": rp["open_peak"], "clipped": rp["clipped"], "gain_range": rp["gain_range"],
                    "mirrored": rp["mirrored"],
                    "pose": rp["pose"].tolist()})
        each.append(red)
    names = [c.name for c in card["cells"]]
    stack = np.array([r["T"] for r in each])
    t = stack.mean(axis=0)
    noise = np.sqrt((np.array([r["noise"] for r in each]) ** 2).mean(axis=0) / len(each))
    res = {"T": {n: t[i].tolist() for i, n in enumerate(names)},
           "noise": {n: noise[i].tolist() for i, n in enumerate(names)},
           "open_check": {n: np.mean([r["open_check"][n] for r in each], axis=0).tolist() for n in each[0]["open_check"]},
           "zero_level": np.mean([r["zero_level"] for r in each], axis=0).tolist(),
           "zero_basis": "; ".join(sorted({r["zero_basis"] for r in each})) + " (taken off in sensor units, before the lens-shading map)",
           "surround": each[0]["surround"], "darkest_raw": each[0]["darkest_raw"],
           "open_basis": f"hand-held, {len(each)} photo(s) read one by one; " + each[0]["open_basis"],
           "pose": each[0]["pose"], "photos": each, "windows": fields, "notes": field_notes}
    if len(each) > 1:
        rel = np.abs(stack - t) / np.maximum(t, 1e-4)
        res["between_photos"] = {"median": float(np.median(rel)), "p95": float(np.percentile(rel, 95)), "max": float(rel.max())}
    return res


def read_proof(photos: list, layout: dict, flats: list | None = None, window: str = "auto", frac: float = 0.5,
               corners=None, picture_mm: float | None = None, frame_mm: float = 0.0, gap_mm: float = 0.4) -> dict:
    """A proof print (see proof.py) from hand-held photos at one camera setting. photos / flats: lists of
    cardread.load_raw results: the lit print, flat side down in the mask lid's window, and the empty lit hole it left.
    A proof has no open cells, so the light's level comes from the window photos: they must be taken at the
    same shutter time and ISO as the print (the files' own figures are used to scale them if they differ).
    The extra light a print throws back into the box is NOT allowed for, so every patch reads a little high
    by the same factor; colours against the print's own white, and contrast, are not affected.
    picture_mm, frame_mm, gap_mm: for a print with a solid rim round the picture, lying in the mask lid's
    window: the picture's real width, the rim's width and the play between rim and lid (proofs B and C:
    96, 1.5, 0.4). The bright outline found is then either the picture or the whole lit hole, depending on
    how bright the rim is; the reader looks just outside the outline to tell which, and says so.
    Returns what proof.read_proof returns, with a "photos" list."""
    from . import proof
    size = layout["panel_mm"]
    unit = size[0] / picture_mm if picture_mm else 1.0           # layout units to a real millimetre
    rim = frame_mm * unit if picture_mm else 0.0
    hole = (frame_mm + gap_mm) * unit if picture_mm and frame_mm > 0 else 0.0
    patches = layout["patches"]
    target_l = np.array([p["lab"][0] for p in patches])
    is_white = np.array([p["name"].startswith("white") for p in patches])
    centres = np.array([((p["rect_mm"][0] + p["rect_mm"][2]) / 2, (p["rect_mm"][1] + p["rect_mm"][3]) / 2) for p in patches])
    fields, notes = [], []
    for i, f in enumerate(flats or []):
        try:
            fields.append(window_field(f, size, window, margin=hole))
            notes += [f"window photo {i + 1}: {n}" for n in fields[-1]["notes"]]
        except RuntimeError as err:
            notes.append(f"window photo {i + 1} not used: {err}")
    levels = [f["per_unit"] for f in fields if f["per_unit"] is not None]
    if len(levels) > 1 and float(np.ptp(np.log(np.array(levels)[:, 1]))) > 0.03:
        notes.append(f"the window photos differ in level by {math.expm1(float(np.ptp(np.log(np.array(levels)[:, 1])))):.1%}: "
                     "the light or the camera setting changed between them")
    src = np.array([(0, 0), (size[0], 0), (size[0], size[1]), (0, size[1])], dtype=np.float64)
    each = []
    for k, ph in enumerate(photos):
        lin, gain = ph["lin"], ph["gain"]
        look = lin * gain
        if corners is not None and k == 0:
            h, rot, mirrored, score = cardread.homography(src, np.asarray(corners, dtype=np.float64)), 0, False, None
            outline = "corners given by hand"
        else:
            quad = proof.find_panel(look)
            ppm0 = math.sqrt(proof._poly_area(quad) / (size[0] * size[1]))
            inset, outline = 0.0, "found automatically"
            if rim > 0:                                           # is the outline the picture, or the whole lit hole?
                h0 = cardread.homography(src, quad)
                ring = lambda a, b: np.vstack([np.c_[t, np.full_like(t, c)] if ax == 0 else np.c_[np.full_like(t, c), t]   # noqa: E731
                                               for ax, c in ((0, -a), (0, size[1] + a), (1, -b), (1, size[0] + b))
                                               for t in [np.linspace(0.15 * size[ax], 0.85 * size[ax], 60)]])
                near = float(np.median(_at(look[..., 1:2], cardread.apply_h(h0, ring(0.75 * rim, 0.75 * rim)))[:, 0]))
                beyond = float(np.median(_at(look[..., 1:2], cardread.apply_h(h0, ring(hole + 2.5 * unit, hole + 2.5 * unit)))[:, 0]))
                # just outside the outline, and well out on the mask: alike if both are mask, unlike if the first is the rim
                if near < 3.0 * max(beyond, 1e-6):
                    inset = hole
                    outline = "found automatically: the outer edge of the lit hole, so the picture is taken to lie inside it by the rim's width"
                else:
                    outline = "found automatically: the edge of the picture (the rim outside it is lit)"
            psrc = np.array([(-inset, -inset), (size[0] + inset, -inset), (size[0] + inset, size[1] + inset), (-inset, size[1] + inset)])
            best = None
            for mirrored_, q in ((False, quad), (True, quad[::-1])):
                for r in range(4):
                    try:
                        hh = cardread.homography(psrc, np.roll(q, -r, axis=0))
                    except np.linalg.LinAlgError:
                        continue
                    lum = np.array([proof._sample(look, hh, p["rect_mm"], frac, ppm0 / 2)[0] @ proof.LUMA for p in patches])
                    sc = float(np.corrcoef(np.cbrt(np.maximum(lum, 0) / max(lum.max(), 1e-12)), target_l)[0, 1])
                    if best is None or sc > best[0]:
                        best = (sc, hh, r, mirrored_)
            score, h, rot, mirrored = best
        edge = cardread.apply_h(h, src)
        ppm = math.sqrt(proof._poly_area(edge) / (size[0] * size[1]))
        raw, sd, g = [], [], []
        for p in patches:
            m, s, mm = proof._sample(lin, h, p["rect_mm"], frac, ppm)
            raw.append(m); sd.append(s); g.append(_at(gain, cardread.apply_h(h, mm)).mean(axis=0))
        raw, sd, g = np.array(raw), np.array(sd), np.array(g)
        z, zbasis, shares = zero_from_band(band(lin, h, size), np.maximum(raw[is_white].mean(axis=0), 1e-12))
        val = (raw - z) * g
        pnotes = []
        if score is not None and score < 0.8:
            pnotes.append(f"the patches match the layout poorly (correlation {score:.2f}): check the outline found is the picture")
        if mirrored:
            pnotes.append("the picture reads mirrored: the print's flat (plate) face is towards the camera; the rule is flat side down")
        if float(np.percentile(lin, 99.9)) >= 0.97 and float(raw.max()) >= 0.9:
            pnotes.append("a patch is near the sensor's limit: over-exposed, use a shorter shutter time")
        u_dir, v_dir = edge[1] - edge[0], edge[3] - edge[0]
        usable = [f for f in fields if f["per_unit"] is not None] if ph.get("exposure") and ph.get("iso") else []
        if usable:
            opens = []
            for f in usable:
                opens.append(field_on_print(f, centres, u_dir, v_dir) * np.array(f["per_unit"]) * ph["exposure"] * ph["iso"])
            open_ = np.mean(opens, axis=0)
            basis = (f"hand-held; {len(usable)} photo(s) of the bare window at the same camera setting, taken to be held the "
                     "same way round over the box as the print photos (light thrown back into the box by the print, and "
                     "the phone's tilt, not allowed for)")
        else:
            open_ = np.repeat(np.maximum(val[is_white].mean(axis=0, keepdims=True), 1e-12), len(patches), axis=0)
            basis = "hand-held; NO usable photo of the bare window: values are relative to the print's white patch, uneven light not corrected"
            pnotes.append("no bare-window photo: T is relative to the white patch, not to the backlight")
        t = val / np.maximum(open_, 1e-12)
        each.append({"T": t, "noise": sd * g / np.maximum(open_, 1e-12), "h": h, "rot": rot, "mirrored": mirrored, "score": score,
                     "edge": edge, "ppm": ppm, "outline": outline, "basis": basis, "notes": pnotes,
                     "zero_level": (z / np.maximum(raw[is_white].mean(axis=0), 1e-12)).tolist(), "zero_basis": zbasis,
                     "band_share": shares, "exposure": ph.get("exposure"), "iso": ph.get("iso"),
                     "gain_range": [float(g.min()), float(g.max())], "brightest_lin": float(raw.max())})
    stack = np.array([e["T"] for e in each])
    t = stack.mean(axis=0)
    first = each[0]
    for k, e in enumerate(each):
        notes += [f"print photo {k + 1}: {n}" for n in e["notes"]]
    res = proof.summarise(t, np.sqrt((np.array([e["noise"] for e in each]) ** 2).mean(axis=0) / len(each)), layout,
                          np.mean([e["zero_level"] for e in each], axis=0).tolist(), first["basis"], first["outline"],
                          first["rot"], first["mirrored"], first["score"], first["edge"], first["ppm"], first["h"], notes)
    res["photos"] = each
    res["zero_basis"] = first["zero_basis"] + " (share of the white patch's level, taken off in sensor units)"
    if len(each) > 1:
        rel = np.abs(stack - t) / np.maximum(t, 1e-4)
        res["between_photos"] = {"median": float(np.median(rel)), "max": float(rel.max())}
    return res


# ---------------------------------------------------------------- computer-generated hand-held photos for testing
def fake_photo(scene: np.ndarray, uu: np.ndarray, vv: np.ndarray, size, px_per_mm: float, rng, shift=(0.0, 0.0),
               turn_deg: float = 0.0, zoom: float = 1.0, tilt=(0.0, 0.0), level: float = 0.6, falloff: float = 0.18,
               light: float = 1.0, flare: float = 0.004, noise_dn: float = 1.5, black_err_dn: float = 0.4,
               corner_gain: float = 4.5, map_error: float = 0.03, blur_mm: float = 0.3) -> dict:
    """A fake hand-held raw photo, in the form cardread.load_raw gives. scene: how much light each point lets
    through (0 = masked), on the millimetre grid uu, vv. The backlight is domed (falloff) and slightly warm;
    the photo is shifted, turned, zoomed and tilted; the lens dims towards the corners by corner_gain; light
    strays evenly over the sensor (flare, as a share of the mean); the black level is off by black_err_dn
    sensor steps; the sensor has 10 bits (960 steps above black) and noise_dn steps of noise. The gain map
    returned is wrong by map_error at the corners, as a real one may be."""
    sx, sy = size
    hpx, wpx = uu.shape
    panel = 1 - 2 * falloff * (((uu - sx * 0.55) / sx) ** 2 + ((vv - sy * 0.45) / sy) ** 2)   # a dome, off-centre
    lit = scene * (panel[..., None] * np.array([1.0, 0.97, 0.9])) * light
    lit = np.stack([ndimage.gaussian_filter(lit[..., ch], blur_mm * px_per_mm) for ch in range(3)], axis=2)
    cx, cy = wpx / 2, hpx / 2
    a = math.radians(turn_deg)
    to_c = np.array([[1, 0, -cx], [0, 1, -cy], [0, 0, 1.0]])
    rot = np.array([[math.cos(a) * zoom, -math.sin(a) * zoom, 0], [math.sin(a) * zoom, math.cos(a) * zoom, 0],
                    [tilt[0] / wpx, tilt[1] / hpx, 1.0]])
    back = np.array([[1, 0, cx + shift[0] * px_per_mm], [0, 1, cy + shift[1] * px_per_mm], [0, 0, 1.0]])
    hmat = back @ rot @ to_c                                       # scene pixel -> photo pixel
    yy, xx = np.mgrid[0:hpx, 0:wpx].astype(np.float64)
    src = cardread.apply_h(np.linalg.inv(hmat), np.c_[xx.ravel(), yy.ravel()])
    img = np.stack([ndimage.map_coordinates(lit[..., ch], [src[:, 1], src[:, 0]], order=1, cval=0.0).reshape(hpx, wpx)
                    for ch in range(3)], axis=2)
    r2 = ((xx - cx) ** 2 + (yy - cy) ** 2) / (cx ** 2 + cy ** 2)
    true_gain = 1 + (corner_gain - 1) * r2
    sensor = img * level / true_gain[..., None]
    sensor = sensor + flare * sensor.mean(axis=(0, 1))
    dn = np.round(sensor * 960 + black_err_dn + rng.normal(0, noise_dn, sensor.shape))
    lin = np.minimum(dn, 960) / 960
    gain = np.repeat((true_gain * (1 + map_error * r2))[..., None], 3, axis=2)
    return {"lin": lin, "gain": gain, "exposure": 1 / 250, "iso": 50.0, "model": "fake", "note": "computer-generated", "shading": True}


def fake_scene(card: dict, t_true: dict | None, px_per_mm: float = 9.0, pad: float = 24.0, window_only: bool = False,
               lattice_t=(0.3, 0.3, 0.3), masked: bool = True, card_turned: bool = False):
    """The scene for fake_photo: the card on the masked window (t_true given), or the bare window.
    card_turned: the card lies on the box the other way round (half a turn); the backlight does not turn."""
    sx, sy = cards.size(card["ncols"], card["nrows"])
    uu, vv = cardread.scene_grid(sx, sy, px_per_mm, pad=pad)
    scene = np.zeros(uu.shape + (3,)) if masked else np.ones(uu.shape + (3,))
    inside = (uu >= 0) & (uu <= sx) & (vv >= 0) & (vv <= sy)
    if window_only:
        scene[inside] = 1.0
    else:
        scene[inside] = lattice_t
        for cell in card["cells"]:
            u0, v0 = cards.cell_origin_view(cell)
            m = (uu >= u0) & (uu < u0 + cards.CELL) & (vv >= v0) & (vv < v0 + cards.CELL)
            scene[m] = t_true[cell.name] if cell.stack else 1.0
    if card_turned:
        scene = scene[::-1, ::-1].copy()
    return scene, uu, vv, (sx, sy)
