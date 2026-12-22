"""Closed-loop test of the proof-print path on computer-generated photos.

1. Compose a proof image (test chart + white rim + strip of 16 patches).
2. Run our generator on it in both modes (standard, black last) with the INVENTED placeholder model.
3. From the stack the generator chose for every pixel, fake a set of phone photos of the lit print
   (uneven backlight, tilted camera, blur, flare, noise, clipping, black surround).
4. Read the photos back with proof.read_proof and compare each patch with what the model says the
   stacks in the sampled area let through.
5. Repeat with the photo upside down, with corners given by hand, and without a bare-backlight photo.

Run:  python test_proof.py [0.4|0.2] [--slice]
      --slice also builds and slices the black-last proof project (slow; run it once).
Written 12 Dec 2026 by Claude Fable 5.2. This proves the software is self-consistent.
It says NOTHING about real filament or a real camera: the filament numbers are invented.

Tolerance stated: each band of each patch must read within 3% of its true value, or within
0.0002 of the bare backlight (0.02%), whichever is larger.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from litho import colour, generate, optics, proof  # noqa: E402

OUT = Path(__file__).resolve().parent / "out"
OUT.mkdir(exist_ok=True)
args = [a for a in sys.argv[1:] if not a.startswith("--")]
nozzle = args[0] if args else "0.4"
WIDTH = 100.0
REL_TOL, ABS_TOL = 0.03, 0.0002
ok = True


def check(name, cond, detail):
    global ok
    ok &= bool(cond)
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}: {detail}")


def fallback_chart(w=480, h=360) -> Image.Image:
    y, x = np.mgrid[0:h, 0:w] / np.array([h, w]).reshape(2, 1, 1)
    img = np.stack([x, y, 1 - x * y], axis=2)
    img[: h // 4] = x[: h // 4, :, None]
    img[-h // 4:, : w // 3] = 0.04
    return Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))


photo = OUT / "test_chart.png"
if not photo.exists():
    fallback_chart().save(photo)
layout = proof.compose(photo, width_mm=WIDTH, out_dir=OUT)
print(f"proof image {layout['image']}: panel {layout['panel_mm'][0]:g} x {layout['panel_mm'][1]:g} mm, photo area "
      f"{layout['photo_rect_mm'][2] - layout['photo_rect_mm'][0]:g} x {layout['photo_rect_mm'][3] - layout['photo_rect_mm'][1]:g} mm, "
      f"{len(layout['patches'])} patches of {layout['patch_mm'][0]:g} x {layout['patch_mm'][1]:g} mm, "
      f"fits the standard board: {layout['fits_standard_board']}")
check("patches are at least 8 mm", min(layout["patch_mm"]) >= 8, f"{layout['patch_mm']}")
model = optics.PLACEHOLDER


def truth_for(t_map, pixel):
    out = []
    for p in layout["patches"]:
        mm = proof.sample_points_mm(p["rect_mm"], 0.5, 48)
        i = np.clip((mm[:, 0] / pixel).astype(int), 0, t_map.shape[1] - 1)
        j = np.clip((mm[:, 1] / pixel).astype(int), 0, t_map.shape[0] - 1)
        out.append(t_map[j, i].mean(axis=0))
    return np.array(out)


def compare(label, res, true):
    t = np.array(res["T"])
    err = np.abs(t - true)
    tol = np.maximum(REL_TOL * true, ABS_TOL)
    rel = err / np.maximum(true, 1e-4)
    worst = np.unravel_index(np.argmax(err / tol), err.shape)
    dk = np.unravel_index(np.argmin(true), true.shape)
    check(label, (err <= tol).all(),
          f"median error {np.median(rel):.2%}, largest {rel.max():.2%} of value; worst against the tolerance is "
          f"{res['ids'][worst[0]]} band {'RGB'[worst[1]]}: read {t[worst]:.5f}, true {true[worst]:.5f}; "
          f"darkest: read {t[dk]:.5f}, true {true[dk]:.5f}")
    return t


for mode in ("standard", "black_last"):
    st = generate.plan(layout["image_path"], model, mode=mode, nozzle=nozzle, width_mm=layout["panel_mm"][0])
    size = (st["nx"] * st["pixel"], st["ny"] * st["pixel"])
    print(f"{mode}, {nozzle} mm nozzle: {st['nx']} x {st['ny']} pixels of {st['pixel']} mm")
    check("generator panel is the layout's size", np.allclose(size, layout["panel_mm"]), f"{size} vs {layout['panel_mm']}")
    t_map = st["pal"]["T"][st["idx"]]
    true = truth_for(t_map, st["pixel"])
    frames = proof.synthesize(t_map, size)
    flat = proof.synthesize(t_map, size, bare=True, seed=2)
    print(f"  fake photos {frames[0][0].shape[1]} x {frames[0][0].shape[0]} px, {len(frames)} exposures")
    Image.fromarray((colour.linear_to_srgb(np.clip(frames[0][0] * 2.6, 0, 1)) * 255).astype(np.uint8)).save(   # shortest exposure, brightened to look at
        OUT / f"proof_{mode}_n{nozzle.replace('.', '')}_fake_photo.png")

    res = proof.read_proof(frames, layout, flat_frames=flat)
    compare("reads every patch", res, true)
    check("found the outline and which way up", res["quarter_turns"] == 0 and not res["mirrored"] and res["match"] > 0.9,
          f"quarter turns {res['quarter_turns']}, mirrored {res['mirrored']}, match {res['match']:.3f}")
    lum_true = true @ proof.LUMA
    c_true = lum_true.max() / lum_true.min()
    check("contrast", abs(res["contrast"] / c_true - 1) < 0.05, f"read {res['contrast']:.1f}:1, true {c_true:.1f}:1")
    lab_true = colour.linear_to_lab(true / true[[0, 15]].mean(axis=0))
    de_read = colour.delta_e2000(np.array(res["lab"]), lab_true)
    check("patch colours against the print's own white", de_read.max() < 1.5,
          f"reading vs truth: colour difference mean {de_read.mean():.2f}, max {de_read.max():.2f}")
    print(f"  {proof.summary_line(res)}")
    print("  (the colour differences from target above come from the invented model: not a prediction)")

    turned = lambda fr: [(im[::-1, ::-1].copy(), t) for im, t in fr]          # noqa: E731
    res180 = proof.read_proof(turned(frames), layout, flat_frames=turned(flat))
    check("photo upside down", res180["quarter_turns"] == 2 and not res180["mirrored"], f"quarter turns {res180['quarter_turns']}")
    compare("reads every patch upside down", res180, true)
    flipped = lambda fr: [(im[:, ::-1].copy(), t) for im, t in fr]            # noqa: E731
    resm = proof.read_proof(flipped(frames), layout, flat_frames=flipped(flat))
    check("photo of the back of the print is noticed", resm["mirrored"], f"mirrored {resm['mirrored']}; notes {resm['notes']}")

    hand = proof.read_proof(frames, layout, flat_frames=flat, corners=res["corners_px"])
    compare("corners given by hand", hand, true)
    noflat = proof.read_proof(frames, layout)
    rel_w = np.array(noflat["T"]) * np.array(res["white_T"])
    worst = float((np.abs(rel_w - true) / np.maximum(true, 1e-4)).max())
    print(f"  without a bare-backlight photo (relative to the white patch only): largest error {worst:.1%} of value; "
          f"note written: {bool(noflat['notes'])}")

    csv_path = OUT / f"synthetic_proof_{mode}_n{nozzle.replace('.', '')}.csv"
    proof.write_csv(res, layout, csv_path, {"source": "computer-generated test photos, invented filaments", "mode": mode})
    back = proof.read_csv(csv_path)
    check("CSV round trip", len(back) == len(layout["patches"]) and abs(back["P06"]["T"][1] - res["T"][5][1]) < 1e-5, csv_path.name)

if "--slice" in sys.argv:
    mp = OUT / "placeholder_model.json"
    optics.save(optics.PLACEHOLDER, mp)
    r = generate.run(layout["image_path"], mp, OUT, mode="black_last", nozzle=nozzle, width_mm=layout["panel_mm"][0])
    s = r.get("slice", {})
    check("proof project slices", bool(s.get("ok")) and s.get("pauses") == 1,
          f"{r['file']}: {r['size_mm']} mm, thickest {r['thickest_mm']} mm, time {s.get('time_text')}, "
          f"filament g {s.get('filament_g')}, head changes {s.get('tool_changes')}, pauses {s.get('pauses')}")

print("ALL PASS" if ok else "SOME CHECKS FAILED")
sys.exit(0 if ok else 1)
