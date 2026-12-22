"""Light through a stack of printed layers: a two-flux (Kubelka-Munk) model per colour band.

Written 1 Dec 2026 by Claude Fable 5.2 for PROJECT-PLAN.md part C.

Each filament has, for each of the three colour bands the camera records, an absorption
K and a scattering S (per millimetre). A layer of thickness d then transmits T and
reflects R; layers combine with the usual inter-reflection formula, so the model knows
that white spreads light back and forth and that black simply removes it.
One more number per band, t0, covers what the surfaces lose.

Three optional refinements, added 21 Dec 2026 after the first real card photos (all off unless the model
file carries them, so an older model file reads as before):
  - "part_weights": a camera band is wide, and a filament can block one part of it almost completely
    while passing the rest (yellow in the camera's blue band). Each band may be split into parts; a
    filament then has one K per part ("K": [[...], [...], [...]]), and the band is the weighted sum.
  - "r_inside": the share of light that is turned back at the inside of each face of the print.
  - "stray": the camera's stray light as a share of the open level, fitted alongside so that the darkest
    cells do not bend the filament numbers. It belongs to the photo, not the print, and is never added
    to a prediction here.

The model file (JSON) records where its numbers came from. A model whose "measured" is
false is a made-up stand-in for testing software and must never be used to claim results.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

from . import colour

PLACEHOLDER = {
    "measured": False,
    "basis": "INVENTED numbers for software tests only (1 Dec 2026). Not measured. Do not publish.",
    "layer_h": 0.08,
    "t0": [0.92, 0.92, 0.92],
    "yule_nielsen_n": 1.0,
    "filaments": {            # K, S per mm for the red, green and blue bands
        "W": {"K": [0.05, 0.05, 0.08], "S": [3.0, 3.0, 3.2]},
        "C": {"K": [6.0, 1.0, 0.3], "S": [0.3, 0.3, 0.3]},
        "M": {"K": [0.4, 6.0, 1.2], "S": [0.3, 0.3, 0.3]},
        "Y": {"K": [0.15, 0.5, 6.0], "S": [0.4, 0.4, 0.4]},
        "K": {"K": [14.0, 14.0, 14.0], "S": [0.2, 0.2, 0.2]},
        "G": {"K": [1.0, 1.0, 1.0], "S": [1.0, 1.0, 1.0]},
    },
}


def load(path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save(model: dict, path) -> None:
    Path(path).write_text(json.dumps(model, indent=1), encoding="utf-8")


def layer_tr(k, s, d):
    """Transmittance and reflectance of one homogeneous layer. k, s per mm; d in mm. Broadcasts."""
    k = np.maximum(np.asarray(k, dtype=np.float64), 1e-9)
    s = np.maximum(np.asarray(s, dtype=np.float64), 1e-9)
    d = np.asarray(d, dtype=np.float64)
    a = 1 + k / s
    b = np.sqrt(a * a - 1)
    x = np.minimum(b * s * d, 60.0)
    den = a * np.sinh(x) + b * np.cosh(x)
    return b / den, np.sinh(x) / den


def add_layer(t, rf, rb, t2, r2):
    """Put a homogeneous layer (t2, r2) behind a stack (t, front r, back r)."""
    den = 1 - rb * r2
    return t * t2 / den, rf + t * t * r2 / den, r2 + t2 * t2 * rb / den


def _params(model, fil):
    """K as (3 bands, parts) and S as (3 bands, 1), per mm."""
    f = model["filaments"][fil]
    k = np.asarray(f["K"], dtype=np.float64)
    return (k[:, None] if k.ndim == 1 else k), np.asarray(f["S"], dtype=np.float64)[:, None]


def _parts(model):
    """Share of each band's light in each of its parts (3, parts), and the inside-face reflectance (3, 1)."""
    w = model.get("part_weights")
    w = np.ones((3, 1)) if w is None else np.asarray(w, dtype=np.float64)
    ri = np.asarray(model.get("r_inside") or [0.0, 0.0, 0.0], dtype=np.float64)[:, None]
    return w, ri


def _finish(t, rb, model):
    """Out through the top face, the parts of each band added up, the surface factor applied."""
    w, ri = _parts(model)
    return np.asarray(model["t0"]) * ((t * (1 - ri) / (1 - rb * ri)) * w).sum(axis=-1)


def thickness(n_layers_before: int, n: int, h0: float, h: float) -> float:
    """Thickness of a run of n layers that starts after n_layers_before layers (layer 0 is h0 thick)."""
    if n <= 0:
        return 0.0
    return (h0 if n_layers_before == 0 else h) + (n - 1) * h


def stack_T(runs, model, h0: float, white="W") -> np.ndarray:
    """Transmittance (3 bands) of one stack given as runs (filament, layers) from the bed up."""
    w, ri = _parts(model)
    t, rf, rb = np.ones_like(w), np.zeros_like(w), ri * np.ones_like(w)
    done = 0
    for fil, n in runs:
        if n <= 0:
            continue
        k, s = _params(model, white if fil == "W" else fil)
        t2, r2 = layer_tr(k, s, thickness(done, n, h0, model["layer_h"]))
        t, rf, rb = add_layer(t, rf, rb, t2, r2)
        done += n
    return _finish(t, rb, model) if done else np.ones(3)


def cell_T(cell, model, h0: float, nozzle: str = "0.2", white="W") -> np.ndarray:
    """Predicted transmittance of a swatch-card cell, including a black pattern on top."""
    from . import cards
    if not cell.stack:
        return np.ones(3)
    b = cell.black
    if not b:
        return stack_T(cell.stack, model, h0, white)
    cov = cards.coverage(cell, nozzle) if b["layers"] else 0.0
    if b["pattern"] == "half":          # two different stacks side by side; report the dark half
        runs = cell.stack + [("W", cards.COMMON - sum(n for _, n in cell.stack))]
        return stack_T(runs + ([("K", b["layers"])] if b["layers"] else []), model, h0, white)
    t_open = stack_T(cell.stack, model, h0, white)
    if not b["layers"]:
        return t_open
    t_black = stack_T(cell.stack + [("K", b["layers"])], model, h0, white)
    n = model.get("yule_nielsen_n", 1.0)
    return ((1 - cov) * t_open ** (1 / n) + cov * t_black ** (1 / n)) ** n


def std_T(y, m, c, w, k, model, h0: float, white="W") -> np.ndarray:
    """Vectorised transmittance of standard stacks: 1 skin layer, y, m, c, w layers, then k black layers.
    Inputs are integer arrays of the same shape; returns (..., 3)."""
    h = model["layer_h"]
    y, m, c, w, k = [np.asarray(v, dtype=np.float64)[..., None, None] for v in (y, m, c, w, k)]
    wts, ri = _parts(model)
    t, rf, rb = np.ones(y.shape[:-2] + wts.shape), 0.0, ri
    for fil, d in ((white, h0), ("Y", y * h), ("M", m * h), ("C", c * h), (white, w * h), ("K", k * h)):
        kk, ss = _params(model, fil)
        t2, r2 = layer_tr(kk, ss, d)
        t, rf, rb = add_layer(t, rf, rb, t2, r2)
    return _finish(t, rb, model)


def to_lab(t_rgb, cam_to_srgb=None):
    """Lit colour as the eye sees it, with the bare backlight as white.
    The three camera bands are treated as sRGB primaries unless a matrix is given
    (to be replaced by the camera's own matrix once raw photos exist)."""
    t = np.asarray(t_rgb, dtype=np.float64)
    if cam_to_srgb is not None:
        t = t @ np.asarray(cam_to_srgb).T
    return colour.linear_to_lab(np.clip(t, 0, None))


# ---------------------------------------------------------------- fitting
def fit(measured: dict, card: dict, h0: float, nozzle: str, start: dict | None = None,
        train_kinds=("white", "ladder", "white_x"), white="W", fit_black=False,
        parts: int = 1, inside: bool = False, stray: bool = False, starts: int = 1, skip=(), seed: int = 0,
        train_cells=None) -> tuple[dict, dict]:
    """Fit K and S for each filament and band from card readings.

    measured: {cell name: [T_r, T_g, T_b]}; a band that is not a finite number is left out for that cell.
    Cells of `train_kinds` are used for fitting; every other printed cell is held out and reported, as
    PROJECT-PLAN part C step 2 asks. For card 3 pass fit_black=True and a start model that already has
    W, C, M, Y: only black and the dot-gain exponent are fitted.
    parts, inside, stray: the refinements described at the top of this file (each band split into `parts`
    parts; reflection at the inside of the faces; the camera's stray light). starts: how many starting
    points to try (the split has more than one answer that looks good from close by). skip: cell names
    left out of both the fit and the report. train_cells: cell names to fit on, in place of `train_kinds`
    (for leave-some-out checks).
    Returns (model, report)."""
    model = json.loads(json.dumps(start or PLACEHOLDER))
    model["layer_h"] = card.get("layer_h", model["layer_h"])
    cells = {c.name: c for c in card["cells"] if c.stack and c.name in measured and c.label != "FOIL" and c.name not in skip}
    if fit_black:
        assert parts == 1 and not inside and not stray, "the black fit uses the plain model"
        train = [c for c in cells.values() if c.kind in ("black", "dither") and c.count("Y") + c.count("M") + c.count("C") == 0]
        fils = ["K"]
    else:
        train = [c for c in cells.values() if (c.name in train_cells if train_cells is not None else c.kind in train_kinds)]
        fils = [white, "C", "M", "Y"]
    floor = 2e-4
    extended = parts > 1 or inside or stray or starts > 1
    meas = {n: np.array([np.nan if v is None else float(v) for v in measured[n]]) for n in cells}
    if parts > 1:
        for f in fils:
            model["filaments"][f]["K"] = [[float(k)] * parts if np.ndim(k) == 0 else list(k) for k in model["filaments"][f]["K"]]
        model["part_weights"] = [[1.0 / parts] * parts for _ in range(3)]
    if inside:
        model["r_inside"] = list(model.get("r_inside") or [0.0, 0.0, 0.0])
    stray_level = [0.0, 0.0, 0.0]
    nk = parts + 1                                                # numbers per filament: K for each part, then S

    def unpack(p, ch):
        for i, f in enumerate(fils):
            ks = np.exp(p[nk * i:nk * i + parts])
            model["filaments"][f]["K"][ch] = [float(k) for k in ks] if parts > 1 else float(ks[0])
            model["filaments"][f]["S"][ch] = float(np.exp(p[nk * i + parts]))
        j = nk * len(fils)
        if parts > 1:
            lw = np.r_[0.0, p[j:j + parts - 1]]
            w = np.exp(lw - lw.max())
            model["part_weights"][ch] = [float(x) for x in w / w.sum()]
            j += parts - 1
        if fit_black:
            model["yule_nielsen_n"] = float(1 + np.exp(p[j]))
        else:
            model["t0"][ch] = float((1.5 if inside else 1.0) / (1 + np.exp(-p[j])))
        j += 1
        if stray:
            stray_level[ch] = float(np.exp(p[j]))
            j += 1
        if inside:
            model["r_inside"][ch] = float(1 / (1 + np.exp(-p[j])))

    rng = np.random.default_rng(seed)
    for ch in range(3):
        tr = [c for c in train if np.isfinite(meas[c.name][ch])]
        m_tr = np.array([meas[c.name][ch] for c in tr])
        dark = float(np.nanmin([meas[n][ch] for n in cells])) if cells else 1e-3

        def first(jitter):
            p0, lo, hi = [], [], []
            for f in fils:
                k0 = np.atleast_1d(np.asarray(model["filaments"][f]["K"][ch], dtype=np.float64))
                k0 = np.maximum(k0 if len(k0) == parts else np.full(parts, k0.mean()), 1e-3)
                if parts > 1 and np.ptp(k0) == 0:
                    k0 = k0 * np.geomspace(3.0, 1 / 3.0, parts)   # the parts must start apart or they never separate
                p0 += list(np.log(k0) + jitter * rng.normal(0, 1.0, parts))
                p0.append(np.log(max(model["filaments"][f]["S"][ch], 1e-3)) + jitter * rng.normal(0, 0.7))
                lo += [-9.0] * nk; hi += [6.0] * parts + [5.0]
            if parts > 1:
                p0 += list(jitter * rng.normal(0, 0.7, parts - 1)); lo += [-8.0] * (parts - 1); hi += [8.0] * (parts - 1)
            p0.append(np.log(0.05) if fit_black else 2.0); lo.append(-8.0); hi.append(9.0)
            if stray:
                p0.append(np.log(0.3 * dark)); lo.append(-16.0); hi.append(np.log(0.9 * dark))
            if inside:
                p0.append(-0.5 + jitter * rng.normal(0, 0.8)); lo.append(-8.0); hi.append(3.0)
            return np.array(p0), np.array(lo), np.array(hi)

        def resid(p, ch=ch):
            unpack(p, ch)
            pred = np.array([cell_T(c, model, h0, nozzle, white)[ch] for c in tr]) + stray_level[ch]
            return np.log(np.maximum(pred, floor)) - np.log(np.maximum(m_tr, floor))

        # the same prediction for every fitted cell at once (no black patterns on these cells): the stacks
        # as arrays, run by run, a run of zero thickness where a stack is shorter
        nrun = max((len(c.stack) for c in tr), default=1)
        fidx, dth = np.zeros((len(tr), nrun), dtype=int), np.zeros((len(tr), nrun))
        if extended and not fit_black:
            for i, c in enumerate(tr):
                done = 0
                for r, (f, n) in enumerate(c.stack):
                    fidx[i, r] = fils.index(white if f == "W" else f)
                    dth[i, r] = thickness(done, n, h0, model["layer_h"])
                    done += n

        def resid_fast(p):
            kk = np.exp(np.array([p[nk * i:nk * i + parts] for i in range(len(fils))]))          # (filaments, parts)
            ss = np.exp(np.array([p[nk * i + parts] for i in range(len(fils))]))
            j = nk * len(fils)
            if parts > 1:
                lw = np.r_[0.0, p[j:j + parts - 1]]
                w = np.exp(lw - lw.max())
                w, j = w / w.sum(), j + parts - 1
            else:
                w = np.ones(1)
            t0 = (1.5 if inside else 1.0) / (1 + np.exp(-p[j]))
            j += 1
            st = 0.0
            if stray:
                st, j = np.exp(p[j]), j + 1
            ri = 1 / (1 + np.exp(-p[j])) if inside else 0.0
            t, rf, rb = np.ones((len(tr), parts)), 0.0, np.full((len(tr), parts), ri)
            for r in range(nrun):
                t2, r2 = layer_tr(kk[fidx[:, r]], ss[fidx[:, r]][:, None], dth[:, r][:, None])
                t, rf, rb = add_layer(t, rf, rb, t2, r2)
            pred = t0 * ((t * (1 - ri) / (1 - rb * ri)) * w).sum(axis=1) + st
            return np.log(np.maximum(pred, floor)) - np.log(np.maximum(m_tr, floor))

        best = None
        base = first(0.0)
        for trial in range(max(1, starts)):
            if extended:
                p0, lo, hi = (base[0] if trial == 0 else first(1.0)[0]), base[1], base[2]      # the model is not touched until the end, so every start is drawn round the same point
                sol = least_squares(resid if fit_black else resid_fast, np.clip(p0, lo + 1e-6, hi - 1e-6), bounds=(lo, hi),
                                    loss="soft_l1", f_scale=0.05, max_nfev=800)
            else:
                sol = least_squares(resid, base[0], loss="soft_l1", f_scale=0.05, max_nfev=400)
            if best is None or sol.cost < best.cost:
                best = sol
        unpack(best.x, ch)
    if stray:
        model["stray"] = [round(x, 6) for x in stray_level]

    names = list(cells)
    pred = np.array([cell_T(cells[n], model, h0, nozzle, white) for n in names]) + np.array(stray_level)
    mm = np.array([meas[n] for n in names])
    whole = np.isfinite(mm).all(axis=1)
    de = np.full(len(names), np.nan)
    if whole.any():
        de[whole] = colour.delta_e2000(to_lab(pred[whole]), to_lab(mm[whole]))
    rel = np.abs(pred / np.maximum(mm, floor) - 1)
    is_train = np.array([cells[n] in train for n in names])
    report = {"cells": len(names), "train": int(is_train.sum()), "held_out": int((~is_train).sum()),
              "options": {"parts": parts, "inside": inside, "stray": stray, "starts": starts, "train_kinds": list(train_kinds), "skip": list(skip)}}
    for key, sel in (("train", is_train), ("held_out", ~is_train)):
        if (sel & whole).any():
            d = de[sel & whole]
            report[f"dE00_{key}_mean"] = round(float(d.mean()), 2)
            report[f"dE00_{key}_p95"] = round(float(np.percentile(d, 95)), 2)
            report[f"dE00_{key}_max"] = round(float(d.max()), 2)
        if sel.any():                                             # model against reading, band by band, as a share of the reading
            r = rel[sel]
            report[f"rel_{key}_median"] = [round(float(np.nanmedian(r[:, b])), 4) for b in range(3)]
            report[f"rel_{key}_p90"] = [round(float(np.nanpercentile(r[:, b], 90)), 4) for b in range(3)]
            report[f"rel_{key}_max"] = [round(float(np.nanmax(r[:, b])), 4) for b in range(3)]
    order = np.argsort(-np.where(np.isfinite(de), de, -1))
    report["worst"] = [(names[i], cells[names[i]].label, round(float(de[i]), 2)) for i in order[:5] if np.isfinite(de[i])]
    report["per_cell"] = {n: (None if not np.isfinite(d) else round(float(d), 2)) for n, d in zip(names, de)}
    report["per_cell_model_over_reading"] = {n: [None if not np.isfinite(x) else round(float(x), 4) for x in (pred[i] / mm[i])] for i, n in enumerate(names)}
    return model, report
