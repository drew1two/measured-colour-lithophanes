"""Photo -> colour lithophane for the four-head Snapmaker U1 (PROJECT-PLAN.md parts D, E, F).

Written 1 Dec 2026 by Claude Fable 5.2. Printed so far (22 Dec 2026): one picture in standard mode, with dot-mixing
(results/proof/proofC.3mf, 21 Dec) and with --smooth (results/proof/proofD.3mf, 22 Dec). Nothing in black_last mode
has been printed.

Every pixel of the photo becomes a stack, bed side (viewer) first:
    1 white skin layer, yellow, magenta, cyan, white, and in "black_last" mode black on top.
Two layouts:
  standard    cyan, magenta, yellow, white only; dark comes from thick white (up to max_layers)
  black_last  plan D2: nothing but black goes above the common height. A pixel that gets
              black is first built up to the common height in white; the print pauses once
              at that height, head 4 is changed from white to black, and black is printed
              on those pixels only. Pixels without black are the common height or lower.
The stack for each pixel is the one whose predicted lit colour (from the light model) is
closest to the photo, with the leftover error passed to neighbouring pixels so that
in-between tones come out as fine dots.

Run:  python -m litho.generate photo.jpg --model model.json --mode black_last --out outdir

Frame (added 18 Dec 2026 by Claude Fable 5.2, unprinted): --frame WIDTH HEIGHT puts a solid white rim
round the picture, outside it. Snapmaker's generator made its proof print as a 96 mm picture inside a
rim 1.5 mm wide and 2.5 mm tall; "--width 96 --frame 1.5 2.5" gives ours the same outside size, so both
fit one mask and are found the same way in a photo, and the thin edge of the picture is not the edge
of the print.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree

from . import colour, mesh, optics, orca, threemf

PIXEL = {"0.2": 0.5, "0.4": 1.0}       # mm: two line widths, the smallest island the slicer keeps (checked on card 3)
HEADS = {"C": 1, "M": 2, "Y": 3, "W": 4, "K": 4}
NEUTRAL_CHROMA = 3.0                   # how far from grey (Lab a, b) a stack may sit and still set the dark end of the tone scale
DARK_FLOOR = 0.002                     # share of the backlight; used when the model carries no measured camera stray light
CODE = {"C": 1, "M": 2, "Y": 3, "W": 4, "K": 5}


def palette(model: dict, h0: float, mode: str, max_layers: int = 38, common: int = 15, colour_max: int = 6,
            w_min: int = 3, k_max: int = 4) -> dict:
    """Every stack the printer may use, with its predicted lit colour.
    Colours are judged against the lithophane's own white (the thinnest all-white stack)."""
    ymc = np.array([(y, m, c) for y in range(colour_max + 1) for m in range(colour_max + 1) for c in range(colour_max + 1)])
    rows = []
    top = max_layers if mode == "standard" else common
    for y, m, c in ymc:
        for w in range(w_min, top - 1 - y - m - c + 1):
            rows.append((y, m, c, w, 0))
        if mode == "black_last":
            w = common - 1 - y - m - c
            if w >= w_min:
                rows += [(y, m, c, w, k) for k in range(1, k_max + 1)]
    st = np.array(rows, dtype=np.int16)
    t = optics.std_T(st[:, 0], st[:, 1], st[:, 2], st[:, 3], st[:, 4], model, h0)
    white = optics.std_T(0, 0, 0, w_min, 0, model, h0)
    lab = colour.linear_to_lab(t / white)
    # The dark end of the tone scale. With black, it is the darkest stack without colour. Without black (standard) the
    # darks are mixes of the three colours, so it is the darkest near-grey stack that still passes, in every band, at
    # least as much light as the camera's own stray light: below that the cards cannot check the model. (Until 21 Dec
    # 2026 standard mode took the thickest all-white stack, about L 42 on the measured kit: a washed-out picture.)
    l_min = float(lab[st[:, :3].sum(axis=1) == 0, 0].min())
    dark = None
    if mode == "standard":
        floor = np.asarray(model.get("stray") or [DARK_FLOOR] * 3, dtype=np.float64)
        grey = (np.hypot(lab[:, 1], lab[:, 2]) <= NEUTRAL_CHROMA) & (t >= floor).all(axis=1)
        if grey.any() and float(lab[grey, 0].min()) < l_min:
            i = int(np.where(grey)[0][lab[grey, 0].argmin()])
            l_min = float(lab[i, 0])
            dark = {"stack_YMCW": [int(v) for v in st[i, :4]], "L": round(l_min, 2), "T": [round(float(v), 5) for v in t[i]],
                    "floor": [round(float(v), 5) for v in floor], "floor_from": "the model's stray light" if model.get("stray") else "default"}
    return {"stacks": st, "T": t, "white": white, "lab": lab, "mode": mode, "common": common, "l_min": l_min, "dark_end": dark,
            "max_layers": int((1 + st.sum(axis=1)).max())}


def prepare(img_srgb: np.ndarray, pal: dict) -> np.ndarray:
    """Photo (sRGB 0-1) -> the colours we ask the lithophane for, in Lab.
    Brightness is squeezed into the range the palette can show (its dark end is set in palette()); hue and
    saturation are kept."""
    lab = colour.linear_to_lab(colour.srgb_to_linear(img_srgb))
    l_min = pal["l_min"]
    lab[..., 0] = l_min + (100 - l_min) * lab[..., 0] / 100
    return lab


def choose(target_lab: np.ndarray, pal: dict, diffuse: bool = True) -> np.ndarray:
    """Index of the chosen stack for every pixel (serpentine error diffusion in Lab)."""
    tree = cKDTree(pal["lab"])
    if not diffuse:
        return tree.query(target_lab.reshape(-1, 3))[1].reshape(target_lab.shape[:2])
    hgt, wid, _ = target_lab.shape
    work = target_lab.astype(np.float64).copy()
    out = np.zeros((hgt, wid), dtype=np.int32)
    plab = pal["lab"]
    for j in range(hgt):
        xs = range(wid) if j % 2 == 0 else range(wid - 1, -1, -1)
        step = 1 if j % 2 == 0 else -1
        for i in xs:
            want = work[j, i]
            idx = tree.query(want)[1]
            out[j, i] = idx
            err = np.clip(want - plab[idx], -12, 12)          # cap what an unreachable colour can smear
            if 0 <= i + step < wid:
                work[j, i + step] += err * (7 / 16)
            if j + 1 < hgt:
                if 0 <= i - step < wid:
                    work[j + 1, i - step] += err * (3 / 16)
                work[j + 1, i] += err * (5 / 16)
                if 0 <= i + step < wid:
                    work[j + 1, i + step] += err * (1 / 16)
    return out


def voxels(idx: np.ndarray, pal: dict) -> np.ndarray:
    """(layers, rows, cols) array of filament codes (0 = empty) for the chosen stacks."""
    st = pal["stacks"][idx].astype(np.int32)                  # rows, cols, 5
    edges = np.cumsum(np.concatenate([np.ones(idx.shape + (1,), np.int32), st], axis=2), axis=2)   # ends of skin,y,m,c,w,k
    z = np.arange(pal["max_layers"])[:, None, None]
    vox = np.zeros((pal["max_layers"],) + idx.shape, dtype=np.uint8)
    lo = np.zeros(idx.shape, np.int32)
    for j, code in enumerate((CODE["W"], CODE["Y"], CODE["M"], CODE["C"], CODE["W"], CODE["K"])):
        hi = edges[..., j]
        vox[(z >= lo) & (z < hi)] = code
        lo = hi
    return vox


def parts_from_voxels(vox: np.ndarray, pixel: float, h0: float, h: float, frame=None, view: str = "relief") -> list:
    """Meshes per filament. view says which face the picture reads the right way round from:
    "relief" (the default since 20 Dec 2026): the bumpy top face, as prints from Snapmaker's own generator
    do (seen on proof B, 13 Dec 2026); "bed": the smooth face that lay on the plate, so x is mirrored
    (what this did until 20 Dec 2026).
    frame = (width mm, layers): a solid white rim that many layers tall, round the outside."""
    if view not in ("relief", "bed"):
        raise ValueError(f"view must be 'relief' or 'bed', not {view!r}")
    nz, ny, nx = vox.shape
    xe = (np.arange(nx + 1) - nx / 2) * pixel
    ye = (np.arange(ny + 1) - ny / 2) * pixel
    ztop = lambda n: 0.0 if n <= 0 else h0 + (n - 1) * h      # noqa: E731
    names = {"C": "Cyan (head 1)", "M": "Magenta (head 2)", "Y": "Yellow (head 3)", "W": "White (head 4)",
             "K": "Black after the swap (head 4)"}
    parts = []
    for f in "CMYWK":
        done, live = [], {}
        for zi in range(nz + 1):
            rects = set()
            if zi < nz:
                m = (vox[zi] == CODE[f])[::-1]                 # picture rows run down, the bed's y runs up
                if view == "bed":
                    m = m[:, ::-1]                             # seen from underneath, left and right swap
                if m.any():
                    rects = {tuple(b) for b in mesh.mask_runs_to_boxes(m, xe, ye, 0, 1)[:, [0, 1, 3, 4]].tolist()}
            for r in [r for r in live if r not in rects]:
                done.append((r[0], r[1], ztop(live.pop(r)), r[2], r[3], ztop(zi)))
            for r in rects:
                live.setdefault(r, zi)
        if f == "W" and frame:
            fw, zt = frame[0], ztop(frame[1])
            x0, x1, y0, y1 = xe[0], xe[-1], ye[0], ye[-1]
            done += [(x0 - fw, y0 - fw, 0.0, x0, y1 + fw, zt), (x1, y0 - fw, 0.0, x1 + fw, y1 + fw, zt),
                     (x0, y0 - fw, 0.0, x1, y0, zt), (x0, y1, 0.0, x1, y1 + fw, zt)]
        if done:
            v, t = mesh.boxes_mesh(np.array(done))
            parts.append({"name": names[f], "extruder": HEADS[f], "vertices": v, "triangles": t, "boxes": len(done)})
    return parts


def head_changes_estimate(vox: np.ndarray) -> int:
    """Lower bound on head changes: filaments present per layer minus one, with carry-over between layers."""
    total, prev = 0, None
    for layer in vox:
        heads = {HEADS[f] for f in "CMYW" if (layer == CODE[f]).any()} | ({4} if (layer == CODE["K"]).any() else set())
        if not heads:
            continue
        total += len(heads) - 1 + (0 if prev is None or prev in heads else 1)
        prev = next(iter(heads)) if len(heads) == 1 else None
    return total


def plan(photo, model_path, mode="black_last", nozzle="0.2", width_mm=140.0, common=15,
         max_layers=38, k_max=4, colour_max=6, diffuse=True) -> dict:
    """Everything up to the choice of a stack for every pixel; writes no files.
    idx[row, col] is in the viewer's orientation (row 0 = top of the picture, col 0 = its left)."""
    from PIL import Image
    model = optics.load(model_path) if not isinstance(model_path, dict) else model_path
    ps = orca.project_settings(nozzle)
    h0, h = float(ps["initial_layer_print_height"]), float(ps["layer_height"])
    assert abs(h - model["layer_h"]) < 1e-9, "the model was measured at a different layer height"
    pixel = PIXEL[nozzle]
    im = Image.open(photo).convert("RGB")
    nx = int(round(width_mm / pixel)); ny = int(round(nx * im.height / im.width))
    img = np.asarray(im.resize((nx, ny), Image.LANCZOS)).astype(np.float64) / 255.0
    pal = palette(model, h0, mode, max_layers=max_layers, common=common, colour_max=colour_max, k_max=k_max)
    target = prepare(img, pal)
    idx = choose(target, pal, diffuse)
    return {"model": model, "ps": ps, "h0": h0, "h": h, "pixel": pixel, "nx": nx, "ny": ny,
            "pal": pal, "target": target, "idx": idx}


def run(photo, model_path, out_dir, mode="black_last", nozzle="0.2", width_mm=140.0, common=15,
        max_layers=38, k_max=4, colour_max=6, do_slice=True, diffuse=True, name=None, frame_mm=None,
        view="relief") -> dict:
    """frame_mm = (width, height) in mm of a solid white rim outside the picture, or None.
    view: the face the picture reads the right way round from, "relief" or "bed" (see parts_from_voxels)."""
    from PIL import Image
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    st = plan(photo, model_path, mode, nozzle, width_mm, common, max_layers, k_max, colour_max, diffuse)
    model, ps, h0, h, pixel, nx, ny = (st[k] for k in ("model", "ps", "h0", "h", "pixel", "nx", "ny"))
    pal, target, idx = st["pal"], st["target"], st["idx"]
    vox = voxels(idx, pal)
    frame = None
    if frame_mm and frame_mm[0] > 0:
        frame = (float(frame_mm[0]), max(1, int(round((float(frame_mm[1]) - h0) / h)) + 1))   # height as whole layers
    parts = parts_from_voxels(vox, pixel, h0, h, frame, view)
    stem = name or f"{Path(photo).stem}_{mode}_n{nozzle.replace('.', '')}"
    pauses = []
    has_black = bool((vox == CODE["K"]).any())
    if has_black:
        pauses.append({"top_z": h0 + common * h, "type": threemf.GCODE_PAUSE, "extruder": 4, "color": "#101010",
                       "gcode": ps.get("machine_pause_gcode", "M600")})
    src = out_dir / f"{stem}.3mf"
    info = threemf.write_project(src, parts, ps, title=stem, pauses=pauses)

    # lit preview: predicted light per pixel, softened a little as the white in front does, against the lithophane's own white
    t = pal["T"][idx] / pal["white"]
    soft = np.stack([ndimage.gaussian_filter(t[..., c], 0.35 / pixel) for c in range(3)], axis=2)
    pred_lab = colour.linear_to_lab(soft)
    de = colour.delta_e2000(pred_lab, target)
    up = max(1, int(round(4 * pixel / 0.5)))
    Image.fromarray((colour.linear_to_srgb(soft) * 255).round().astype(np.uint8)).resize((nx * up, ny * up), Image.NEAREST).save(out_dir / f"{stem}_preview.png")
    Image.fromarray((colour.linear_to_srgb(np.clip(colour.lab_to_linear(target), 0, 1)) * 255).round().astype(np.uint8)).resize((nx * up, ny * up), Image.NEAREST).save(out_dir / f"{stem}_target.png")

    lum = pal["T"] @ np.array([0.2126729, 0.7151522, 0.0721750])
    used = lum[np.unique(idx)]
    heights = h0 + (pal["stacks"][idx].sum(axis=2)) * h
    res = {"file": src.name, "mode": mode, "nozzle": nozzle, "reads_right_way_round_from": view + " face",
           "model_measured": bool(model.get("measured")),
           "model_basis": model.get("basis", ""), "pixels": [nx, ny], "pixel_mm": pixel,
           "size_mm": [round(nx * pixel, 1), round(ny * pixel, 1)],
           "frame_mm": [frame[0], round(h0 + (frame[1] - 1) * h, 2)] if frame else None,
           "outside_mm": [round(nx * pixel + 2 * (frame[0] if frame else 0), 1), round(ny * pixel + 2 * (frame[0] if frame else 0), 1)],
           "dot_mixing": bool(diffuse),
           "palette_stacks": int(len(pal["stacks"])), "stacks_used": int(len(np.unique(idx))),
           "thickest_mm": round(float(heights.max()), 2), "mean_thickness_mm": round(float(heights.mean()), 2),
           "contrast_available": round(float(lum.max() / lum.min()), 1), "contrast_used": round(float(used.max() / used.min()), 1),
           "darkest_tone_L": round(float(pal["l_min"]), 2), "dark_end": pal["dark_end"],
           "dE00_mean": round(float(de.mean()), 2), "pct_within_dE2": round(float((de < 2).mean() * 100), 1),
           "pct_within_dE5": round(float((de < 5).mean() * 100), 1),
           "black_pixels_pct": round(float((pal["stacks"][idx][..., 4] > 0).mean() * 100), 1),
           "filament_swaps": 1 if has_black else 0, "head_changes_min": head_changes_estimate(vox),
           "boxes": int(sum(p["boxes"] for p in parts)), **info}
    if do_slice:
        s = orca.slice_project(src, out_dir)
        s.pop("gcode_bytes", None)
        res["slice"] = s
    (out_dir / f"{stem}_quote.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("photo")
    ap.add_argument("--model", required=True, help="light model JSON (from the card measurements)")
    ap.add_argument("--out", default="out")
    ap.add_argument("--mode", choices=["standard", "black_last"], default="black_last")
    ap.add_argument("--nozzle", choices=["0.2", "0.4"], default="0.2")
    ap.add_argument("--width", type=float, default=140.0, help="panel width in mm")
    ap.add_argument("--common", type=int, default=15, help="black_last: layers below the black (the common height)")
    ap.add_argument("--max-layers", type=int, default=38, help="standard: most layers in any stack")
    ap.add_argument("--k-max", type=int, default=4, help="black_last: most black layers")
    ap.add_argument("--no-slice", action="store_true")
    ap.add_argument("--frame", type=float, nargs=2, metavar=("WIDTH", "HEIGHT"), help="solid white rim outside the picture, mm")
    ap.add_argument("--name", help="file name stem for the output")
    ap.add_argument("--view", choices=["relief", "bed"], default="relief",
                    help="the face the picture reads the right way round from: relief (bumpy top, as Snapmaker's generator) or bed")
    ap.add_argument("--smooth", action="store_true",
                    help="no dot-mixing: every pixel gets the one stack nearest its colour. Smoother to look at close up; "
                         "tones that only a mix of dots can make (light tints, mid greys) come out further off. "
                         "Added 21 Dec 2026, after proof C's 1 mm dots proved coarse at arm's length")
    a = ap.parse_args()
    r = run(a.photo, a.model, a.out, a.mode, a.nozzle, a.width, a.common, a.max_layers, a.k_max, do_slice=not a.no_slice,
            diffuse=not a.smooth, name=a.name, frame_mm=a.frame, view=a.view)
    print(json.dumps(r, indent=1))
