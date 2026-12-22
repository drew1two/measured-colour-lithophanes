"""Whole-picture check: each proof against the target, with both averaged over squares of 1, 2, 4 and 8 mm.
Same treatment as the patch reading: zero level off, light of the empty hole divided out, colours against the
print's own white patches. Written 21 Dec 2026 by Claude Fable 5.2 (the entry's judgement session). Run from `software\\`:

    python ..\\entry\\whole_picture_check.py

Writes `results\\proof_whole_picture_2026-12-21.csv` (proofs B and C), or `..._2026-12-22.csv` once proof D's photos
are named in PHOTOS_D below (B, C and D; B and C are read again from the same photos)."""
import json, sys
import numpy as np
from PIL import Image
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_entry_images as M
from litho import cardread, handheld, colour
from scipy import ndimage

RES = M.RES
DAY21 = "proof/final/IMG_20261221_%s.dng"
PHOTOS = {"B": [DAY21 % n for n in ("221705", "221950", "221955", "222000")], "C": [DAY21 % n for n in ("221807", "221833")]}
PHOTOS_D = ["proof/IMG_20261222_115855.dng", "proof/IMG_20261222_115856.dng"]   # proof D (paths under results\\); its empty-hole photos are M.PROOF_D_FLATS
if PHOTOS_D:
    PHOTOS["D"] = PHOTOS_D
OUT_CSV = "proof_whole_picture_2026-12-22.csv" if PHOTOS_D else "proof_whole_picture_2026-12-21.csv"
layout = json.load(open(RES / "proof" / "photo_proof.json"))
size = layout["panel_mm"]; K = size[0] / M.PICTURE_MM
N = 4                                           # samples per millimetre
yy, xx = np.mgrid[0:96 * N, 0:96 * N]
mm = np.c_[(xx.ravel() + 0.5) / N, (yy.ravel() + 0.5) / N]
units = mm * K
whites = [p["rect_mm"] for p in layout["patches"] if p["name"].startswith("white")]

def inner(rect, f=0.5):
    x0, y0, x1, y1 = rect; cx, cy, w, h = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) * f / 2, (y1 - y0) * f / 2
    return (units[:, 0] > cx - w) & (units[:, 0] < cx + w) & (units[:, 1] > cy - h) & (units[:, 1] < cy + h)
wmask = np.zeros(len(units), bool)
for r in whites: wmask |= inner(r)

tgt = colour.srgb_to_linear(np.asarray(Image.open(RES / "proof" / "photo_proof.png").convert("RGB"), dtype=np.float64) / 255.0)
def blocks(arr, b, px_per_mm, x0=2, y0=2, w=92, h=72):
    nx, ny = w // b, h // b; out = np.zeros((ny, nx, 3))
    for j in range(ny):
        for i in range(nx):
            a = arr[int(round((y0 + j * b) * px_per_mm)):int(round((y0 + (j + 1) * b) * px_per_mm)),
                    int(round((x0 + i * b) * px_per_mm)):int(round((x0 + (i + 1) * b) * px_per_mm))]
            out[j, i] = a.reshape(-1, 3).mean(axis=0)
    return out

def rel_map(name, path):
    ph = cardread.load_raw(str(RES / path))
    fields = M.proof_fields(name, layout)       # the empty hole as photographed with this proof
    res = handheld.read_proof([ph], layout, flats=None, picture_mm=M.PICTURE_MM, frame_mm=M.FRAME_MM, gap_mm=M.GAP_MM)
    e = res["photos"][0]; h, edge = e["h"], e["edge"]
    u_dir, v_dir = edge[1] - edge[0], edge[3] - edge[0]
    px = cardread.apply_h(h, units)
    val = M.sample(ph["lin"] * ph["gain"], px)
    z = np.array(e["zero_level"]) * val[wmask].mean(axis=0)
    shape = np.mean([handheld.field_on_print(f, units, u_dir, v_dir) for f in fields], axis=0)
    t = (val - z) / np.maximum(shape, 1e-9)
    return (t / t[wmask].mean(axis=0)).reshape(96 * N, 96 * N, 3), np.array(e["zero_level"])

rows = ["print,square_mm,squares,photos,dE00_mean,dE00_median,dE00_p95,dE00_mean_per_photo,lightness_print_minus_target"]
for name, ns in PHOTOS.items():
    maps = [rel_map(name, n)[0] for n in ns]
    mean = np.mean(maps, axis=0)
    for b in (1, 2, 4, 8):
        t_lab = colour.linear_to_lab(blocks(tgt, b, 1000 / 96).reshape(-1, 3))
        per = []
        for m in maps + [mean]:
            p_lab = colour.linear_to_lab(np.clip(blocks(m, b, N), 0, None).reshape(-1, 3))
            de = colour.delta_e2000(t_lab, p_lab); per.append((de.mean(), np.median(de), np.percentile(de, 95)))
        dl = colour.linear_to_lab(np.clip(blocks(mean, b, N), 0, None).reshape(-1, 3))[:, 0] - t_lab[:, 0]
        rows.append("%s,%d,%d,%d,%.2f,%.2f,%.2f,%s,%.1f" % (name, b, len(t_lab), len(ns), per[-1][0], per[-1][1], per[-1][2],
                                                           " ".join("%.2f" % p[0] for p in per[:-1]), dl.mean()))
        print(rows[-1])
short = lambda ps: " ".join(Path(p).stem.split("_")[-1] for p in ps)   # noqa: E731
head = ["# Whole picture against the target, both averaged over squares (photo area 92 x 72 mm; 88 x 72 mm for 8 mm squares)",
        "# B = Snapmaker's generator (photos " + short(PHOTOS["B"]) + "), C = this project's (photos " + short(PHOTOS["C"]) + "), all IMG_20261221_*.dng in results/proof/final",
        "# zero level off, light of the empty hole (223841, 223845) divided out, colours against the print's own white patches; CIEDE2000 with the camera's bands taken as sRGB",
        "# the print is placed by the outline the reader found; no other alignment"]
if "D" in PHOTOS:
    head[1:3] = ["# B = Snapmaker's generator (photos " + short(PHOTOS["B"]) + "), C = this project's with dot-mixing on (photos " + short(PHOTOS["C"])
                 + "), both IMG_20261221_*.dng in results/proof/final; D = this project's with dot-mixing off (" + " ".join(PHOTOS["D"]) + ")",
                 "# zero level off, light of the empty hole divided out (B and C: 223841, 223845 of 21 Dec; D: " + " ".join(M.PROOF_D_FLATS)
                 + "), colours against the print's own white patches; CIEDE2000 with the camera's bands taken as sRGB"]
(RES / OUT_CSV).write_text("\n".join(head + rows) + "\n", encoding="utf-8")
