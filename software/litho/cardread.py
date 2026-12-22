"""Read a swatch card from photographs taken over the backlight.

Written 1 Dec 2026 by Claude Fable 5.2 for PROJECT-PLAN.md part B (phone-photo method).
Tested only on computer-generated photos (tests/test_pipeline.py); no real photo exists yet.

What it does
  1. loads one or more exposures of the same scene as LINEAR light values
  2. merges them, so the bare backlight and the darkest cell are both measured
  3. finds the four open cells (the locators) and works out where every cell is
  4. reads the middle of each cell and reports how much of the backlight gets through,
     band by band: T = (cell - zero) / (open - zero)
     "open" comes from a photo of the bare backlight if one is given, otherwise from the
     four open cells; "zero" comes from the foil-covered cell if it was covered.

Added 20 Dec 2026 by Claude Fable 5.2: no foil squares were made for cards 1a, 1b and 1c, so
"zero" can also come from the mask band just outside the card (zero="surround", the same idea
litho/proof.py already uses for the proof prints), or be given as a fraction of the open level.
Tested on computer-generated photos only (tests/test_pipeline.py).
"""
from __future__ import annotations

import csv
from pathlib import Path

import numpy as np
from scipy import ndimage

from . import cards

RAW_EXT = {".dng", ".nef", ".cr2", ".cr3", ".arw", ".raf", ".orf", ".rw2"}


def load_linear(path) -> tuple[np.ndarray, float | None, str]:
    """Returns (image HxWx3 float, linear, 0-1), exposure time in seconds if known, note."""
    path = Path(path)
    if path.suffix.lower() in RAW_EXT:
        try:
            import rawpy
        except ImportError as e:
            raise RuntimeError("Raw photos need the 'rawpy' package (not installed).") from e
        with rawpy.imread(str(path)) as raw:
            try:
                img = bayer_to_bands(raw.raw_image_visible, raw.raw_pattern, raw.color_desc.decode(),
                                     raw.black_level_per_channel, raw.white_level)
                # The picture is left as the sensor saw it. Until 20 Dec 2026 it was turned by the file's
                # orientation code; a phone lying flat can write a different code from one photo to the next,
                # which would turn one photo of a set against the others. Nothing downstream needs it upright:
                # the card and proof readers work out the rotation themselves.
                note = "raw sensor values, black level removed, camera bands, no white balance, sensor orientation"
            except ValueError as e:                       # not a plain red-green-blue 2x2 sensor: let LibRaw do it
                img = libraw_linear(raw)
                note = f"raw via LibRaw ({e}), camera bands, no white balance"
        return img, _exif_exposure(path), note
    from PIL import Image
    im = Image.open(path)
    arr = np.asarray(im)
    t = _exif_exposure(path)
    if arr.dtype == np.uint16:
        a = arr.astype(np.float64) / 65535.0
        return (a if a.ndim == 3 else np.repeat(a[..., None], 3, 2))[..., :3], t, "16-bit file, assumed linear"
    from . import colour
    a = np.asarray(im.convert("RGB")).astype(np.float64) / 255.0
    return colour.srgb_to_linear(a), t, "8-bit file: the phone has already processed it, so treat results as rough"


def bayer_to_bands(sensor, pattern, desc: str, black, white, black_pos=None) -> np.ndarray:
    """Raw sensor values -> HxWx3 linear light, 0 to 1, at half size. Each 2x2 block of the sensor gives one red,
    one blue and the mean of its two greens; value = (raw - black) / (white - black). Nothing else is done to
    the numbers. Added 13 Dec 2026 (Claude Fable 5.2) to replace LibRaw's processing in load_linear: by default
    LibRaw resets its white level to the frame's own brightest pixel when that pixel lies between 75% and 100%
    of full scale (adjust_maximum_thr), which would rescale a nearly full bare-backlight frame against the
    others by up to a third. Checked on made-up sensor data only (tests/test_rawcheck.py); no real raw file yet."""
    pattern = np.asarray(pattern)
    if pattern.shape != (2, 2):
        raise ValueError(f"sensor pattern is {pattern.shape}, not 2x2")
    names = [desc[i] for i in pattern.ravel()]
    if sorted(names) != ["B", "G", "G", "R"]:
        raise ValueError(f"sensor colours are {''.join(names)}, not red, two greens and blue")
    a = np.asarray(sensor)
    h, w = a.shape[0] - a.shape[0] % 2, a.shape[1] - a.shape[1] % 2
    out = np.zeros((h // 2, w // 2, 3))
    white = float(white)
    for k, ((dy, dx), idx, nm) in enumerate(zip(((0, 0), (0, 1), (1, 0), (1, 1)), pattern.ravel(), names)):
        b = float(black_pos[k]) if black_pos is not None else float(black[idx])   # black_pos: by place in the 2x2 block
        plane = (a[dy:h:2, dx:w:2].astype(np.float64) - b) / (white - b)
        out[..., "RGB".index(nm)] += plane * (0.5 if nm == "G" else 1.0)
    return out


def apply_flip(img: np.ndarray, flip: int) -> np.ndarray:
    """Turn the picture the way the raw file's orientation code says (LibRaw: 3 = 180, 5 = 90 anticlockwise, 6 = 90 clockwise)."""
    return {3: lambda x: np.rot90(x, 2), 5: lambda x: np.rot90(x, 1), 6: lambda x: np.rot90(x, 3)}.get(int(flip), lambda x: x)(img)


def libraw_linear(raw, adjust_maximum_thr: float = 0.0) -> np.ndarray:
    """LibRaw's own linear output at half size, with its white-level adjustment switched off by default.
    Used as the fallback for unusual sensors and as a cross-check on bayer_to_bands."""
    import rawpy
    img = raw.postprocess(gamma=(1, 1), no_auto_bright=True, output_bps=16, use_camera_wb=False,
                          user_wb=[1, 1, 1, 1], output_color=rawpy.ColorSpace.raw,
                          demosaic_algorithm=rawpy.DemosaicAlgorithm.LINEAR, half_size=True,
                          adjust_maximum_thr=adjust_maximum_thr)
    return img.astype(np.float64) / 65535.0


def tiff_tags(path, wanted=(0x829A, 0x8827, 0x0110)) -> dict:
    """The wanted tags from a TIFF-based file (DNG and most raw formats), read from the first directory and
    from its Exif directory: {tag: number, tuple of numbers, or text}. {} if the file is not TIFF-based or
    cannot be read. Added 20 Dec 2026 (Claude Fable 5.2): PIL cannot open the Pixel 7 Pro's DNG files
    ("cannot identify image file"), so the shutter time and ISO in them were being missed."""
    import struct
    sizes = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 7: 1, 9: 4, 10: 8, 11: 4, 12: 8}
    out = {}
    try:
        with open(path, "rb") as fh:
            head = fh.read(8)
            if len(head) < 8 or head[:2] not in (b"II", b"MM"):
                return {}
            e = "<" if head[:2] == b"II" else ">"
            if struct.unpack(e + "H", head[2:4])[0] != 42:
                return {}
            fh.seek(0, 2)
            fsize = fh.tell()

            def value(typ, count, raw4):
                n = sizes.get(typ)
                if n is None or count < 1 or count > 64:
                    return None
                if n * count <= 4:
                    data = raw4[:n * count]
                else:
                    off = struct.unpack(e + "I", raw4)[0]
                    if off + n * count > fsize:
                        return None
                    fh.seek(off)
                    data = fh.read(n * count)
                if typ == 2:
                    return data.split(b"\0")[0].decode("ascii", "replace").strip()
                if typ in (5, 10):
                    f = "I" if typ == 5 else "i"
                    v = [struct.unpack(e + f + f, data[i * 8:i * 8 + 8]) for i in range(count)]
                    v = [a / b if b else None for a, b in v]
                else:
                    f = {1: "B", 3: "H", 4: "I", 7: "B", 9: "i", 11: "f", 12: "d"}[typ]
                    v = list(struct.unpack(e + f * count, data))
                return v[0] if count == 1 else tuple(v)

            def directory(off):
                if not (8 <= off <= fsize - 2):
                    return {}
                fh.seek(off)
                n = struct.unpack(e + "H", fh.read(2))[0]
                if n > 512:
                    return {}
                ents = fh.read(12 * n)
                found = {}
                for i in range(len(ents) // 12):
                    tag, typ, count = struct.unpack(e + "HHI", ents[i * 12:i * 12 + 8])
                    if tag in wanted or tag == 0x8769:
                        found[tag] = (typ, count, ents[i * 12 + 8:i * 12 + 12])
                return found

            first = directory(struct.unpack(e + "I", head[4:8])[0])
            exif = {}
            if 0x8769 in first:
                ptr = value(*first[0x8769])
                if isinstance(ptr, int):
                    exif = directory(ptr)
            for src in (first, exif):                       # the Exif directory wins where both have a tag
                for tag, ent in src.items():
                    if tag in wanted:
                        v = value(*ent)
                        if v is not None:
                            out[tag] = v
    except (OSError, struct.error, ValueError):
        return {}
    return out


def _exif_tag(path, tag: int):
    v = tiff_tags(path, (tag,)).get(tag)
    if v is not None:
        return v
    try:
        from PIL import Image
        ex = Image.open(path).getexif()
        return ex.get_ifd(0x8769).get(tag) or ex.get(tag)
    except Exception:
        return None


def _exif_exposure(path) -> float | None:
    v = _exif_tag(path, 0x829A)
    try:
        return float(v) if v else None
    except (TypeError, ValueError):
        return None


def exif_iso(path) -> float | None:
    v = _exif_tag(path, 0x8827)
    try:
        return float(v[0] if isinstance(v, (tuple, list)) else v) if v else None
    except (TypeError, ValueError):
        return None


def exif_model(path) -> str | None:
    """The camera model the file names (TIFF tag 0x0110), if any."""
    v = _exif_tag(path, 0x0110)
    return str(v).strip() if v else None


def dng_extras(path) -> dict:
    """What a DNG says about its own sensor, read straight from the file: {"black": the black level at each
    of the four positions of the 2x2 sensor pattern (row by row), or None; "gain_maps": the lens-shading
    maps (GainMap opcodes of OpcodeList2), each a dict}. Empty values if the file has none.
    Added 20 Dec 2026 (Claude Fable 5.2). Why: the Pixel 7 Pro's raw files give a black level of 63.92
    where LibRaw reports 63, and they are not corrected for the lens, which lets through over four times
    less light at the corners than in the middle. The file carries the phone's own map of that. With the
    phone fixed, the bare-backlight photo cancels it; hand-held, the card sits at a different place in
    every photo, so the map has to be applied."""
    import struct
    out = {"black": None, "gain_maps": []}
    try:
        with open(path, "rb") as fh:
            head = fh.read(8)
            if len(head) < 8 or head[:2] not in (b"II", b"MM"):
                return out
            e = "<" if head[:2] == b"II" else ">"
            fh.seek(0, 2)
            fsize = fh.tell()

            def entries(off):
                if not (8 <= off <= fsize - 2):
                    return {}
                fh.seek(off)
                n = struct.unpack(e + "H", fh.read(2))[0]
                ents = fh.read(12 * min(n, 512))
                return {struct.unpack(e + "H", ents[i * 12:i * 12 + 2])[0]:
                        struct.unpack(e + "HI", ents[i * 12 + 2:i * 12 + 8]) + (ents[i * 12 + 8:i * 12 + 12],)
                        for i in range(len(ents) // 12)}

            def data(ent, size):
                typ, count, raw4 = ent
                if size <= 4:
                    return raw4[:size]
                off = struct.unpack(e + "I", raw4)[0]
                if off + size > fsize:
                    return b""
                fh.seek(off)
                return fh.read(size)

            dirs = [entries(struct.unpack(e + "I", head[4:8])[0])]
            if 330 in dirs[0]:                                           # sub-directories
                typ, count, raw4 = dirs[0][330]
                offs = struct.unpack(e + "I" * count, data(dirs[0][330], 4 * count)) if count <= 8 else ()
                dirs += [entries(o) for o in offs]
            for d in dirs:
                if 50714 in d and out["black"] is None:                  # BlackLevel
                    typ, count, _ = d[50714]
                    if count in (1, 4):
                        if typ == 5:
                            v = struct.unpack(e + "II" * count, data(d[50714], 8 * count))
                            vals = [v[i] / v[i + 1] for i in range(0, 2 * count, 2) if v[i + 1]]
                        elif typ in (3, 4):
                            f, n = ("H", 2) if typ == 3 else ("I", 4)
                            vals = list(struct.unpack(e + f * count, data(d[50714], n * count)))
                        else:
                            vals = []
                        if len(vals) == count:
                            out["black"] = [float(x) for x in (vals * 4 if count == 1 else vals)]
                if 51009 in d and not out["gain_maps"]:                  # OpcodeList2: always big-endian
                    blob = data(d[51009], d[51009][1])
                    if len(blob) < 4:
                        continue
                    pos = 4
                    for _ in range(struct.unpack(">I", blob[:4])[0]):
                        if pos + 16 > len(blob):
                            break
                        oid, _ver, _flags, psz = struct.unpack(">IIII", blob[pos:pos + 16])
                        par = blob[pos + 16:pos + 16 + psz]
                        pos += 16 + psz
                        if oid != 9 or len(par) < 76:
                            continue
                        top, left, bottom, right, plane, planes, rp, cp, mv, mh = struct.unpack(">10I", par[:40])
                        sv, sh, ov, oh = struct.unpack(">4d", par[40:72])
                        mp = struct.unpack(">I", par[72:76])[0]
                        if mp != 1 or len(par) < 76 + 4 * mv * mh:
                            continue
                        out["gain_maps"].append({"top": top, "left": left, "bottom": bottom, "right": right,
                                                 "pitch": (rp, cp), "spacing": (sv, sh), "origin": (ov, oh),
                                                 "map": np.array(struct.unpack(f">{mv * mh}f", par[76:76 + 4 * mv * mh])).reshape(mv, mh)})
    except (OSError, struct.error, ValueError):
        pass
    return out


def gain_planes(maps, shape) -> dict | None:
    """The lens-shading gain at every 2x2 block of a sensor of `shape` (rows, columns), for each of the four
    positions in the block: {(row offset, column offset): array}. None unless the file has one map for each
    position. A map point's place is given as a fraction of the picture's height and width (DNG GainMap)."""
    rows, cols = shape
    out = {}
    for g in maps:
        if tuple(g["pitch"]) != (2, 2) or g["top"] > 1 or g["left"] > 1:
            return None
        m = g["map"]
        r = (np.arange(g["top"], rows - rows % 2, 2) + 0.5) / rows
        c = (np.arange(g["left"], cols - cols % 2, 2) + 0.5) / cols
        y = np.clip((r - g["origin"][0]) / g["spacing"][0], 0, m.shape[0] - 1)
        x = np.clip((c - g["origin"][1]) / g["spacing"][1], 0, m.shape[1] - 1)
        yy, xx = np.meshgrid(y, x, indexing="ij")
        out[(g["top"], g["left"])] = ndimage.map_coordinates(m, [yy, xx], order=1, mode="nearest")
    return out if len(out) == 4 else None


def load_raw(path) -> dict:
    """One photo for hand-held reading (20 Dec 2026). Returns {"lin": HxWx3 linear sensor values, 0 to 1,
    black level removed, NOT corrected for the lens; "gain": HxWx3 lens-shading gain to multiply by after
    the stray-light level has been taken off (ones if the file has no map); "exposure", "iso", "model",
    "note"}. The picture is as the sensor saw it. Other file types go through load_linear, with gain 1."""
    path = Path(path)
    if path.suffix.lower() not in RAW_EXT:
        img, t, note = load_linear(path)
        return {"lin": img, "gain": np.ones_like(img), "exposure": t, "iso": exif_iso(path), "model": exif_model(path),
                "note": note + "; no lens-shading map", "shading": False}
    import rawpy
    ex = dng_extras(path)
    with rawpy.imread(str(path)) as raw:
        pattern, desc = np.asarray(raw.raw_pattern), raw.color_desc.decode()
        sensor = np.asarray(raw.raw_image_visible)
        black = list(raw.black_level_per_channel)
        black_pos = ex["black"] if ex["black"] and sensor.shape == np.asarray(raw.raw_image).shape else None
        lin = bayer_to_bands(sensor, pattern, desc, black, raw.white_level, black_pos=black_pos)
        gp = gain_planes(ex["gain_maps"], sensor.shape) if ex["gain_maps"] else None
        if gp is None:
            gain = np.ones_like(lin)
        else:
            gain = np.zeros_like(lin)
            for (dy, dx), idx in zip(((0, 0), (0, 1), (1, 0), (1, 1)), pattern.ravel()):
                nm = desc[idx]
                gain[..., "RGB".index(nm)] += gp[(dy, dx)][:lin.shape[0], :lin.shape[1]] * (0.5 if nm == "G" else 1.0)
    note = ("raw sensor values, camera bands, no white balance, sensor orientation; black level "
            + ("from the file's own tag " + str([round(b, 2) for b in black_pos]) if black_pos else f"as LibRaw gives it {black}")
            + ("; the file's lens-shading map is used" if gp is not None else "; NO lens-shading map in the file"))
    return {"lin": lin, "gain": gain, "exposure": _exif_exposure(path), "iso": exif_iso(path), "model": exif_model(path),
            "note": note, "shading": gp is not None}


def merge_exposures(frames, lo=0.02, hi=0.90) -> np.ndarray:
    """frames: list of (linear image, exposure seconds). Returns light per second, per pixel and band.
    Every pixel uses the exposures in which it is neither clipped nor lost in noise."""
    if len(frames) == 1:
        return frames[0][0] / (frames[0][1] or 1.0)
    num = np.zeros_like(frames[0][0])
    den = np.zeros(frames[0][0].shape[:2] + (1,))
    order = sorted(frames, key=lambda f: f[1])
    for img, t in order:
        peak = img.max(axis=2, keepdims=True)
        w = ((peak < hi) & (peak > lo)).astype(np.float64) * t     # longer exposures count more
        num += w * img / t
        den += w
    out = num / np.maximum(den, 1e-12)
    none = den[..., 0] == 0
    if none.any():
        short, long_ = order[0], order[-1]
        dark = none & (long_[0].max(axis=2) <= lo)
        out[dark] = (long_[0] / long_[1])[dark]
        bright = none & ~dark
        out[bright] = (short[0] / short[1])[bright]
    return out


def find_locators(rad: np.ndarray) -> np.ndarray:
    """Centres (x, y in pixels) of the four open cells: the brightest roughly square blobs of similar size."""
    lum = ndimage.gaussian_filter(rad.mean(axis=2), 2.0)
    lab, n = ndimage.label(lum > 0.45 * np.percentile(lum, 99.9))
    if n < 4:
        raise RuntimeError(f"found {n} bright areas, need the 4 open cells. Mask the backlight around the card.")
    idx = np.arange(1, n + 1)
    area = ndimage.sum(np.ones_like(lum), lab, idx)
    sl = ndimage.find_objects(lab)
    mean = ndimage.mean(lum, lab, idx)
    cand = []
    for i, a, m, s in zip(idx, area, mean, sl):
        hgt, wid = s[0].stop - s[0].start, s[1].stop - s[1].start
        if a >= 100 and 0.5 < hgt / wid < 2.0 and a / (hgt * wid) > 0.6:
            cand.append((m, a, i))
    cand.sort(reverse=True)                      # the open cells are brighter than any plastic cell
    top = cand[:4]
    if len(top) < 4 or max(t[1] for t in top) / min(t[1] for t in top) > 2.0:
        raise RuntimeError("could not find four open cells of similar size; mask the backlight around the "
                           "card, or give the corners by hand")
    cen = ndimage.center_of_mass(lum, lab, [i for _, _, i in top])
    return np.array([(c[1], c[0]) for c in cen])


def homography(src: np.ndarray, dst: np.ndarray) -> np.ndarray:
    """3x3 matrix taking src points to dst points (4 pairs)."""
    a, b = [], []
    for (x, y), (u, v) in zip(src, dst):
        a.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); b.append(u)
        a.append([0, 0, 0, x, y, 1, -v * x, -v * y]); b.append(v)
    h = np.linalg.solve(np.array(a, dtype=np.float64), np.array(b, dtype=np.float64))
    return np.append(h, 1.0).reshape(3, 3)


def apply_h(h: np.ndarray, pts: np.ndarray) -> np.ndarray:
    p = np.c_[pts, np.ones(len(pts))] @ h.T
    return p[:, :2] / p[:, 2:3]


def locator_view_mm(card: dict) -> np.ndarray:
    out = []
    for name in card["locators"]:
        r, c = "ABCDEFGHIJ".index(name[0]), int(name[1:]) - 1
        u0, v0 = cards.cell_origin_view((r, c))
        out.append((u0 + cards.CELL / 2, v0 + cards.CELL / 2))
    return np.array(out)


def solve_pose(pts: np.ndarray, card: dict) -> np.ndarray:
    """Match the four found blobs to the card's locators (which form a lopsided shape, so only one
    of the four rotations fits) and return the view-mm -> pixel matrix."""
    cen = pts.mean(axis=0)
    cyc = pts[np.argsort(np.arctan2(pts[:, 1] - cen[1], pts[:, 0] - cen[0]))]     # clockwise on screen
    src = locator_view_mm(card)
    sx, sy = cards.size(card["ncols"], card["nrows"])
    corners = np.array([(0, 0), (sx, 0), (sx, sy), (0, sy)], dtype=np.float64)
    best = None
    for rot in range(4):
        try:
            h = homography(src, np.roll(cyc, -rot, axis=0))
        except np.linalg.LinAlgError:
            continue
        q = apply_h(h, corners)
        e = [np.linalg.norm(q[(i + 1) % 4] - q[i]) for i in range(4)]            # top, right, bottom, left
        a1, a2 = q[1] - q[0], q[3] - q[0]
        cross = a1[0] * a2[1] - a1[1] * a2[0]
        if min(e) <= 0 or cross <= 0:                                             # mirrored: card is upside down
            continue
        cost = abs(np.log(e[0] / e[2])) + abs(np.log(e[1] / e[3])) + abs(np.log((e[0] / e[3]) / (sx / sy)))
        if best is None or cost < best[0]:
            best = (cost, h)
    if best is None:
        raise RuntimeError("the open cells do not match the card layout: is the bed side facing the camera?")
    return best[1]


def pose_candidates(pts: np.ndarray, card: dict) -> list:
    """Every way the four bright areas found can be the card's four open cells, the card lying either way
    up: [(misfit, view-mm -> pixel matrix, mirrored)], best first. mirrored is True when the card's top side
    faces the camera, so the layout is seen as in a mirror. The misfit is how far the card's outline is from
    a rectangle of the right proportions; it cannot always tell the two ways up apart, because a mirrored
    layout fits as a slanted card, so the caller must also look at the picture (handheld.locate).
    Added 20 Dec 2026: the author's first card photo had the flat (bed) side down."""
    sx, sy = cards.size(card["ncols"], card["nrows"])
    cen = pts.mean(axis=0)
    cyc = pts[np.argsort(np.arctan2(pts[:, 1] - cen[1], pts[:, 0] - cen[0]))]     # clockwise on screen
    corners = np.array([(0, 0), (sx, 0), (sx, sy), (0, sy)], dtype=np.float64)
    flip = np.array([[-1.0, 0.0, sx], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]])           # u -> sx - u
    src0 = locator_view_mm(card)
    out = []
    for mirrored in (False, True):
        src = np.c_[sx - src0[:, 0], src0[:, 1]][::-1] if mirrored else src0
        for rot in range(4):
            try:
                h = homography(src, np.roll(cyc, -rot, axis=0))
            except np.linalg.LinAlgError:
                continue
            q = apply_h(h, corners)
            d = [q[(i + 1) % 4] - q[i] for i in range(4)]
            e = [np.linalg.norm(v) for v in d]
            if min(e) <= 0 or d[0][0] * (-d[3][1]) - d[0][1] * (-d[3][0]) <= 0:
                continue
            skew = max(abs(float(np.dot(d[i], d[(i + 1) % 4]))) / (e[i] * e[(i + 1) % 4]) for i in range(4))
            cost = abs(np.log(e[0] / e[2])) + abs(np.log(e[1] / e[3])) + abs(np.log((e[0] / e[3]) / (sx / sy))) + skew
            out.append((float(cost), h @ flip if mirrored else h, mirrored))
    return sorted(out, key=lambda c: c[0])


def sample(rad: np.ndarray, h: np.ndarray, card: dict, frac: float = 0.5, n: int = 15) -> dict:
    """Median light in the middle `frac` of every cell: {cell name: (rgb, spread)}."""
    g = (np.arange(n) + 0.5) / n - 0.5
    du, dv = np.meshgrid(g * cards.CELL * frac, g * cards.CELL * frac)
    out = {}
    for cell in card["cells"]:
        u0, v0 = cards.cell_origin_view(cell)
        pts = np.c_[(u0 + cards.CELL / 2 + du).ravel(), (v0 + cards.CELL / 2 + dv).ravel()]
        if cell.black and cell.black["pattern"] == "half":        # read the dark half only
            pts[:, 0 if cell.black["arg"] == "v" else 1] += cards.CELL / 4
            pts = pts[::2]
        px = apply_h(h, pts)
        vals = np.stack([ndimage.map_coordinates(rad[..., ch], [px[:, 1], px[:, 0]], order=1, mode="nearest")
                         for ch in range(3)], axis=1)
        med = np.median(vals, axis=0)
        out[cell.name] = (med, np.median(np.abs(vals - med), axis=0) * 1.4826)
    return out


def surround(rad: np.ndarray, h: np.ndarray, size, ring=(5.0, 8.0)) -> dict:
    """Light in a band `ring` millimetres outside each edge of an sx x sy mm print (the middle 80% of the
    edge): what reaches the camera where the mask is. Returns {side: (median rgb or None, points used)}."""
    w, hgt = size
    ds = np.arange(ring[0], ring[1] + 0.01, 1.0)
    xs, ys = np.arange(0.1 * w, 0.9 * w + 0.01, 1.0), np.arange(0.1 * hgt, 0.9 * hgt + 0.01, 1.0)
    sides = {"top": [np.c_[xs, np.full_like(xs, -d)] for d in ds],
             "bottom": [np.c_[xs, np.full_like(xs, hgt + d)] for d in ds],
             "left": [np.c_[np.full_like(ys, -d), ys] for d in ds],
             "right": [np.c_[np.full_like(ys, w + d), ys] for d in ds]}
    out = {}
    for name, pts in sides.items():
        px = apply_h(h, np.vstack(pts))
        ok = (px[:, 0] >= 0) & (px[:, 0] <= rad.shape[1] - 1) & (px[:, 1] >= 0) & (px[:, 1] <= rad.shape[0] - 1)
        if ok.sum() < 20:
            out[name] = (None, int(ok.sum()))
            continue
        px = px[ok]
        vals = np.stack([ndimage.map_coordinates(rad[..., ch], [px[:, 1], px[:, 0]], order=1) for ch in range(3)], axis=1)
        out[name] = (np.median(vals, axis=0), int(ok.sum()))
    return out


BAND_MAX = 0.05     # a mask-band side brighter than this share of the open level is not mask


def read_card(frames, card: dict, flat_frames=None, foil_covered: bool = True, corners=None, zero="foil") -> dict:
    """frames / flat_frames: lists of (linear image, exposure seconds). corners: optional pixel centres of
    the locator cells in the card's order, if automatic finding fails. Returns a results dict.

    zero: where the stray-light level comes from. "foil": the foil-covered cell (needs foil_covered);
    "surround": the mask band outside the card; "none": taken as 0; or three numbers, the stray light
    as a fraction of the mean open level (for a figure measured another way)."""
    rad = merge_exposures(frames)
    h = solve_pose(np.asarray(corners, dtype=np.float64), card) if corners is not None else solve_pose(find_locators(rad), card)
    raw = sample(rad, h, card)
    names = [c.name for c in card["cells"]]
    val = np.array([raw[n][0] for n in names])
    spread = np.array([raw[n][1] for n in names])
    holes = [i for i, c in enumerate(card["cells"]) if not c.stack]
    foil = [i for i, c in enumerate(card["cells"]) if c.label == "FOIL"]
    mode = zero
    if isinstance(mode, str) and mode == "foil" and not (foil and foil_covered):
        mode = "none"
    if flat_frames:
        flat = merge_exposures(flat_frames)
        flat = np.stack([ndimage.gaussian_filter(flat[..., ch], 6.0) for ch in range(3)], axis=2)
        fl = sample(flat, h, card)
        open_ = np.array([fl[n][0] for n in names])
        basis = "photo of the bare backlight"
    else:                                              # a tilted plane through the open cells, in log light
        uv = np.array([cards.cell_origin_view(card["cells"][i]) for i in holes])
        a = np.c_[np.ones(len(holes)), uv]
        coef, *_ = np.linalg.lstsq(a, np.log(np.maximum(val[holes], 1e-12)), rcond=None)
        alluv = np.array([cards.cell_origin_view(c) for c in card["cells"]])
        open_ = np.exp(np.c_[np.ones(len(names)), alluv] @ coef)
        basis = "the open cells only (no photo of the bare backlight)"
    mean_open = np.maximum(open_.mean(axis=0), 1e-12)
    sur = surround(rad, h, cards.size(card["ncols"], card["nrows"]))
    sur_frac = {k: (None if v[0] is None else (v[0] / mean_open).tolist()) for k, v in sur.items()}
    zero_ref = mean_open
    if isinstance(mode, str) and mode == "foil":
        zero, zero_basis, zero_ref = val[foil[0]], "the foil-covered cell", np.maximum(open_[foil[0]], 1e-12)
    elif isinstance(mode, str) and mode == "surround":
        have = {k: np.asarray(v) for k, v in sur_frac.items() if v is not None}
        if have:
            lowest = min(v.mean() for v in have.values())
            kept = {k: v for k, v in have.items() if v.mean() <= max(3 * lowest, 0.005) and v.mean() < BAND_MAX}
        else:
            kept = {}
        if kept:                                              # a side showing bare light is left out
            zero = np.median(np.array(list(kept.values())), axis=0) * mean_open
            zero_basis = "the mask band outside the card (sides used: " + ", ".join(kept) + ")"
        elif have:
            zero, zero_basis = np.zeros(3), "taken as 0: the band outside the card is lit on every side (no mask?)"
        else:
            zero, zero_basis = np.zeros(3), "taken as 0: no mask band inside the photo"
    elif isinstance(mode, str):
        zero, zero_basis = np.zeros(3), "taken as 0 (no foil, nothing subtracted)"
    else:
        zero = np.asarray(mode, dtype=np.float64) * mean_open
        zero_basis = "given: a fraction of the mean open level"
    t = (val - zero) / np.maximum(open_ - zero, 1e-12)
    raw_frac = val / np.maximum(open_, 1e-12)                       # before any zero is taken off
    darkest = [(names[i], raw_frac[i].tolist()) for i in np.argsort(raw_frac.mean(axis=1))[:3]]
    res = {"T": {n: t[i].tolist() for i, n in enumerate(names)},
           "noise": {n: (spread[i] / np.maximum(open_[i] - zero, 1e-12)).tolist() for i, n in enumerate(names)},
           "open_check": {names[i]: t[i].tolist() for i in holes},
           "zero_level": (zero / zero_ref).tolist(), "zero_basis": zero_basis,
           "surround": sur_frac, "darkest_raw": darkest,
           "open_basis": basis, "pose": h.tolist()}
    return res


def write_csv(res: dict, card: dict, path, meta: dict | None = None) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        for k, v in (meta or {}).items():
            fh.write(f"# {k}: {v}\n")
        fh.write(f"# open reference: {res['open_basis']}\n# zero level (fraction of open): {res['zero_level']}\n")
        if "zero_basis" in res:
            fh.write(f"# zero level from: {res['zero_basis']}\n")
            fh.write(f"# light in the mask band outside the card, fraction of the mean open level, by side: {res['surround']}\n")
        w = csv.writer(fh)
        w.writerow(["card", "cell", "label", "kind", "stack_bed_up", "K_layers", "K_pattern", "T_red", "T_green", "T_blue",
                    "noise_red", "noise_green", "noise_blue"])
        for c in card["cells"]:
            w.writerow([card["name"], c.name, c.label, c.kind, " ".join(f"{f}{n}" for f, n in c.stack) or "-",
                        c.black["layers"] if c.black else 0, c.black["pattern"] if c.black else "",
                        *[f"{x:.5f}" for x in res["T"][c.name]], *[f"{x:.5f}" for x in res["noise"][c.name]]])


def read_csv(path) -> dict:
    out = {}
    with open(path, encoding="utf-8") as fh:
        rows = csv.DictReader(line for line in fh if not line.startswith("#"))
        for r in rows:
            out[r["cell"]] = [float(r["T_red"]), float(r["T_green"]), float(r["T_blue"])]
    return out


# ---------------------------------------------------------------- computer-generated photos for testing
def synthesize(card: dict, t_true: dict, exposures=(1 / 2000, 1 / 250, 1 / 30), px_per_mm: float = 9.0,
               tilt: float = 0.06, falloff: float = 0.18, flare: float = 0.004, noise: float = 0.002,
               seed: int = 1, bare: bool = False, lattice_t=(0.3, 0.3, 0.3), foil: bool = True,
               gap_right: float = 0.0):
    """A fake photo set of the card on a backlight: uneven light, a tilted camera, blur, lens flare,
    sensor noise, clipping and 12-bit steps. t_true: {cell: [T_r, T_g, T_b]}. bare=True gives the
    backlight alone. foil=False leaves the FOIL cell uncovered. gap_right: millimetres of bare
    backlight showing beside the card's right edge (a mask piece out of place). Returns [(image, exposure)]."""
    rng = np.random.default_rng(seed)
    sx, sy = cards.size(card["ncols"], card["nrows"])
    uu, vv = scene_grid(sx, sy, px_per_mm)
    scene = np.zeros(uu.shape + (3,))
    if bare:
        scene[:] = 1.0
    else:
        inside = (uu >= 0) & (uu <= sx) & (vv >= 0) & (vv <= sy)
        scene[inside] = lattice_t
        for cell in card["cells"]:
            u0, v0 = cards.cell_origin_view(cell)
            m = (uu >= u0) & (uu < u0 + cards.CELL) & (vv >= v0) & (vv < v0 + cards.CELL)
            scene[m] = t_true[cell.name] if (cell.label != "FOIL" or not foil) else 0.0
        if gap_right > 0:
            scene[(uu > sx) & (uu <= sx + gap_right) & (vv >= 0) & (vv <= sy)] = 1.0
    return shoot(scene, uu, vv, sx, sy, exposures, px_per_mm, tilt, falloff, flare, noise, rng)


def scene_grid(sx: float, sy: float, px_per_mm: float, pad: float = 12.0):
    """Millimetre coordinates (u right, v down) of every pixel of a fake photo of an sx x sy mm object
    with `pad` mm of dark surround."""
    wpx, hpx = int((sx + 2 * pad) * px_per_mm), int((sy + 2 * pad) * px_per_mm)
    return np.meshgrid((np.arange(wpx) + 0.5) / px_per_mm - pad, (np.arange(hpx) + 0.5) / px_per_mm - pad)


def shoot(scene, uu, vv, sx, sy, exposures, px_per_mm, tilt, falloff, flare, noise, rng):
    """The fake camera shared by the card and proof-print tests. scene: how much light each point lets
    through (0 = masked). Adds an uneven, slightly warm backlight, blur, a tilted camera, lens flare,
    noise, clipping and 12-bit steps. Returns [(image, exposure)]."""
    hpx, wpx = uu.shape
    panel = 1 - falloff * (((uu - sx * 0.55) / sx) ** 2 + ((vv - sy * 0.45) / sy) ** 2)
    scene = scene * (panel[..., None] * np.array([1.0, 0.97, 0.9]))  # a slightly warm backlight
    scene = np.stack([ndimage.gaussian_filter(scene[..., ch], 0.3 * px_per_mm) for ch in range(3)], axis=2)
    # tilted camera: warp with a mild perspective
    hmat = np.array([[1.0, 0.03, 8.0], [-0.02, 1.0, 5.0], [tilt / wpx, tilt * 0.6 / hpx, 1.0]])
    yy, xx = np.mgrid[0:hpx, 0:wpx].astype(np.float64)
    src = apply_h(np.linalg.inv(hmat), np.c_[xx.ravel(), yy.ravel()])
    warped = np.stack([ndimage.map_coordinates(scene[..., ch], [src[:, 1], src[:, 0]], order=1, cval=0.0).reshape(hpx, wpx)
                       for ch in range(3)], axis=2)
    warped += flare * warped.mean(axis=(0, 1))                        # veiling glare
    frames = []
    full = 1 / (1.15 * exposures[0])                                  # the bare panel nearly fills the shortest exposure
    for t in exposures:
        img = warped * t * full
        img = img + rng.normal(0, 1, img.shape) * (noise + 0.01 * np.sqrt(np.maximum(img, 0)) * 0.3)
        frames.append((np.round(np.clip(img, 0, 1) * 4095) / 4095, t))
    return frames
