"""Command line for the measuring steps: read card photos, fit the light model.

Written 1 Dec 2026 by Claude Fable 5.2. See ../../measurement-method-2026-12-01.md for the
steps the author follows. Run from the software folder with
    python -m litho.measure ...

  read  --card card1 --nozzle 0.2 --photos a.dng b.dng c.dng [--flat f1.dng f2.dng f3.dng]
        [--exposures 0.0005 0.004 0.033] [--flat-exposures ...] [--no-foil]
        [--zero foil|surround|none] [--zero-frac R G B]
        [--corners "x,y x,y x,y x,y"] --out ../results/card1_run1.csv
        (20 Dec 2026: cards 1a, 1b and 1c carry no foil. Read them with --no-foil --zero surround,
        which takes the stray light from the mask band outside the card; --zero-frac gives it as
        three fractions of the open level when it was measured another way.)
  read  --handheld --card card1 --nozzle 0.4 --photos card_a.dng card_b.dng --flat window_a.dng window_b.dng
        --out ../results/card1a_read1.csv
        (20 Dec 2026: hand-held photos, ONE camera setting for all of them, any framing. Each photo is
        read on its own with the phone's lens-shading map; see litho/handheld.py.)
  fit   --card1 ../results/card1_run1.csv [--card3 ../results/card3_run1.csv] --nozzle 0.2
        --out ../results/model_n02.json --basis "what was printed, on what, when"
  check --a run1.csv --b run2.csv          (same card read twice: how well do the readings repeat?)

Proof prints (added 12 Dec 2026; one photo printed several ways, see litho/proof.py):
  proof-image --photo photo.jpg --width 100 [--max-height 108] [--out-dir ../results/proof]
        makes photo_proof.png (give this ONE image to every generator) and photo_proof.json
  read-proof  --layout ../results/proof/photo_proof.json --photos a.dng b.dng c.dng
        --flat f1.dng f2.dng f3.dng [--exposures ...] [--flat-exposures ...]
        [--corners "x,y x,y x,y x,y"  top-left, top-right, bottom-right, bottom-left of the picture]
        --label "black last, 0.4 nozzle, print 1" --out ../results/proof_black_last_read1.csv

  read-proof  --handheld --layout ../results/proof/photo_proof.json --photos print_a.dng print_b.dng
        --flat window_a.dng window_b.dng --picture-mm 96 --frame-mm 1.5 --label "..." --out ../results/proof_B_read1.csv
        (20 Dec 2026: hand-held, one camera setting for the print and the window photos. --picture-mm and
        --frame-mm are for a print with a solid rim lying in the mask lid's window, as proofs B and C do.)

Phone rehearsal (added 13 Dec 2026; see litho/rawcheck.py):
  check-raw --photos a.dng b.dng c.dng [--exposures 0.001 0.008 0.064]
        one steady scene at different shutter times: do the files open, give their shutter time,
        and does the signal follow the shutter time?
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np

from . import cardread, cards, colour, optics, orca, proof


def _frames(paths, exposures):
    out, notes = [], set()
    for i, p in enumerate(paths):
        img, t, note = cardread.load_linear(p)
        if exposures:
            t = exposures[i]
        if t is None:
            sys.exit(f"{p}: no exposure time in the file; give --exposures in seconds, one per photo")
        out.append((img, float(t)))
        notes.add(note)
    return out, "; ".join(sorted(notes))


def cmd_read_handheld(a):
    """Hand-held photos, one camera setting, each photo read on its own (20 Dec 2026; litho/handheld.py)."""
    from . import handheld
    card = cards.CARDS[a.card]()
    photos = [cardread.load_raw(p) for p in a.photos]
    flats = [cardread.load_raw(p) for p in (a.flat or [])]
    for p, ph in zip(list(a.photos) + list(a.flat or []), photos + flats):
        print(f"{Path(p).name}: {ph['lin'].shape[1]} x {ph['lin'].shape[0]}, shutter {ph['exposure']} s, ISO {ph['iso']}, {ph['model']}; {ph['note']}")
    corners = [tuple(float(v) for v in p.split(",")) for p in a.corners.split()] if a.corners else None
    res = handheld.read_card(photos, card, flats=flats, ref=a.ref, window=a.window, corners=corners)
    meta = {"date": date.today().isoformat(), "card": a.card, "nozzle": a.nozzle, "photos": " ".join(a.photos),
            "window photos": " ".join(a.flat or []), "method": "hand-held, one camera setting, each photo read on its own",
            "exposures_s": [ph["exposure"] for ph in photos], "iso": [ph["iso"] for ph in photos],
            "photo type": photos[0]["note"], "foil cell covered": False, "notes": a.notes}
    cardread.write_csv(res, card, a.out, meta)
    print(f"wrote {a.out}")
    for i, f in enumerate(res["windows"]):
        print(f"window photo {i + 1}: read as {'the hole the card left' if f['window'] == 'card' else 'the whole diffuser'} "
              f"(lit area {f['aspect']:.2f} times as long as wide); brightest point {f['peak_lin']:.2f} of the sensor's range; "
              f"dimmest part of the window is {f['uneven'][0]:.0%} of the brightest; zero from {f['zero_basis']}")
    for i, ph in enumerate(res["photos"]):
        print(f"card photo {i + 1}: {ph['px_per_mm']:.1f} px/mm, cell edges spread over {ph['blur_mm'] if ph['blur_mm'] is None else round(ph['blur_mm'], 2)} mm, "
              f"brightest cell {ph['open_peak']:.2f} of the sensor's range, lens-shading gain over the card {ph['gain_range'][0]:.2f} to {ph['gain_range'][1]:.2f}")
        print(f"   open cells against the window's light: {ph['open_spread_level_only']:.1%} apart before the tilt, tilt taken out {ph['tilt_span']:.1%}, "
              f"left over {ph['open_resid']:.2%}; window turned to match (and the open cells' spread each way): {ph['window_turned']}")
        print(f"   zero level {np.round(ph['zero_level'], 5).tolist()} of open, from {ph['zero_basis']}")
        fmt = lambda d: "; ".join(f"{k} {'outside the photo' if v is None else np.round(v, 5).tolist()}" for k, v in d.items())   # noqa: E731
        print(f"   mask band 5 to 8 mm out, share of the open level by side: {fmt(ph['surround'])}")
        print(f"   mask band 10 to 13 mm out (stray light falls with distance; light coming THROUGH the mask does not): {fmt(ph['surround_far'])}")
        print("   darkest three cells before any zero is taken off: " + "; ".join(f"{n} {np.round(v, 5).tolist()}" for n, v in ph["darkest_raw"]))
        for n in ph["notes"]:
            print(f"   WARNING: {n}")
    for n in res["notes"]:
        print(f"WARNING: {n}")
    if "between_photos" in res:
        b = res["between_photos"]
        print(f"between the {len(res['photos'])} photos, cell by cell: median difference from their mean {b['median']:.2%}, 95th pct {b['p95']:.2%}, max {b['max']:.1%}")
    print(f"reference: {res['open_basis']}")


def cmd_read(a):
    if a.handheld:
        return cmd_read_handheld(a)
    card = cards.CARDS[a.card]()
    frames, note = _frames(a.photos, a.exposures)
    flat = _frames(a.flat, a.flat_exposures)[0] if a.flat else None
    corners = [tuple(float(v) for v in p.split(",")) for p in a.corners.split()] if a.corners else None
    zero = a.zero_frac if a.zero_frac else a.zero
    if a.no_foil and zero == "foil":
        zero = "none"
    res = cardread.read_card(frames, card, flat_frames=flat, foil_covered=not a.no_foil, corners=corners, zero=zero)
    meta = {"date": date.today().isoformat(), "card": a.card, "nozzle": a.nozzle, "photos": " ".join(a.photos),
            "exposures_s": [round(t, 6) for _, t in frames], "photo type": note,
            "foil cell covered": not a.no_foil, "notes": a.notes}
    cardread.write_csv(res, card, a.out, meta)
    opens = np.array(list(res["open_check"].values()))
    print(f"wrote {a.out}")
    print(f"open cells read {opens.min():.3f} to {opens.max():.3f} of the reference (should be close to 1.000)")
    print(f"zero level {np.round(res['zero_level'], 5)} of open, from {res['zero_basis']}; photo type: {note}")
    print("light in the mask band outside the card (fraction of the mean open level): "
          + "; ".join(f"{k} {'outside the photo' if v is None else np.round(v, 5).tolist()}" for k, v in res["surround"].items()))
    print("darkest three cells before any zero is taken off: "
          + "; ".join(f"{n} {np.round(v, 5).tolist()}" for n, v in res["darkest_raw"]))
    if abs(opens - 1).max() > 0.05:
        print("WARNING: open cells are more than 5% from the reference. Check the card did not move and the light is steady.")


def _h0(nozzle):
    return float(orca.project_settings(nozzle)["initial_layer_print_height"])


def _left_out_check(m1, card, h0, a, white, skip):
    """How well does this form of the model predict a stack it was not fitted on? The ladder cells are always fitted
    on; the mixes (pairs, triples, order cells) are dealt into groups, and each group is predicted by a fit that
    never saw it. Added 21 Dec 2026: with every cell used for the final fit there is no held-out cell left to report."""
    cells = [c for c in card["cells"] if c.stack and c.label != "FOIL" and c.name in m1 and c.name not in skip]
    ladder = {c.name for c in cells if c.kind in ("white", "ladder", "white_x")}
    mix = [c for c in cells if c.name not in ladder]
    order = np.random.default_rng(11).permutation(len(mix))
    groups = [[mix[i] for i in order[k::a.check_groups]] for k in range(a.check_groups)]
    names, pred = [], []
    for k, grp in enumerate(groups):
        tr = ladder | {c.name for j, g in enumerate(groups) if j != k for c in g}
        model, _ = optics.fit(m1, card, h0, a.nozzle, white=white, parts=a.parts, inside=a.inside, stray=a.stray, starts=a.starts,
                              skip=skip, train_cells=tr)
        for c in grp:
            names.append(c.name)
            pred.append(optics.cell_T(c, model, h0, a.nozzle, white) + np.array(model.get("stray", [0.0, 0.0, 0.0])))
    pred, meas = np.array(pred), np.array([m1[n] for n in names])
    rel = np.abs(pred / meas - 1)
    de = colour.delta_e2000(optics.to_lab(pred), optics.to_lab(meas))
    big = meas.min(axis=1) > 0.01
    pc = lambda v: " / ".join(f"{x:.0%}" for x in v)            # noqa: E731
    out = {"groups": a.check_groups, "cells": len(names),
           "rel_median": np.median(rel, axis=0).round(4).tolist(), "rel_p90": np.percentile(rel, 90, axis=0).round(4).tolist(),
           "rel_max": rel.max(axis=0).round(4).tolist(), "dE00_mean": round(float(de.mean()), 2), "dE00_p95": round(float(np.percentile(de, 95)), 2),
           "dE00_max": round(float(de.max()), 2), "cells_above_1pct": int(big.sum()),
           "rel_median_above_1pct": np.median(rel[big], axis=0).round(4).tolist(), "rel_p90_above_1pct": np.percentile(rel[big], 90, axis=0).round(4).tolist(),
           "dE00_mean_above_1pct": round(float(de[big].mean()), 2), "dE00_p95_above_1pct": round(float(np.percentile(de[big], 95)), 2),
           "per_cell": {n: {"model": pred[i].round(5).tolist(), "reading": meas[i].round(5).tolist(), "dE00": round(float(de[i]), 2)} for i, n in enumerate(names)}}
    print(f"left-out check ({len(names)} mixes in {a.check_groups} groups, each predicted by a fit that never saw it): model against reading, red / green / blue, "
          f"median {pc(out['rel_median'])}, 90th pct {pc(out['rel_p90'])}, largest {pc(out['rel_max'])}; colour difference mean {out['dE00_mean']}, "
          f"95th pct {out['dE00_p95']}, max {out['dE00_max']}")
    print(f"   the {out['cells_above_1pct']} of them that pass more than 1% of the backlight in every band: median {pc(out['rel_median_above_1pct'])}, "
          f"90th pct {pc(out['rel_p90_above_1pct'])}; colour difference mean {out['dE00_mean_above_1pct']}, 95th pct {out['dE00_p95_above_1pct']}")
    return out


def cmd_fit(a):
    h0 = _h0(a.nozzle)
    white = "G" if a.grey else "W"
    reads = [cardread.read_csv(p) for p in a.card1]             # several readings of the same card design: their mean, cell by cell
    m1 = {n: np.nanmean([r[n] for r in reads], axis=0).tolist() for n in reads[0] if all(n in r for r in reads)}
    kinds = tuple(a.train.split(",")) if a.train else ("white", "ladder", "white_x")
    skip = tuple(a.skip.split(",")) if a.skip else ()
    model, rep = optics.fit(m1, cards.CARDS["card2" if a.grey else "card1"](), h0, a.nozzle, white=white, train_kinds=kinds,
                            parts=a.parts, inside=a.inside, stray=a.stray, starts=a.starts, skip=skip)
    print(f"card 1 ({len(reads)} reading(s)): fitted on {rep['train']} cells of kinds {', '.join(kinds)}; {rep['held_out']} held-out cells: "
          f"dE00 mean {rep.get('dE00_held_out_mean')}, 95th pct {rep.get('dE00_held_out_p95')}, max {rep.get('dE00_held_out_max')}")
    pc = lambda v: " / ".join(f"{x:.1%}" for x in v) if v else "-"            # noqa: E731
    print(f"   model against reading, red / green / blue, as a share of the reading: fitted cells median {pc(rep.get('rel_train_median'))}, "
          f"90th pct {pc(rep.get('rel_train_p90'))}; held-out cells median {pc(rep.get('rel_held_out_median'))}, "
          f"90th pct {pc(rep.get('rel_held_out_p90'))}, largest {pc(rep.get('rel_held_out_max'))}")
    if a.parts > 1 or a.inside or a.stray:
        print(f"   bands split into {a.parts} part(s), shares {np.round(model.get('part_weights', [[1.0]] * 3), 3).tolist()}; "
              f"inside-face reflection {np.round(model.get('r_inside', [0, 0, 0]), 3).tolist()}; camera stray light {model.get('stray', [0, 0, 0])} of open; "
              f"surface factor {np.round(model['t0'], 3).tolist()}")
    print(f"   worst cells: {rep['worst']}")
    report = {"card1": rep}
    if a.check_groups:
        report["left_out_check"] = _left_out_check(m1, cards.CARDS["card2" if a.grey else "card1"](), h0, a, white, skip)
    if a.card3:
        model, rep3 = optics.fit(cardread.read_csv(a.card3), cards.CARDS["card3"](), h0, a.nozzle, start=model, fit_black=True)
        print(f"card 3: black fitted on {rep3['train']} cells; {rep3['held_out']} held-out cells: "
              f"dE00 mean {rep3.get('dE00_held_out_mean')}, 95th pct {rep3.get('dE00_held_out_p95')}, max {rep3.get('dE00_held_out_max')}")
        report["card3"] = rep3
    model["measured"] = True
    model["basis"] = a.basis
    model["date"] = date.today().isoformat()
    model["nozzle"] = a.nozzle
    model["first_layer_mm"] = h0
    model["sources"] = {"card1": a.card1, "card3": a.card3}
    model["fit_report"] = report
    optics.save(model, a.out)
    print(f"wrote {a.out}")


def cmd_check(a):
    x, y = cardread.read_csv(a.a), cardread.read_csv(a.b)
    names = [n for n in x if n in y and max(x[n]) < 0.98]
    xa, ya = np.array([x[n] for n in names]), np.array([y[n] for n in names])
    de = colour.delta_e2000(optics.to_lab(xa), optics.to_lab(ya))
    rel = np.abs(xa - ya) / np.maximum((xa + ya) / 2, 1e-4)
    print(f"{len(names)} cells: colour difference mean {de.mean():.2f}, 95th pct {np.percentile(de, 95):.2f}, max {de.max():.2f}; "
          f"median relative difference {np.median(rel):.2%}")
    print("worst:", [(names[i], round(float(de[i]), 2)) for i in np.argsort(-de)[:5]])


def cmd_check_raw(a):
    """Phone rehearsal: photos of one steady scene at different shutter times. Added 13 Dec 2026."""
    from . import rawcheck
    frames = []
    for i, p in enumerate(a.photos):
        if Path(p).suffix.lower() in cardread.RAW_EXT:
            d = rawcheck.details(p)
            print(f"{d['file']}: sensor {d['sensor_px'][0]} x {d['sensor_px'][1]} px, pattern {d['pattern']}, black {d['black']}, "
                  f"white {d['white']:g}, brightest sensor value {d['sensor_max']}, turn code {d['flip']}, "
                  f"shutter {d['exposure_s']} s, ISO {d['iso']}")
            if "libraw_fixed_over_ours" in d:
                print(f"   LibRaw with its white-level adjustment off / our numbers: {d['libraw_fixed_over_ours']} (should be 1.00);"
                      f" with LibRaw's default: {d['libraw_default_over_ours']}")
            if "shape_mismatch" in d:
                print(f"   our picture and LibRaw's are different sizes: {d['shape_mismatch']}")
        img, t, note = cardread.load_linear(p)
        if a.exposures:
            t = a.exposures[i]
        if t is None:
            sys.exit(f"{p}: no shutter time in the file; give --exposures in seconds, one per photo")
        print(f"   loaded as {img.shape[1]} x {img.shape[0]}, {note}, shutter {t:g} s")
        frames.append((img, float(t)))
    res = rawcheck.analyse(frames)
    for f in res["frames"]:
        print(f"shutter {f['exposure_s']:g} s: middle of the picture at {f['middle_level']} of full scale; "
              f"clipped {f['clipped_share']:.1%}, too dark {f['too_dark_share']:.1%}")
    for p in res["pairs"]:
        if "error" in p:
            print(f"{p['times'][0]:g} s against {p['times'][1]:g} s: {p['error']}")
        else:
            print(f"{p['times'][0]:g} s against {p['times'][1]:g} s: shutter ratio {p['time_ratio']:g}, signal ratio {p['signal_ratio']} "
                  f"(off by {p['off_by_pct']} %), spread between parts of the picture {p['block_spread_pct']}%, "
                  f"{p['usable_share']:.0%} of the picture usable")
    print(f"stripes between the two shortest photos (percent, rows and columns should be alike): {res['shortest_pair_ripple_pct']}")
    for n in res["notes"]:
        print("NOTE:", n)
    print(res["verdict"])


def cmd_proof_image(a):
    lay = proof.compose(a.photo, width_mm=a.width, out_dir=a.out_dir, max_height_mm=a.max_height or None, name=a.name)
    print(f"wrote {lay['image_path']}")
    print(f"wrote {lay['layout_path']}")
    f = lay["source_found"]
    print(f"photo {f['file_px'][0]} x {f['file_px'][1]} px in the file, used as {f['used_px'][0]} x {f['used_px'][1]} px "
          f"(rotation tag {f['rotation_tag']}{', applied' if f['rotation_tag'] != 1 else ', nothing to do'}); "
          + (f"colour profile '{f['colour_profile']}' converted to sRGB" if f["colour_profile_applied"]
             else "no colour profile in the file, pixels taken as sRGB" if not f["colour_profile"]
             else f"colour profile '{f['colour_profile']}' NOT applied"))
    if f["warning"]:
        print(f"WARNING: {f['warning']}")
    photo_px_wide = (lay["photo_rect_mm"][2] - lay["photo_rect_mm"][0]) * lay["px_per_mm"]
    if f["used_px"][0] < photo_px_wide:
        print(f"WARNING: the photo is {f['used_px'][0]} px wide and the proof image holds it at {photo_px_wide:g} px, so it was enlarged")
    print(f"panel {lay['panel_mm'][0]:g} x {lay['panel_mm'][1]:g} mm; {len(lay['patches'])} patches of "
          f"{lay['patch_mm'][0]:g} x {lay['patch_mm'][1]:g} mm; fits the standard backlight board: {lay['fits_standard_board']}")
    if lay["photo_cropped_fraction"] > 0:
        print(f"the photo was cropped by {lay['photo_cropped_fraction']:.0%} of its height (top and bottom equally) to fit")
    print(f"Give the PNG to every generator and set the panel width to {lay['panel_mm'][0]:g} mm.")


def cmd_read_proof_handheld(a):
    """A proof print from hand-held photos at one camera setting (20 Dec 2026; litho/handheld.py)."""
    from . import handheld
    lay = proof.load_layout(a.layout)
    photos = [cardread.load_raw(p) for p in a.photos]
    flats = [cardread.load_raw(p) for p in (a.flat or [])]
    for p, ph in zip(list(a.photos) + list(a.flat or []), photos + flats):
        print(f"{Path(p).name}: {ph['lin'].shape[1]} x {ph['lin'].shape[0]}, shutter {ph['exposure']} s, ISO {ph['iso']}, {ph['model']}; {ph['note']}")
    corners = [tuple(float(v) for v in p.split(",")) for p in a.corners.split()] if a.corners else None
    res = handheld.read_proof(photos, lay, flats=flats, window=a.window, corners=corners,
                              picture_mm=a.picture_mm, frame_mm=a.frame_mm, gap_mm=a.gap_mm)
    meta = {"date": date.today().isoformat(), "print": a.label, "photos": " ".join(a.photos), "window photos": " ".join(a.flat or []),
            "method": "hand-held, one camera setting, each photo read on its own",
            "exposures_s": [ph["exposure"] for ph in photos], "iso": [ph["iso"] for ph in photos],
            "window exposures_s": [ph["exposure"] for ph in flats], "window iso": [ph["iso"] for ph in flats],
            "photo type": photos[0]["note"], "zero level from": res["zero_basis"], "notes": a.notes}
    proof.write_csv(res, lay, a.out, meta)
    print(f"wrote {a.out}")
    for i, e in enumerate(res["photos"]):
        print(f"print photo {i + 1}: outline {e['outline']}, {e['ppm']:.1f} px/mm, quarter turns {e['rot']}, mirrored {e['mirrored']}, "
              f"match {e['score'] if e['score'] is None else round(e['score'], 3)}; brightest patch {e['brightest_lin']:.2f} of the sensor's range; "
              f"lens-shading gain over the patches {e['gain_range'][0]:.2f} to {e['gain_range'][1]:.2f}")
        print(f"   zero level {np.round(e['zero_level'], 5).tolist()} of the white patch, from {e['zero_basis']}; band by side {e['band_share']}")
    print(proof.summary_line(res))
    print(f"the two white patches differ by {res['white_patches_differ']:.1%} (should be a few percent at most)")
    if "between_photos" in res:
        print(f"between the {len(res['photos'])} photos, patch by patch: median difference from their mean {res['between_photos']['median']:.2%}, max {res['between_photos']['max']:.1%}")
    print(f"reference: {res['open_basis']}")
    for n in res["notes"]:
        print(f"WARNING: {n}")


def cmd_read_proof(a):
    if a.handheld:
        return cmd_read_proof_handheld(a)
    lay = proof.load_layout(a.layout)
    frames, note = _frames(a.photos, a.exposures)
    flat = _frames(a.flat, a.flat_exposures)[0] if a.flat else None
    corners = [tuple(float(v) for v in p.split(",")) for p in a.corners.split()] if a.corners else None
    res = proof.read_proof(frames, lay, flat_frames=flat, corners=corners)
    meta = {"date": date.today().isoformat(), "print": a.label, "photos": " ".join(a.photos),
            "exposures_s": [round(t, 6) for _, t in frames], "photo type": note, "notes": a.notes}
    proof.write_csv(res, lay, a.out, meta)
    print(f"wrote {a.out}")
    print(f"picture outline: {res['outline']}; corners (pixels) {res['corners_px']}")
    print(proof.summary_line(res))
    print(f"the two white patches differ by {res['white_patches_differ']:.1%} (should be a few percent at most)")
    for n in res["notes"]:
        print(f"WARNING: {n}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("read")
    r.add_argument("--card", required=True, choices=list(cards.CARDS))
    r.add_argument("--nozzle", default="0.2", choices=["0.2", "0.4"])
    r.add_argument("--photos", nargs="+", required=True)
    r.add_argument("--exposures", nargs="*", type=float)
    r.add_argument("--flat", nargs="*")
    r.add_argument("--flat-exposures", nargs="*", type=float)
    r.add_argument("--no-foil", action="store_true")
    r.add_argument("--zero", default="foil", choices=["foil", "surround", "none"],
                   help="where the stray-light level comes from (default: the foil-covered cell)")
    r.add_argument("--zero-frac", nargs=3, type=float, metavar=("R", "G", "B"),
                   help="stray light as fractions of the mean open level, measured another way")
    r.add_argument("--handheld", action="store_true",
                   help="hand-held photos at one camera setting: each photo is read on its own; --flat are photos of "
                        "the bare window (card out, mask pieces left). No foil, zero from the mask band.")
    r.add_argument("--ref", default="plane", choices=["plane", "scale"],
                   help="hand-held: what the open cells set, the light's level and tilt (default) or its level only")
    r.add_argument("--window", default="auto", choices=["auto", "card", "diffuser"],
                   help="hand-held: what the lit area in the --flat photos is")
    r.add_argument("--corners")
    r.add_argument("--notes", default="")
    r.add_argument("--out", required=True)
    r.set_defaults(fn=cmd_read)
    f = sub.add_parser("fit")
    f.add_argument("--card1", required=True, nargs="+", help="readings file(s) of card 1; several prints of the card are averaged cell by cell")
    f.add_argument("--train", help="cell kinds fitted on, comma-separated (default white,ladder,white_x); the rest are held out and reported")
    f.add_argument("--skip", help="cell names left out altogether, comma-separated (cells beside open cells: H11,B12,G12)")
    f.add_argument("--parts", type=int, default=1, help="split each camera band into this many parts (see litho/optics.py)")
    f.add_argument("--inside", action="store_true", help="fit the reflection at the inside of the print's faces")
    f.add_argument("--stray", action="store_true", help="fit the camera's stray light alongside (never added to a prediction)")
    f.add_argument("--starts", type=int, default=1, help="starting points tried per band")
    f.add_argument("--check-groups", type=int, default=0, help="also run the left-out check: the mixes dealt into this many groups, "
                   "each predicted by a fit that never saw it (use it when --train names every kind, so no cell is held out)")
    f.add_argument("--card3")
    f.add_argument("--grey", action="store_true", help="the card-1 file is card 2 (grey on head 4)")
    f.add_argument("--nozzle", default="0.2", choices=["0.2", "0.4"])
    f.add_argument("--basis", required=True)
    f.add_argument("--out", required=True)
    f.set_defaults(fn=cmd_fit)
    c = sub.add_parser("check")
    c.add_argument("--a", required=True)
    c.add_argument("--b", required=True)
    c.set_defaults(fn=cmd_check)
    cr = sub.add_parser("check-raw")
    cr.add_argument("--photos", nargs="+", required=True)
    cr.add_argument("--exposures", nargs="*", type=float)
    cr.set_defaults(fn=cmd_check_raw)
    pi = sub.add_parser("proof-image")
    pi.add_argument("--photo", required=True)
    pi.add_argument("--width", type=float, default=100.0, help="panel width in mm, rim included")
    pi.add_argument("--max-height", type=float, default=proof.BOARD_LIT[1], help="mm; 0 for no limit")
    pi.add_argument("--out-dir")
    pi.add_argument("--name")
    pi.set_defaults(fn=cmd_proof_image)
    rp = sub.add_parser("read-proof")
    rp.add_argument("--layout", required=True)
    rp.add_argument("--photos", nargs="+", required=True)
    rp.add_argument("--exposures", nargs="*", type=float)
    rp.add_argument("--flat", nargs="*")
    rp.add_argument("--flat-exposures", nargs="*", type=float)
    rp.add_argument("--handheld", action="store_true",
                    help="hand-held photos at one camera setting; --flat are photos of the empty lit hole the print left, same setting")
    rp.add_argument("--window", default="auto", choices=["auto", "card", "diffuser"],
                    help="hand-held: what the lit area in the --flat photos is (card = the hole the print left)")
    rp.add_argument("--picture-mm", type=float, help="hand-held: the picture's real width in mm, for a print with a solid rim (proofs B and C: 96)")
    rp.add_argument("--frame-mm", type=float, default=0.0, help="hand-held: the rim's width in mm (proofs B and C: 1.5)")
    rp.add_argument("--gap-mm", type=float, default=0.4, help="hand-held: play between the print and the mask lid's window, each side")
    rp.add_argument("--corners")
    rp.add_argument("--label", default="", help="which print this is")
    rp.add_argument("--notes", default="")
    rp.add_argument("--out", required=True)
    rp.set_defaults(fn=cmd_read_proof)
    a = ap.parse_args()
    a.fn(a)
