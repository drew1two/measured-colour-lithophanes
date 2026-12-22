"""Proof prints: one picture with a strip of test patches, printed several ways and measured the same way.

Written 12 Dec 2026 by Claude Fable 5.2 for PROJECT-PLAN.md section 9 (one photo printed three ways).
Tested only on computer-generated photos (tests/test_proof.py). Nothing has been printed or photographed.

Why the patches are part of the picture
  The three prints come from three generators (Snapmaker's, ours, ours with black last). If the test
  patches were added by our software only, Snapmaker's print would have none. So compose() makes ONE
  image (the photo, a strip of flat colour patches under it and a thin white rim) and every
  generator is given that same image. Each one renders the patches its own way, and read_proof()
  measures what came out.

compose()     photo -> <stem>_proof.png (feed this to every generator) and <stem>_proof.json (where each
              patch is, in millimetres, and the colour it asks for)
read_proof()  photos of a lit print -> how much of the backlight each patch lets through, its colour
              against the print's own white patch, and the difference from the colour asked for
"""
from __future__ import annotations

import csv
import json
import math
from datetime import date
from pathlib import Path

import numpy as np
from scipy import ndimage

from . import cardread, colour

BOARD_LIT = (144.0, 108.0)          # mm, lit area of the standard lithophane backlight board
MIN_PATCH = 8.0                     # mm, smallest patch side
LUMA = np.array([0.2126729, 0.7151522, 0.0721750])

# Left to right as the viewer sees them, top row first. 8-bit sRGB, so the image holds exactly these values.
# Greys are L* 80, 60, 40 and 20. The order is lopsided on purpose: no rotation or flip of the panel
# puts the same tones in the same places, so the reader can tell which way up a photo is.
PATCHES = [
    ("P01", "white", (255, 255, 255)),
    ("P02", "grey L80", (198, 198, 198)),
    ("P03", "grey L60", (145, 145, 145)),
    ("P04", "grey L40", (94, 94, 94)),
    ("P05", "grey L20", (48, 48, 48)),
    ("P06", "black", (0, 0, 0)),
    ("P07", "skin, light", (245, 204, 176)),
    ("P08", "skin, dark", (115, 77, 56)),
    ("P09", "cyan", (77, 191, 204)),
    ("P10", "magenta", (204, 89, 166)),
    ("P11", "yellow", (235, 217, 89)),
    ("P12", "red", (204, 77, 64)),
    ("P13", "green", (89, 173, 89)),
    ("P14", "blue", (71, 97, 191)),
    ("P15", "dark blue", (26, 41, 97)),
    ("P16", "white (repeat)", (255, 255, 255)),
]


def _snap(v: float, grid: float, how=round) -> float:
    return how(v / grid + (1e-9 if how is math.floor else 0)) * grid


def load_photo(photo):
    """Open a photo as sRGB pixels, the way a viewer shows it. Added 13 Dec 2026 (Claude Fable 5.2) before
    the first real photo was used: Image.open() alone ignores two things a phone file can carry, its
    rotation (an EXIF tag, so a portrait shot comes out on its side) and a colour profile wider than sRGB
    (Display P3 from iPhones and some Android cameras, so colours come out duller than taken).
    Returns the image and a record of what was found, which compose() writes into the layout file.
    Checked on made-up files only (a rotation tag, an sRGB profile); no real Display P3 photo has been through it."""
    import io
    from PIL import Image, ImageCms, ImageOps
    im = Image.open(photo)
    found = {"file_px": [im.width, im.height], "rotation_tag": int(im.getexif().get(0x0112, 1)),
             "colour_profile": None, "colour_profile_applied": False, "warning": None}
    icc = im.info.get("icc_profile")
    im = ImageOps.exif_transpose(im)
    if icc:
        found["colour_profile"] = "unreadable"
        try:
            src = ImageCms.ImageCmsProfile(io.BytesIO(icc))
            found["colour_profile"] = (ImageCms.getProfileDescription(src) or "").strip() or "unnamed"
            if im.mode not in ("RGB", "L", "CMYK"):
                im = im.convert("RGB")
            im = ImageCms.profileToProfile(im, src, ImageCms.createProfile("sRGB"), outputMode="RGB")
            found["colour_profile_applied"] = True
        except Exception as e:                                   # a damaged or unusual profile: say so, do not hide it
            found["warning"] = f"the colour profile could not be applied ({type(e).__name__}: {e}); pixels taken as sRGB"
    im = im.convert("RGB")
    found["used_px"] = [im.width, im.height]
    return im, found


def compose(photo, width_mm: float = 100.0, out_dir=None, max_height_mm: float | None = BOARD_LIT[1],
            border_mm: float = 2.0, patch_h_mm: float = 10.0, cols: int = 8, grid_mm: float = 1.0,
            px_per_mm: int = 10, name: str | None = None) -> dict:
    """Build the proof image. Sizes are whole multiples of grid_mm (1 mm suits both nozzles: generator
    pixels are 1 mm on the 0.4 nozzle and 0.5 mm on the 0.2), so patch edges fall on pixel edges.
    The photo keeps its shape; if the panel would be taller than max_height_mm the photo is cropped
    equally top and bottom. Returns the layout (also written as JSON)."""
    from PIL import Image
    photo = Path(photo)
    out_dir = Path(out_dir) if out_dir else photo.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    w = _snap(width_mm, grid_mm)
    b = _snap(border_mm, grid_mm)
    inner_w = w - 2 * b
    cols = int(min(cols, inner_w // MIN_PATCH))
    if cols < 2:
        raise ValueError(f"a {width_mm} mm panel is too narrow for patches of {MIN_PATCH} mm")
    patch_w = _snap(inner_w / cols, grid_mm, math.floor)
    patch_h = max(MIN_PATCH, _snap(patch_h_mm, grid_mm))
    rows = math.ceil(len(PATCHES) / cols)
    strip_h = rows * patch_h

    im, found = load_photo(photo)
    photo_h = _snap(inner_w * im.height / im.width, grid_mm)
    cropped = 0.0
    if max_height_mm and photo_h + strip_h + 2 * b > max_height_mm:
        fit = _snap(max_height_mm - strip_h - 2 * b, grid_mm, math.floor)
        if fit < 20:
            raise ValueError("no room left for the photo: make the panel narrower or raise max_height_mm")
        cropped = 1 - fit / (inner_w * im.height / im.width)
        photo_h = fit
    h = photo_h + strip_h + 2 * b

    px = lambda mm: int(round(mm * px_per_mm))                      # noqa: E731
    canvas = Image.new("RGB", (px(w), px(h)), (255, 255, 255))
    tw, th = px(inner_w), px(photo_h)
    scale = max(tw / im.width, th / im.height)
    big = im.resize((max(tw, int(round(im.width * scale))), max(th, int(round(im.height * scale)))), Image.LANCZOS)
    x0, y0 = (big.width - tw) // 2, (big.height - th) // 2
    canvas.paste(big.crop((x0, y0, x0 + tw, y0 + th)), (px(b), px(b)))
    patches = []
    for i, (pid, pname, rgb) in enumerate(PATCHES):
        r, c = divmod(i, cols)
        rect = [b + c * patch_w, b + photo_h + r * patch_h, b + (c + 1) * patch_w, b + photo_h + (r + 1) * patch_h]
        canvas.paste(Image.new("RGB", (px(rect[2] - rect[0]), px(rect[3] - rect[1])), rgb), (px(rect[0]), px(rect[1])))
        srgb = [v / 255 for v in rgb]
        lab = colour.linear_to_lab(colour.srgb_to_linear(np.array(srgb)))
        patches.append({"id": pid, "name": pname, "rect_mm": [round(v, 3) for v in rect],
                        "srgb": [round(v, 4) for v in srgb], "lab": [round(float(v), 2) for v in lab]})
    stem = name or photo.stem
    img_path = out_dir / f"{stem}_proof.png"
    canvas.save(img_path)
    layout = {
        "written": date.today().isoformat(),
        "what": "Proof image layout. Give the PNG to every generator at the panel width below. "
                "Millimetres are measured from the picture's top-left corner as the viewer sees it "
                "(x to the right, y down). The white rim is part of the picture.",
        "source_photo": photo.name, "source_found": found, "image": img_path.name, "px_per_mm": px_per_mm,
        "panel_mm": [w, h], "border_mm": b, "photo_rect_mm": [b, b, b + inner_w, b + photo_h],
        "photo_cropped_fraction": round(cropped, 3),
        "fits_standard_board": bool(w <= BOARD_LIT[0] and h <= BOARD_LIT[1]),
        "patch_mm": [patch_w, patch_h], "patches": patches,
    }
    (out_dir / f"{stem}_proof.json").write_text(json.dumps(layout, indent=1), encoding="utf-8")
    layout["image_path"] = str(img_path)
    layout["layout_path"] = str(out_dir / f"{stem}_proof.json")
    return layout


def load_layout(path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


# ---------------------------------------------------------------- finding the panel in a photo
def _line(pts: np.ndarray):
    """Best line through points: (a point on it, its direction)."""
    c = pts.mean(axis=0)
    _, _, vt = np.linalg.svd(pts - c, full_matrices=False)
    return c, vt[0]


def _meet(l1, l2) -> np.ndarray:
    (p, d), (q, e) = l1, l2
    t = np.linalg.solve(np.array([d, -e]).T, q - p)
    return p + t[0] * d


def _quad(comp: np.ndarray) -> np.ndarray:
    """Corners (x, y) of the four-sided outline of a filled region, clockwise on screen from the one
    nearest the photo's top-left. Each side is a line fitted to the outline, so corners are sub-pixel."""
    edge = comp & ~ndimage.binary_erosion(comp)
    ys, xs = np.nonzero(edge)
    pts = np.c_[xs, ys].astype(np.float64)
    best = None
    for deg in range(0, 90, 2):                                   # the tightest upright box, at any rotation
        a = math.radians(deg)
        rot = np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]])
        q = pts @ rot.T
        lo, hi = q.min(axis=0), q.max(axis=0)
        area = float(np.prod(hi - lo))
        if best is None or area < best[0]:
            best = (area, q, lo, hi)
    _, q, lo, hi = best
    box = np.array([(lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1])])
    corners = np.array([pts[np.argmin(((q - b) ** 2).sum(axis=1))] for b in box])
    lines = []
    for i in range(4):
        p, r = corners[i], corners[(i + 1) % 4]
        d = r - p
        length = np.linalg.norm(d)
        d = d / length
        rel = pts - p
        along = rel @ d
        off = np.abs(rel[:, 0] * d[1] - rel[:, 1] * d[0])
        near = (along > 0.1 * length) & (along < 0.9 * length) & (off < max(3.0, 0.015 * length))
        lines.append(_line(pts[near]) if near.sum() >= 10 else (p, d))
    fine = np.array([_meet(lines[i - 1], lines[i]) for i in range(4)])
    cen = fine.mean(axis=0)
    fine = fine[np.argsort(np.arctan2(fine[:, 1] - cen[1], fine[:, 0] - cen[0]))]       # clockwise on screen
    return np.roll(fine, -int(np.argmin(fine.sum(axis=1))), axis=0)


def _poly_area(q: np.ndarray) -> float:
    x, y = q[:, 0], q[:, 1]
    return 0.5 * abs(float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))))


def find_panel(rad: np.ndarray) -> np.ndarray:
    """Corners of the lit print: the largest bright four-sided area against a dark surround.
    The white rim that compose() adds makes the outline bright all the way round, even where the
    photo is dark at its edges."""
    lum = ndimage.gaussian_filter(rad.mean(axis=2), 1.5)
    hi = np.percentile(lum, 99.0)
    tried = []
    for frac in (0.5, 0.3, 0.15, 0.07):
        mask = ndimage.binary_fill_holes(lum > frac * hi)
        lab, n = ndimage.label(mask)
        if not n:
            continue
        area = ndimage.sum(mask, lab, np.arange(1, n + 1))
        k = int(np.argmax(area))
        if area[k] < 0.02 * mask.size:
            continue
        comp = lab == k + 1
        if comp[0].any() or comp[-1].any() or comp[:, 0].any() or comp[:, -1].any():
            tried.append("the bright area runs off the edge of the photo")
            continue
        try:
            quad = _quad(comp)
        except np.linalg.LinAlgError:
            continue
        fill = area[k] / max(_poly_area(quad), 1.0)
        if 0.97 < fill < 1.03:
            return quad
        tried.append(f"outline is not four-sided (fills {fill:.0%} of its box)")
    raise RuntimeError("could not find the print as a bright four-sided area on a dark surround"
                       + (f" ({'; '.join(sorted(set(tried)))})" if tried else "")
                       + ". Cover the backlight around the print with black card, or give the four corners by hand.")


# ---------------------------------------------------------------- reading the patches
def _sample(rad: np.ndarray, h: np.ndarray, rect, frac: float, ppm: float):
    """Mean light over the middle `frac` of a rectangle given in panel millimetres. The mean, not the
    median: a patch may be printed as a mix of dots, and the eye sees their average."""
    x0, y0, x1, y1 = rect
    nx = int(np.clip((x1 - x0) * frac * ppm, 6, 80))
    ny = int(np.clip((y1 - y0) * frac * ppm, 6, 80))
    gx = ((np.arange(nx) + 0.5) / nx - 0.5) * (x1 - x0) * frac + (x0 + x1) / 2
    gy = ((np.arange(ny) + 0.5) / ny - 0.5) * (y1 - y0) * frac + (y0 + y1) / 2
    uu, vv = np.meshgrid(gx, gy)
    mm = np.c_[uu.ravel(), vv.ravel()]
    px = cardread.apply_h(h, mm)
    vals = np.stack([ndimage.map_coordinates(rad[..., ch], [px[:, 1], px[:, 0]], order=1, mode="nearest")
                     for ch in range(3)], axis=1)
    return vals.mean(axis=0), vals.std(axis=0), mm


def sample_points_mm(rect, frac: float = 0.5, n: int = 24) -> np.ndarray:
    """An even grid over the middle `frac` of a rectangle (used by the tests to work out what a
    perfect reading of that area would be)."""
    x0, y0, x1, y1 = rect
    g = ((np.arange(n) + 0.5) / n - 0.5) * frac
    uu, vv = np.meshgrid(g * (x1 - x0) + (x0 + x1) / 2, g * (y1 - y0) + (y0 + y1) / 2)
    return np.c_[uu.ravel(), vv.ravel()]


def _surround(rad: np.ndarray, h: np.ndarray, size, ring=(5.0, 8.0)) -> tuple[np.ndarray, int]:
    """Light in a band `ring` millimetres outside the panel: what reaches the camera where nothing should."""
    w, hgt = size
    pts = []
    for d in np.arange(ring[0], ring[1] + 0.01, 1.0):
        xs, ys = np.arange(-d, w + d, 1.0), np.arange(-d, hgt + d, 1.0)
        pts += [np.c_[xs, np.full_like(xs, -d)], np.c_[xs, np.full_like(xs, hgt + d)],
                np.c_[np.full_like(ys, -d), ys], np.c_[np.full_like(ys, w + d), ys]]
    px = cardread.apply_h(h, np.vstack(pts))
    ok = (px[:, 0] >= 0) & (px[:, 0] <= rad.shape[1] - 1) & (px[:, 1] >= 0) & (px[:, 1] <= rad.shape[0] - 1)
    if ok.sum() < 20:
        return np.zeros(3), 0
    px = px[ok]
    vals = np.stack([ndimage.map_coordinates(rad[..., ch], [px[:, 1], px[:, 0]], order=1) for ch in range(3)], axis=1)
    return np.median(vals, axis=0), int(ok.sum())


def _poses(quad: np.ndarray, size) -> list:
    """The eight ways a w x h picture can sit on a four-cornered outline: (matrix mm -> pixel, quarter turns, mirrored)."""
    w, hgt = size
    src = np.array([(0, 0), (w, 0), (w, hgt), (0, hgt)], dtype=np.float64)
    out = []
    for mirrored, q in ((False, quad), (True, quad[::-1])):
        for rot in range(4):
            try:
                out.append((cardread.homography(src, np.roll(q, -rot, axis=0)), rot, mirrored))
            except np.linalg.LinAlgError:
                pass
    return out


def read_proof(frames, layout: dict, flat_frames=None, corners=None, frac: float = 0.5) -> dict:
    """frames / flat_frames: lists of (linear image, exposure seconds) of the lit print and of the bare
    backlight, camera not moved between them. corners: optional pixel positions of the picture's
    top-left, top-right, bottom-right and bottom-left corners, for when the outline cannot be found
    (for example a print with a frame). Returns a results dict; see write_csv for what is reported."""
    rad = cardread.merge_exposures(frames)
    size = layout["panel_mm"]
    patches = layout["patches"]
    target_lab = np.array([p["lab"] for p in patches])
    notes = []
    if corners is not None:
        q = np.asarray(corners, dtype=np.float64)
        src = np.array([(0, 0), (size[0], 0), (size[0], size[1]), (0, size[1])], dtype=np.float64)
        h, rot, mirrored, score = cardread.homography(src, q), 0, False, None
        outline = "corners given by hand"
    else:
        quad = find_panel(rad)
        best = None
        for hh, r, m in _poses(quad, size):
            ppm = math.sqrt(_poly_area(quad) / (size[0] * size[1]))
            lum = np.array([_sample(rad, hh, p["rect_mm"], frac, ppm / 2)[0] @ LUMA for p in patches])
            lstar = np.cbrt(np.maximum(lum, 0) / max(lum.max(), 1e-12))
            sc = float(np.corrcoef(lstar, target_lab[:, 0])[0, 1])
            if best is None or sc > best[0]:
                best = (sc, hh, r, m)
        score, h, rot, mirrored = best
        outline = "found automatically"
        if score < 0.8:
            notes.append(f"the patches match the layout poorly (correlation {score:.2f}): check the outline "
                         "found is the picture, or give the corners by hand")
        if mirrored:
            notes.append("the picture reads mirrored: the print was photographed from its back")
    edge = cardread.apply_h(h, np.array([(0, 0), (size[0], 0), (size[0], size[1]), (0, size[1])], dtype=np.float64))
    ppm = math.sqrt(_poly_area(edge) / (size[0] * size[1]))
    val, spread = map(np.array, zip(*[_sample(rad, h, p["rect_mm"], frac, ppm)[:2] for p in patches]))
    zero, nzero = _surround(rad, h, size)
    if not nzero:
        notes.append("no dark surround in the photo: zero level taken as 0")
    is_white = np.array([p["name"].startswith("white") for p in patches])
    if flat_frames:
        flat = cardread.merge_exposures(flat_frames)
        flat = np.stack([ndimage.gaussian_filter(flat[..., ch], 6.0) for ch in range(3)], axis=2)
        open_ = np.array([_sample(flat, h, p["rect_mm"], frac, ppm)[0] for p in patches])
        basis = "photo of the bare backlight"
    else:
        open_ = np.repeat(np.maximum(val[is_white].mean(axis=0, keepdims=True), 1e-12), len(patches), axis=0) + zero
        basis = "NO photo of the bare backlight: values are relative to the print's white patch, uneven light not corrected"
        notes.append("no bare-backlight photo: T is relative to the white patch, not to the backlight")
    den = np.maximum(open_ - zero, 1e-12)
    t = (val - zero) / den
    return summarise(t, spread / den, layout, (zero / np.maximum(open_.mean(axis=0), 1e-12)).tolist(), basis,
                     outline, rot, mirrored, score, edge, ppm, h, notes)


def summarise(t: np.ndarray, noise: np.ndarray, layout: dict, zero_level, basis: str, outline: str, rot, mirrored,
              score, edge: np.ndarray, ppm: float, h: np.ndarray, notes: list) -> dict:
    """From the share of the backlight each patch lets through to the figures reported for a proof print.
    Shared by read_proof (fixed phone) and handheld.read_proof."""
    patches = layout["patches"]
    target_lab = np.array([p["lab"] for p in patches])
    is_white = np.array([p["name"].startswith("white") for p in patches])
    white = np.maximum(t[is_white].mean(axis=0), 1e-12)
    lab = colour.linear_to_lab(np.clip(t / white, 0, None))
    de = colour.delta_e2000(lab, target_lab)
    lum = t @ LUMA
    dark = float(lum.min())
    return {
        "ids": [p["id"] for p in patches], "T": t.tolist(), "noise": noise.tolist(),
        "lab": lab.tolist(), "target_lab": target_lab.tolist(), "dE00": de.tolist(),
        "white_T": white.tolist(), "white_patches_differ": float(np.abs(np.diff(lum[is_white])).max() / lum[is_white].mean())
        if is_white.sum() > 1 else 0.0,
        "contrast": float(lum.max() / dark) if dark > 0 else float("inf"),
        "brightest": patches[int(np.argmax(lum))]["id"], "darkest": patches[int(np.argmin(lum))]["id"],
        "dE00_mean": float(de.mean()), "dE00_p95": float(np.percentile(de, 95)), "dE00_max": float(de.max()),
        "zero_level": list(zero_level), "open_basis": basis,
        "outline": outline, "quarter_turns": rot, "mirrored": mirrored, "match": score,
        "corners_px": np.asarray(edge).round(2).tolist(), "px_per_mm": round(ppm, 2), "pose": np.asarray(h).tolist(), "notes": notes,
    }


def write_csv(res: dict, layout: dict, path, meta: dict | None = None) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        for k, v in (meta or {}).items():
            fh.write(f"# {k}: {v}\n")
        fh.write(f"# layout: {layout.get('image', '')}, panel {layout['panel_mm'][0]} x {layout['panel_mm'][1]} mm\n")
        fh.write(f"# reference light: {res['open_basis']}\n")
        fh.write(f"# zero level (fraction of open, from the dark surround): {[round(v, 6) for v in res['zero_level']]}\n")
        fh.write(f"# outline: {res['outline']}; quarter turns {res['quarter_turns']}; mirrored {res['mirrored']}\n")
        fh.write(f"# contrast (brightest patch {res['brightest']} / darkest {res['darkest']}, luminance): {res['contrast']:.1f}\n")
        fh.write(f"# colour difference from target, CIEDE2000, against the print's own white patch: "
                 f"mean {res['dE00_mean']:.2f}, 95th percentile {res['dE00_p95']:.2f}, max {res['dE00_max']:.2f}\n")
        fh.write(f"# the two white patches differ by {res['white_patches_differ']:.1%} in luminance\n")
        for n in res["notes"]:
            fh.write(f"# NOTE: {n}\n")
        w = csv.writer(fh)
        w.writerow(["patch", "name", "target_sR", "target_sG", "target_sB", "T_red", "T_green", "T_blue",
                    "noise_red", "noise_green", "noise_blue", "L", "a", "b", "target_L", "target_a", "target_b", "dE00"])
        for i, p in enumerate(layout["patches"]):
            w.writerow([p["id"], p["name"], *p["srgb"], *[f"{x:.5f}" for x in res["T"][i]],
                        *[f"{x:.5f}" for x in res["noise"][i]], *[f"{x:.2f}" for x in res["lab"][i]],
                        *[f"{x:.2f}" for x in res["target_lab"][i]], f"{res['dE00'][i]:.2f}"])


def read_csv(path) -> dict:
    out = {}
    with open(path, encoding="utf-8") as fh:
        for r in csv.DictReader(line for line in fh if not line.startswith("#")):
            out[r["patch"]] = {"T": [float(r["T_red"]), float(r["T_green"]), float(r["T_blue"])],
                               "lab": [float(r["L"]), float(r["a"]), float(r["b"])], "dE00": float(r["dE00"])}
    return out


def summary_line(res: dict) -> str:
    return (f"contrast {res['contrast']:.1f}:1 ({res['brightest']} / {res['darkest']}); colour difference from target "
            f"mean {res['dE00_mean']:.2f}, 95th pct {res['dE00_p95']:.2f}; white patch lets through "
            f"{np.round(res['white_T'], 4).tolist()} of the backlight; zero level {np.round(res['zero_level'], 5).tolist()}")


# ---------------------------------------------------------------- computer-generated photos for testing
def synthesize(t_map: np.ndarray, panel_mm, exposures=(1 / 2000, 1 / 250, 1 / 30), px_per_mm: float = 9.0,
               tilt: float = 0.06, falloff: float = 0.18, flare: float = 0.004, noise: float = 0.002,
               seed: int = 1, bare: bool = False):
    """A fake photo set of a lit print lying on a masked backlight. t_map[row, col, band] is how much
    light each generator pixel lets through, in the viewer's orientation. The surround is black.
    bare=True gives the backlight alone. Same fake camera as the card tests. Returns [(image, exposure)]."""
    rng = np.random.default_rng(seed)
    sx, sy = panel_mm
    uu, vv = cardread.scene_grid(sx, sy, px_per_mm)
    scene = np.zeros(uu.shape + (3,))
    if bare:
        scene[:] = 1.0
    else:
        ny, nx = t_map.shape[:2]
        inside = (uu >= 0) & (uu < sx) & (vv >= 0) & (vv < sy)
        i = np.clip((uu / sx * nx).astype(int), 0, nx - 1)
        j = np.clip((vv / sy * ny).astype(int), 0, ny - 1)
        scene[inside] = t_map[j[inside], i[inside]]
    return cardread.shoot(scene, uu, vv, sx, sy, exposures, px_per_mm, tilt, falloff, flare, noise, rng)
