"""Hand-held reading, tested on computer-generated photos (litho/handheld.py).

The fake phone: 10-bit sensor, black level off by 0.4 of a step, 1.5 steps of noise, a lens that passes 4.5
times less light at the corners, a lens-shading map that is 3% wrong at the corners, stray light spread
evenly over the sensor, and a different shift, turn, zoom and tilt for every photo. The backlight is a dome,
22% dimmer at the far corner, and is 8% brighter with the card on it than bare (light the card throws back).

Run:  python test_handheld.py
Written 20 Dec 2026 by Claude Fable 5.2. It shows the software is self-consistent on invented numbers.
It says NOTHING about the author's phone, light box or filament.
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from litho import cardread, cards, colour, handheld, optics  # noqa: E402

NOZZLE, H0 = "0.2", 0.1
truth = json.loads(json.dumps(optics.PLACEHOLDER))
truth["filaments"].update({
    "W": {"K": [0.07, 0.06, 0.11], "S": [2.4, 2.6, 2.9]},
    "C": {"K": [4.6, 0.8, 0.25], "S": [0.5, 0.4, 0.3]},
    "M": {"K": [0.3, 5.2, 1.6], "S": [0.2, 0.3, 0.4]},
    "Y": {"K": [0.1, 0.4, 7.5], "S": [0.6, 0.5, 0.4]},
    "K": {"K": [11.0, 11.5, 12.0], "S": [0.3, 0.3, 0.3]},
})
truth["t0"] = [0.90, 0.91, 0.89]
truth["yule_nielsen_n"] = 1.25
ok = True


def check(name, cond, detail):
    global ok
    ok &= bool(cond)
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}: {detail}")


card = cards.CARDS["card1"]()
t_true = {c.name: optics.cell_T(c, truth, H0, NOZZLE).tolist() for c in card["cells"]}
names = [c.name for c in card["cells"] if c.stack]
true = np.array([t_true[n] for n in names])
dark10 = np.argsort(true.mean(axis=1))[:10]
print(f"card1: {len(names)} plastic cells; the darkest lets through {true.mean(axis=1).min():.4f}, the tenth darkest {np.sort(true.mean(axis=1))[9]:.4f}")

POSES = [dict(shift=(6, -4), turn_deg=3.0, zoom=0.96, tilt=(0.05, -0.03)),
         dict(shift=(-7, 5), turn_deg=-4.0, zoom=1.03, tilt=(-0.04, 0.05)),
         dict(shift=(3, 6), turn_deg=1.5, zoom=0.93, tilt=(0.02, 0.06)),
         dict(shift=(-4, -6), turn_deg=-2.0, zoom=1.0, tilt=(-0.06, -0.02))]


def shots(scene_args, poses, seed, **kw):
    scene, uu, vv, size = handheld.fake_scene(card, t_true, **scene_args)
    rng = np.random.default_rng(seed)
    return [handheld.fake_photo(scene, uu, vv, size, 9.0, rng, **p, **kw) for p in poses]


def errors(res):
    meas = np.array([res["T"][n] for n in names])
    rel = np.abs(meas - true) / np.maximum(true, 1e-4)
    de = colour.delta_e2000(optics.to_lab(meas), optics.to_lab(true))
    return float(np.median(rel)), float(np.percentile(rel, 95)), float(np.median(rel[dark10])), float(de.max())


def line(res):
    m, p95, d10, de = errors(res)
    return f"median error {m:.2%}, 95th pct {p95:.2%}, ten darkest cells median {d10:.1%}, max dE00 {de:.2f}"


windows = shots(dict(window_only=True), POSES[:2], seed=11)
card_photos = shots({}, POSES[2:], seed=12, light=1.08)
print(f"fake photos {card_photos[0]['lin'].shape[1]} x {card_photos[0]['lin'].shape[0]} px; lens-shading gain over the card "
      f"{handheld.read_photo(card_photos[0], card)['gain_range']}")

res = handheld.read_card(card_photos, card, flats=windows)
m, p95, d10, de = errors(res)
print("1. two window photos and two card photos, every one framed differently:", line(res))
ph = res["photos"][0]
print(f"   open cells {np.round(list(res['open_check'].values()), 4).tolist()}")
print(f"   zero level {np.round(res['zero_level'], 5).tolist()} of open, from {res['zero_basis']}")
print(f"   first photo: {ph['px_per_mm']:.1f} px/mm, cell edges spread over {ph['blur_mm']:.2f} mm, tilt allowed for {ph['tilt_span']:.1%}, "
      f"open cells before the tilt {ph['open_spread_level_only']:.1%} apart; between the two photos: {res['between_photos']}")
check("hand-held, one shutter time", m < 0.012 and d10 < 0.08 and de < 0.8, line(res))
check("window photos found as the card's window", all(f["window"] == "card" for f in res["windows"]) and not res["notes"],
      f"{[f['window'] for f in res['windows']]}, notes {res['notes']}")
# these test photos show the card's bed side (the first fake scene was made that way); the rule since 20 Dec is flat
# side down, so the reader says so and nothing else
check("no warnings on good photos beyond the way-up note", all(all("flat (bed) side faces the camera" in n for n in p["notes"]) for p in res["photos"]),
      [p["notes"] for p in res["photos"]])

one = handheld.read_card(card_photos[:1], card, flats=windows[:1])
check("one card photo and one window photo", errors(one)[0] < 0.015 and errors(one)[3] < 1.0, line(one))

nogain = [dict(p, gain=np.ones_like(p["gain"])) for p in card_photos], [dict(p, gain=np.ones_like(p["gain"])) for p in windows]
res_ng = handheld.read_card(nogain[0], card, flats=nogain[1])
print("2. the same photos WITHOUT the lens-shading map:", line(res_ng))
check("the lens-shading map is what makes hand-held work", errors(res_ng)[0] > 3 * m, f"{errors(res_ng)[0]:.2%} without it against {m:.2%} with it")

res_sc = handheld.read_card(card_photos, card, flats=windows, ref="scale")
print("3. level only from the open cells, no tilt:", line(res_sc))

res_nf = handheld.read_card(card_photos, card, flats=None)
print("4. no window photos at all:", line(res_nf))
check("without window photos the result says the shape is not corrected", "NOT corrected" in res_nf["open_basis"], res_nf["open_basis"][:60])

turned = shots(dict(card_turned=True), POSES[2:], seed=13, light=1.08)
res_t = handheld.read_card(turned, card, flats=windows)
print("5. the card laid on the box the other way round:", line(res_t))
check("card laid the other way round", errors(res_t)[0] < 0.012 and errors(res_t)[3] < 0.8,
      f"window turned to match: {[p['window_turned'][0][0] for p in res_t['photos']]}")

scene, uu, vv, size = handheld.fake_scene(card, t_true)
rng = np.random.default_rng(18)
top_up = [handheld.fake_photo(scene[:, ::-1].copy(), uu, vv, size, 9.0, rng, **p, light=1.08) for p in POSES[2:]]   # seen as in a mirror
res_m = handheld.read_card(top_up, card, flats=windows)
print("5b. the card lying top side up (flat side down):", line(res_m))
check("card lying top side up is read and said", errors(res_m)[0] < 0.012 and errors(res_m)[3] < 0.8
      and all(p["mirrored"] for p in res_m["photos"]) and not any(p["mirrored"] for p in res["photos"])
      and not any(p["notes"] for p in res_m["photos"]),             # flat side down is the rule: no note
      f"mirrored {[p['mirrored'] for p in res_m['photos']]}; {line(res_m)}")

bare = shots(dict(masked=False), POSES[2:], seed=14, light=1.08)
res_b = handheld.read_card(bare, card, flats=windows)
print("6. card photos with NO mask (bare light all round):", line(res_b))
check("no mask is noticed", "no mask" in res_b["zero_basis"], res_b["zero_basis"][:70])

diff = handheld.DIFFUSER
uu, vv = cardread.scene_grid(*diff, 9.0, pad=18.0)
sx, sy = cards.size(card["ncols"], card["nrows"])
scene = ((uu >= 0) & (uu <= diff[0]) & (vv >= 0) & (vv <= diff[1]))[..., None] * np.ones(3)
rng = np.random.default_rng(15)
# the dome is tied to the card's place, so shift the grid to put the card in the diffuser's middle
whole = [handheld.fake_photo(scene, uu - (diff[0] - sx) / 2, vv - (diff[1] - sy) / 2, (sx, sy), 9.0, rng, **p) for p in POSES[:2]]
res_d = handheld.read_card(card_photos, card, flats=whole)
print("7. window photos of the whole diffuser, no mask pieces:", line(res_d))
check("whole-diffuser window photos", [f["window"] for f in res_d["windows"]] == ["diffuser", "diffuser"] and errors(res_d)[0] < 0.02,
      f"{[f['window'] for f in res_d['windows']]}, {line(res_d)}")

over = shots({}, POSES[2:3], seed=16, light=1.08, level=1.9)        # the open cells sit near the corners, where the lens is dimmer
ro = handheld.read_card(over, card, flats=windows)["photos"][0]
check("an over-exposed photo is noticed", any("over-exposed" in n for n in ro["notes"]), f"brightest cell {ro['open_peak']:.2f} of the sensor's range; {ro['notes'][:1]}")
blurred = shots({}, POSES[2:3], seed=17, light=1.08, blur_mm=1.6)
rb = handheld.read_card(blurred, card, flats=windows)
check("a blurred photo is noticed", any("blurred" in n for n in rb["photos"][0]["notes"]), f"edges over {rb['photos'][0]['blur_mm']:.1f} mm; {line(rb)}")

out = Path(__file__).resolve().parent / "out"
out.mkdir(exist_ok=True)
cardread.write_csv(res, card, out / "handheld_card1.csv", {"test": "hand-held"})
back = cardread.read_csv(out / "handheld_card1.csv")
check("results file reads back", all(abs(back[n][1] - res["T"][n][1]) < 1e-4 for n in names), "csv")

# ---------------------------------------------------------------- a proof print, hand-held
from PIL import Image  # noqa: E402

from litho import generate, proof  # noqa: E402

chart = out / "test_chart.png"
if not chart.exists():
    y, x = np.mgrid[0:360, 0:480] / np.array([360, 480]).reshape(2, 1, 1)
    im = np.stack([x, y, 1 - x * y], axis=2)
    im[:90] = x[:90, :, None]
    im[-90:, :160] = 0.04
    Image.fromarray((np.clip(im, 0, 1) * 255).astype(np.uint8)).save(chart)
layout = proof.compose(chart, width_mm=100.0, out_dir=out)
st = generate.plan(layout["image_path"], optics.PLACEHOLDER, mode="standard", nozzle="0.4", width_mm=layout["panel_mm"][0])
t_map = st["pal"]["T"][st["idx"]]
psize = (st["nx"] * st["pixel"], st["ny"] * st["pixel"])
uu, vv = cardread.scene_grid(*psize, 9.0, pad=24.0)
inside = (uu >= 0) & (uu < psize[0]) & (vv >= 0) & (vv < psize[1])
pscene = np.zeros(uu.shape + (3,))
i = np.clip((uu / psize[0] * t_map.shape[1]).astype(int), 0, t_map.shape[1] - 1)
j = np.clip((vv / psize[1] * t_map.shape[0]).astype(int), 0, t_map.shape[0] - 1)
pscene[inside] = t_map[j[inside], i[inside]]
wscene = inside[..., None] * np.ones(3)
ptrue = []
for pch in layout["patches"]:
    mm = proof.sample_points_mm(pch["rect_mm"], 0.5, 48)
    ptrue.append(t_map[np.clip((mm[:, 1] / st["pixel"]).astype(int), 0, t_map.shape[0] - 1),
                       np.clip((mm[:, 0] / st["pixel"]).astype(int), 0, t_map.shape[1] - 1)].mean(axis=0))
ptrue = np.array(ptrue)
rng = np.random.default_rng(21)
pwin = [handheld.fake_photo(wscene, uu, vv, psize, 9.0, rng, **p) for p in POSES[:2]]
pshot = [handheld.fake_photo(pscene, uu, vv, psize, 9.0, rng, **p) for p in POSES[2:]]
pres = handheld.read_proof(pshot, layout, flats=pwin)
pt = np.array(pres["T"])
perr = np.abs(pt - ptrue)
ptol = np.maximum(0.03 * ptrue, 0.0004)
lab_true = colour.linear_to_lab(ptrue / ptrue[[0, 15]].mean(axis=0))
pde = colour.delta_e2000(np.array(pres["lab"]), lab_true)
lum_true = ptrue @ proof.LUMA
print(f"8. a proof print, {psize[0]:g} x {psize[1]:g} mm, two window photos and two print photos, hand-held: median error "
      f"{np.median(perr / np.maximum(ptrue, 1e-4)):.2%}, largest {(perr / np.maximum(ptrue, 1e-4)).max():.1%}; darkest patch lets through {ptrue.min():.4f}")
print(f"   {proof.summary_line(pres)}")
check("proof print: every patch within 3% (or 0.0004 of the backlight)", (perr <= ptol).all(),
      f"worst {pres['ids'][int(np.argmax((perr / ptol).max(axis=1)))]}: {(perr / ptol).max():.2f} of the tolerance")
check("proof print: found, the right way up", pres["quarter_turns"] == 0 and not pres["mirrored"] and pres["match"] > 0.9 and not pres["notes"],
      f"quarter turns {pres['quarter_turns']}, mirrored {pres['mirrored']}, match {pres['match']:.3f}, notes {pres['notes']}")
check("proof print: colours against its own white", pde.max() < 1.5, f"reading vs truth: mean {pde.mean():.2f}, max {pde.max():.2f} dE00")
check("proof print: contrast", abs(pres["contrast"] / (lum_true.max() / lum_true.min()) - 1) < 0.08,
      f"read {pres['contrast']:.1f}:1, true {lum_true.max() / lum_true.min():.1f}:1")
rng = np.random.default_rng(22)
pshot2 = [handheld.fake_photo(pscene, uu, vv, psize, 9.0, rng, **p, light=1.06) for p in POSES[2:]]
pres2 = handheld.read_proof(pshot2, layout, flats=pwin)
pde2 = colour.delta_e2000(np.array(pres2["lab"]), lab_true)
check("proof print: 6% more light with the print on the box shifts the level, not the colours",
      abs(np.mean(np.array(pres2["white_T"]) / np.array(pres["white_T"])) - 1.06) < 0.01 and pde2.max() < 1.5,
      f"white patch reads {np.mean(np.array(pres2['white_T']) / np.array(pres['white_T'])):.3f} times as much; colours max {pde2.max():.2f} dE00")
pres3 = handheld.read_proof(pshot, layout, flats=None)
check("proof print: no window photos is said", "relative to the print's white patch" in pres3["open_basis"] and bool(pres3["notes"]), pres3["open_basis"][:70])
# a framed proof in the mask lid: the picture 96 mm wide, a 1.5 mm solid rim, the lid beyond.
# (a) 0.4 mm of bare light shows all round between rim and lid; (b) the print fills the window and the rim is dim.
PIC, RIM = 96.0, 1.5
PICH = PIC * psize[1] / psize[0]
fu, fv = cardread.scene_grid(PIC, PICH, 9.0, pad=24.0)
ii = np.clip((fu / PIC * t_map.shape[1]).astype(int), 0, t_map.shape[1] - 1)
jj = np.clip((fv / PICH * t_map.shape[0]).astype(int), 0, t_map.shape[0] - 1)
box_in = lambda m: (fu >= -m) & (fu < PIC + m) & (fv >= -m) & (fv < PICH + m)      # noqa: E731
rng = np.random.default_rng(23)
for gap, rim_t, expect in ((0.4, 0.13, "outer edge"), (0.4, 0.45, "outer edge"), (0.0, 0.13, "edge of the picture")):
    hole_scene = box_in(RIM + gap)[..., None] * np.ones(3)
    fwin = [handheld.fake_photo(hole_scene, fu, fv, (PIC, PICH), 9.0, rng, **p) for p in POSES[:2]]
    fscene = np.zeros(fu.shape + (3,))
    fscene[box_in(RIM + gap)] = 1.0
    fscene[box_in(RIM)] = rim_t
    fscene[box_in(0)] = t_map[jj[box_in(0)], ii[box_in(0)]]
    fshot = [handheld.fake_photo(fscene, fu, fv, (PIC, PICH), 9.0, rng, **p) for p in POSES[2:]]
    fres = handheld.read_proof(fshot, layout, flats=fwin, window="card", picture_mm=PIC, frame_mm=RIM, gap_mm=gap)
    ferr = np.abs(np.array(fres["T"]) - ptrue)
    fde = colour.delta_e2000(np.array(fres["lab"]), lab_true)
    check(f"framed proof in the lid, {gap:g} mm of bare light round a rim letting through {rim_t:.0%}: outline read as the {expect}",
          expect in fres["outline"] and (ferr <= np.maximum(0.04 * ptrue, 0.0006)).all() and fde.max() < 1.0 and not fres["mirrored"] and fres["quarter_turns"] == 0,
          f"largest error {(ferr / np.maximum(ptrue, 1e-4)).max():.1%}, colours max {fde.max():.2f} dE00, white reads "
          f"{np.round(np.array(fres['T'])[0], 4).tolist()} (true {np.round(ptrue[0], 4).tolist()})")
# the same print read WITHOUT telling the reader about the rim: how wrong is it?
fres0 = handheld.read_proof(fshot, layout, flats=fwin, window="card")
ferr0 = np.abs(np.array(fres0["T"]) - ptrue)
print(f"   (the last one read without --picture-mm / --frame-mm: largest error {(ferr0 / np.maximum(ptrue, 1e-4)).max():.1%})")
# a SQUARE framed proof (as proofs B and C are), the backlight strongly uneven and off-centre. A square hole has no
# long side, so which of its sides the reader calls u is chance (it goes by which looks longer in a tilted photo):
# the window must still be laid on the print the right way, by the directions in the photos. Three pairs of window
# photos, so both outcomes are met. The phone is held the same way round for all photos: no reader can tell otherwise.
sq_chart = out / "handheld_chart_square.png"
if not sq_chart.exists():
    Image.open(chart).resize((480, 480)).save(sq_chart)
sq_layout = proof.compose(sq_chart, width_mm=100.0, out_dir=out, max_height_mm=100.0, name="handheld_square")
sq_st = generate.plan(sq_layout["image_path"], optics.PLACEHOLDER, mode="standard", nozzle="0.4", width_mm=sq_layout["panel_mm"][0])
sq_map = sq_st["pal"]["T"][sq_st["idx"]]
sq_true = np.array([sq_map[np.clip((mm[:, 1] / sq_st["pixel"]).astype(int), 0, sq_map.shape[0] - 1),
                           np.clip((mm[:, 0] / sq_st["pixel"]).astype(int), 0, sq_map.shape[1] - 1)].mean(axis=0)
                    for mm in (proof.sample_points_mm(pch["rect_mm"], 0.5, 48) for pch in sq_layout["patches"])])
qu, qv = cardread.scene_grid(PIC, PIC, 9.0, pad=24.0)
qi = np.clip((qu / PIC * sq_map.shape[1]).astype(int), 0, sq_map.shape[1] - 1)
qj = np.clip((qv / PIC * sq_map.shape[0]).astype(int), 0, sq_map.shape[0] - 1)
qbox = lambda m: (qu >= -m) & (qu < PIC + m) & (qv >= -m) & (qv < PIC + m)          # noqa: E731
q_hole = qbox(RIM + 0.4)[..., None] * np.ones(3)
q_scene = np.zeros(qu.shape + (3,))
q_scene[qbox(RIM + 0.4)] = 1.0
q_scene[qbox(RIM)] = 0.13
q_scene[qbox(0)] = sq_map[qj[qbox(0)], qi[qbox(0)]]
rng = np.random.default_rng(24)
q_shot = [handheld.fake_photo(q_scene, qu, qv, (PIC, PIC), 9.0, rng, falloff=0.5, **p) for p in POSES[2:]]
for q_name, q_poses in (("first pair of window photos", POSES[:2]), ("second pair", POSES[2:]), ("third pair", POSES[1:3])):
    q_win = [handheld.fake_photo(q_hole, qu, qv, (PIC, PIC), 9.0, rng, falloff=0.5, **p) for p in q_poses]
    q_res = handheld.read_proof(q_shot, sq_layout, flats=q_win, window="card", picture_mm=PIC, frame_mm=RIM, gap_mm=0.4)
    q_err = np.abs(np.array(q_res["T"]) - sq_true)
    check(f"square framed proof, strongly uneven light, {q_name}",
          (q_err <= np.maximum(0.04 * sq_true, 0.0006)).all() and q_res["quarter_turns"] == 0 and not q_res["mirrored"],
          f"largest error {(q_err / np.maximum(sq_true, 1e-4)).max():.1%} ({q_res['ids'][int(np.argmax((q_err / np.maximum(sq_true, 1e-4)).max(axis=1)))]}), "
          f"white patches differ {q_res['white_patches_differ']:.1%}")
proof.write_csv(pres, layout, out / "handheld_proof.csv", {"test": "hand-held proof"})
check("proof results file reads back", abs(proof.read_csv(out / "handheld_proof.csv")["P06"]["T"][1] - pres["T"][5][1]) < 1e-5, "csv")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
