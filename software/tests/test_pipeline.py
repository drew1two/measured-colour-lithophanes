"""Closed-loop test of the measuring software on computer-generated photos.

1. Invent "true" filaments (different from the starting guess the fitter is given).
2. Work out what each card cell would transmit, and fake a set of phone photos of the card
   (uneven backlight, tilted camera, blur, flare, noise, clipping).
3. Read the photos back and compare with the truth.
4. Fit the light model from the ladder cells and test it on the held-out mix cells.
5. Do the same for card 3 to fit black.

Run:  python test_pipeline.py
Written 1 Dec 2026 by Claude Fable 5.2. This proves the software is self-consistent.
It says NOTHING about real filament: the "true" numbers are invented.
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from litho import cardread, cards, colour, optics  # noqa: E402

OUT = Path(__file__).resolve().parent / "out"
OUT.mkdir(exist_ok=True)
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


for card_name in ("card1", "card3"):
    card = cards.CARDS[card_name]()
    t_true = {c.name: optics.cell_T(c, truth, H0, NOZZLE).tolist() for c in card["cells"]}
    frames = cardread.synthesize(card, t_true)
    flat = cardread.synthesize(card, t_true, bare=True, seed=2)
    print(f"{card_name}: {len(card['cells'])} cells, fake photos {frames[0][0].shape[1]} x {frames[0][0].shape[0]} px, "
          f"{len(frames)} exposures")
    for label, fl in (("with a bare-backlight photo", flat), ("open cells only", None)):
        res = cardread.read_card(frames, card, flat_frames=fl)
        names = [c.name for c in card["cells"] if c.stack and c.label != "FOIL" and not (c.black and c.black["pattern"] in ("checker", "bars", "bayer"))]
        meas = np.array([res["T"][n] for n in names])
        true = np.array([t_true[n] for n in names])
        rel = np.abs(meas - true) / np.maximum(true, 1e-4)
        de = colour.delta_e2000(optics.to_lab(meas), optics.to_lab(true))
        print(f"  reading, {label}: median error {np.median(rel):.2%}, 95th pct {np.percentile(rel, 95):.2%}; "
              f"colour difference mean {de.mean():.2f}, max {de.max():.2f}; darkest true T {true.min():.5f}")
        if fl is not None:
            check("reads cells", np.median(rel) < 0.01 and de.max() < 1.5, f"median {np.median(rel):.2%}, max dE00 {de.max():.2f}")
            keep = res
    opens = np.array(list(keep["open_check"].values()))
    check("open cells read as 1.0", np.abs(opens - 1).max() < 0.02, f"range {opens.min():.3f}-{opens.max():.3f}")
    if card_name == "card1":
        # No foil on the card (added 20 Dec 2026: cards 1a, 1b and 1c carry none). The stray light is then
        # taken from the mask band outside the card, or not at all; compare both with the truth.
        bare_card = cardread.synthesize(card, t_true, foil=False)
        names = [c.name for c in card["cells"] if c.stack]
        true = np.array([t_true[n] for n in names])
        dark = np.argsort(true.mean(axis=1))[:10]
        for label, kw in (("no foil, nothing subtracted", {"zero": "none"}), ("no foil, zero from the mask band", {"zero": "surround"})):
            res = cardread.read_card(bare_card, card, flat_frames=flat, foil_covered=False, **kw)
            meas = np.array([res["T"][n] for n in names])
            rel = np.abs(meas - true) / np.maximum(true, 1e-4)
            de = colour.delta_e2000(optics.to_lab(meas), optics.to_lab(true))
            print(f"  reading, {label}: median error {np.median(rel):.2%}, 95th pct {np.percentile(rel, 95):.2%}; "
                  f"ten darkest cells: median error {np.median(rel[dark]):.1%}, worst {rel[dark].max():.1%}; max dE00 {de.max():.2f}; "
                  f"zero level {np.round(res['zero_level'], 5).tolist()}")
            if kw["zero"] == "surround":
                check("reads cells without foil (mask band)", np.median(rel) < 0.01 and de.max() < 1.5 and np.median(rel[dark]) < 0.05,
                      f"median {np.median(rel):.2%}, ten darkest {np.median(rel[dark]):.1%}, max dE00 {de.max():.2f}")
                print(f"    mask band by side: { {k: np.round(v, 5).tolist() for k, v in res['surround'].items()} }")
        leak = cardread.synthesize(card, t_true, foil=False, gap_right=9.0)
        res = cardread.read_card(leak, card, flat_frames=flat, foil_covered=False, zero="surround")
        meas = np.array([res["T"][n] for n in names])
        rel = np.abs(meas - true) / np.maximum(true, 1e-4)
        print(f"  9 mm of bare backlight beside the right edge: {res['zero_basis']}; right side reads "
              f"{np.round(res['surround']['right'], 3).tolist()}; median error {np.median(rel):.2%}, ten darkest {np.median(rel[dark]):.1%}")
        check("a side showing bare light is left out of the zero", "right" not in res["zero_basis"] and np.median(rel) < 0.02,
              res["zero_basis"])
    cardread.write_csv(keep, card, OUT / f"synthetic_{card_name}.csv", {"source": "computer-generated test photos, invented filaments"})
    measured = cardread.read_csv(OUT / f"synthetic_{card_name}.csv")
    if card_name == "card1":
        start = json.loads(json.dumps(optics.PLACEHOLDER))
        model, rep = optics.fit(measured, card, H0, NOZZLE, start=start)
        for f in "WCMY":
            got, want = model["filaments"][f], truth["filaments"][f]
            print(f"    {f}: K fitted {np.round(got['K'], 2)} true {want['K']};  S fitted {np.round(got['S'], 2)} true {want['S']}")
        print(f"  fit on {rep['train']} ladder cells, tested on {rep['held_out']} held-out cells: "
              f"held-out dE00 mean {rep['dE00_held_out_mean']}, 95th pct {rep['dE00_held_out_p95']}, max {rep['dE00_held_out_max']}; worst {rep['worst'][:3]}")
        check("model predicts held-out mixes", rep["dE00_held_out_p95"] < 2.0, f"95th pct dE00 {rep['dE00_held_out_p95']}")
        fitted = model
    else:
        model, rep = optics.fit(measured, card, H0, NOZZLE, start=fitted, fit_black=True)
        print(f"    K: K fitted {np.round(model['filaments']['K']['K'], 2)} true {truth['filaments']['K']['K']}; "
              f"dot-gain exponent fitted {model['yule_nielsen_n']:.2f} true {truth['yule_nielsen_n']}")
        print(f"  black fitted on {rep['train']} cells, tested on {rep['held_out']}: held-out dE00 mean {rep['dE00_held_out_mean']}, "
              f"95th pct {rep['dE00_held_out_p95']}, max {rep['dE00_held_out_max']}; worst {rep['worst'][:3]}")
        check("black model predicts black-over-colour cells", rep["dE00_held_out_p95"] < 3.0, f"95th pct dE00 {rep['dE00_held_out_p95']}")
        model["measured"] = False
        model["basis"] = "Fitted to COMPUTER-GENERATED card photos made from invented filaments (test_pipeline.py). Not measured."
        optics.save(model, OUT / "synthetic_fitted_model.json")
print("ALL PASS" if ok else "SOME CHECKS FAILED")
sys.exit(0 if ok else 1)
