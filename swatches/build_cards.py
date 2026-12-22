"""Build the swatch cards: CadQuery model -> Snapmaker Orca project (3MF) -> sliced G-code.

Run:  python build_cards.py [card1 card2 card3] [--nozzle 0.2 0.4] [--no-slice]

Written 1 Dec 2026 by Claude Fable 5.2. Layouts come from ../software/litho/cards.py.
Nothing here has been printed: slicer times are Snapmaker Orca's estimates.

15 Dec 2026 (Claude Fable 5.2): --black-head N puts card 3's black on another head than
white's (4) and writes <card>_n04_k<N>.*, leaving the head 4 files alone. The swap at the
pause only works on the head that is in use when the printer stops (shown by the pause
test of 15 Dec), and card 3's last layers before the pause are all white. So a small
"swap post" is added beside the card: white up to the layer below the pause, then one
layer in the black head's own colour, which makes that head the last one used before the
pause, then two layers of black, which is where the black starts after the swap. After
slicing, the G-code is checked: one pause, that head in use at it, no head change after.

Outputs in out/ for each card and nozzle:
  <card>_n02.3mf        project to open in Snapmaker Orca (four heads assigned; card 3 has the pause)
  <card>_n02.gcode      sliced from the command line
  <card>_n02.step       the CadQuery solids, for anyone who wants to edit the card
  <card>_n02_spec.csv   one row per cell: the stack that was modelled
  <card>_n02.png        layout as seen from the bed side (check this before printing)
  summary.json          print time, filament and head changes per file
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

import cadquery as cq
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "software"))
from litho import cards, mesh, orca, threemf  # noqa: E402

OUT = HERE / "out"
H = cards.LAYER_H
DISPLAY = {"C": "#0086D6", "M": "#EC008C", "Y": "#FCE300", "W": "#FFFFFF", "G": "#B8BCC0", "K": "#101010"}
PART_NAMES = {"C": "Cyan (head 1)", "M": "Magenta (head 2)", "Y": "Yellow (head 3)",
              "W": "White (head 4)", "K": "Black after the swap (head 4)"}
POST = 12.0         # swap post: side (mm)
POST_GAP = 8.0      # between the card's edge and the post (mm)
POST_BLACK = 2      # layers of black on top of the post


def swap_post(card: dict, h0: float, black_head: int) -> dict[str, list]:
    """Boxes for the swap post, per filament code. It stands on the -x side of the card
    (the model's left as it lies on the bed), level with the card's middle."""
    sx, _ = cards.size(card["ncols"], card["nrows"])
    n = card["pause_after_layers"]
    x1 = -sx / 2 - POST_GAP
    x0, y0, y1 = x1 - POST, -POST / 2, POST / 2
    own = {1: "C", 2: "M", 3: "Y"}[black_head]
    return {"W": [(x0, y0, 0.0, x1, y1, z_top(n - 1, h0))],
            own: [(x0, y0, z_top(n - 1, h0), x1, y1, z_top(n, h0))],
            "K": [(x0, y0, z_top(n, h0), x1, y1, z_top(n + POST_BLACK, h0))]}


def pause_head_check(gcode_path: Path, black_head: int, post_bed_xy) -> dict:
    """What the printer will be doing at the pause, read from the sliced file."""
    lines = gcode_path.read_text(encoding="utf-8", errors="replace").splitlines()
    pauses = [i for i, ln in enumerate(lines) if ln.startswith("M600")]
    tools = [(i, ln.strip()) for i, ln in enumerate(lines) if re.match(r"^T\d+\s*$", ln)]
    out = {"pauses": len(pauses)}
    if len(pauses) != 1:
        out["ok"] = False
        return out
    i = pauses[0]
    before = [t for j, t in tools if j < i]
    after = [t for j, t in tools if j > i]
    out["head_in_use_at_pause"] = before[-1] if before else None
    out["head_changes_after_pause"] = len(after)
    # where the first black goes: the first extruding move after the pause
    x = y = None
    first = None
    for ln in lines[i:]:
        if ln.startswith(("G1 ", "G0 ")):
            m = dict(re.findall(r"([XYE])(-?\d*\.?\d+)", ln.split(";")[0]))
            nx = float(m["X"]) if "X" in m else x
            ny = float(m["Y"]) if "Y" in m else y
            if "E" in m and float(m["E"]) > 0 and ("X" in m or "Y" in m) and x is not None:
                first = (round((x + nx) / 2, 1), round((y + ny) / 2, 1))
                break
            x, y = nx, ny
    out["first_black_at_bed_xy"] = first
    if first and post_bed_xy:
        bx0, by0, bx1, by1 = post_bed_xy
        out["first_black_on_post"] = bool(bx0 - 0.5 <= first[0] <= bx1 + 0.5 and by0 - 0.5 <= first[1] <= by1 + 0.5)
    out["ok"] = out["head_in_use_at_pause"] == f"T{black_head - 1}" and not after
    return out


def z_top(n_layers: int, h0: float) -> float:
    """Height of the top of the first n layers."""
    return 0.0 if n_layers <= 0 else h0 + (n_layers - 1) * H


def to_model(u0, v0, u1, v1, sx, sy):
    """A rectangle in view millimetres (bed side, u right, v down) -> model x0,y0,x1,y1.
    The bed side is seen from below, so x is mirrored."""
    return sx / 2 - u1, sy / 2 - v1, sx / 2 - u0, sy / 2 - v0


def cell_boxes(card: dict, nozzle: str, h0: float) -> dict[str, list]:
    """Boxes per filament code for every cell."""
    sx, sy = cards.size(card["ncols"], card["nrows"])
    boxes: dict[str, list] = {f: [] for f in "CMYWK"}
    p = cards.pixel_pitch(nozzle)
    for cell in card["cells"]:
        if not cell.stack:
            continue
        u0, v0 = cards.cell_origin_view(cell)
        x0, y0, x1, y1 = to_model(u0, v0, u0 + cards.CELL, v0 + cards.CELL, sx, sy)
        n = 0
        for fil, layers in cell.stack:
            boxes[fil].append((x0, y0, z_top(n, h0), x1, y1, z_top(n + layers, h0)))
            n += layers
        if not cell.black:
            continue
        mask = cards.black_mask(cell.black, nozzle)[::-1, ::-1]      # view -> model (both axes flip)
        xe = x0 + np.arange(mask.shape[1] + 1) * p
        ye = y0 + np.arange(mask.shape[0] + 1) * p
        if cell.black["pattern"] == "half":                          # build the masked half up to the common height
            assert n < cards.COMMON
            boxes["W"].extend(mesh.mask_runs_to_boxes(mask, xe, ye, z_top(n, h0), z_top(cards.COMMON, h0)).tolist())
            n = cards.COMMON
        assert n == cards.COMMON, f"{cell.name}: black must sit on the common height"
        if cell.black["layers"]:
            boxes["K"].extend(mesh.mask_runs_to_boxes(mask, xe, ye, z_top(n, h0), z_top(n + cell.black["layers"], h0)).tolist())
    return boxes


def frame_and_labels(card: dict, nozzle: str, h0: float):
    """The lattice plate with the cell openings, and the cyan labels inlaid in its first two layers.
    Returns (frame Workplane, labels Workplane)."""
    nc, nr = card["ncols"], card["nrows"]
    sx, sy = cards.size(nc, nr)
    zl = z_top(cards.LATTICE_LAYERS, h0)
    centres = []
    for r in range(nr):
        for c in range(nc):
            u0, v0 = cards.cell_origin_view((r, c))
            x0, y0, x1, y1 = to_model(u0, v0, u0 + cards.CELL, v0 + cards.CELL, sx, sy)
            centres.append(((x0 + x1) / 2, (y0 + y1) / 2))
    frame = (cq.Workplane("XY").box(sx, sy, zl, centered=(True, True, False))
             .faces(">Z").workplane().pushPoints(centres).rect(cards.CELL, cards.CELL).cutThruAll())
    # one corner is cut off so the card cannot be read the wrong way round: bottom-right as seen from the bed side
    bx, by = to_model(sx - 3.5, sy - 3.5, sx, sy, sx, sy)[:2]
    notch = cq.Workplane("XY").polyline([(bx - 0.01, by - 0.01), (bx + 3.5, by - 0.01), (bx - 0.01, by + 3.5)]).close().extrude(zl)
    frame = frame.cut(notch)

    depth = z_top(2, h0)
    size = 3.0
    labels = None

    def put(text, u, v, sz=size):
        nonlocal labels
        t = cq.Workplane("XY").text(text, sz, depth, halign="center", valign="center", kind="bold")
        t = t.mirror("YZ").translate((sx / 2 - u, sy / 2 - v, 0))        # mirrored: read from the bed side
        labels = t if labels is None else labels.add(t)

    pitch = cards.CELL + cards.WALL
    for c in range(nc):
        put(str(c + 1), cards.FRAME + c * pitch + cards.CELL / 2, cards.FRAME / 2)
    for r in range(nr):
        put("ABCDEFGHIJ"[r], cards.FRAME / 2, cards.FRAME + r * pitch + cards.CELL / 2)
    put(f"{card['title']}  N{nozzle} L{H:.2f}", sx / 2, sy - cards.FRAME / 2)
    solids = [s for o in labels.vals() for s in (o.Solids() if hasattr(o, "Solids") else [o])]
    lab = cq.Workplane("XY").newObject([cq.Compound.makeCompound(solids)])
    frame = frame.cut(lab)
    return frame, lab


def tess(wp, tol=0.02):
    vs, ts = [], []
    for o in wp.vals():
        v, t = o.tessellate(tol, 0.2)
        vs.append((np.array([[p.x, p.y, p.z] for p in v]).reshape(-1, 3), np.array(t, dtype=np.int64).reshape(-1, 3)))
    return mesh.merge(vs)


def render(card: dict, nozzle: str, h0: float, path: Path) -> None:
    """Layout as seen from the bed side, with nominal colours (not a prediction of the lit colour)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle

    sx, sy = cards.size(card["ncols"], card["nrows"])
    fig, ax = plt.subplots(figsize=(13, 13 * sy / sx + 0.4), dpi=110)
    ax.add_patch(Rectangle((0, 0), sx, sy, fc="#e9e9e9", ec="k", lw=0.6))
    rgb = {"C": (0, .53, .84), "M": (.93, 0, .55), "Y": (.99, .89, 0)}
    for cell in card["cells"]:
        u0, v0 = cards.cell_origin_view(cell)
        if not cell.stack:
            col = (1, 1, .85)
        else:
            col = np.ones(3)
            for f in "CMY":
                col = col * (np.array(rgb[f]) ** (cell.count(f) / 5.0))
            col = tuple(col * (0.985 ** cell.count("W")))
        ax.add_patch(Rectangle((u0, v0), cards.CELL, cards.CELL, fc=col, ec="k", lw=0.4))
        if cell.black:
            m = cards.black_mask(cell.black, nozzle)
            if cell.black["layers"]:
                rgba = np.zeros(m.shape + (4,))
                rgba[..., 3] = m * min(1.0, 0.45 + 0.15 * cell.black["layers"])
                ax.imshow(rgba, extent=(u0, u0 + cards.CELL, v0 + cards.CELL, v0), interpolation="nearest", zorder=3)
        lum = 0.3 * col[0] + 0.59 * col[1] + 0.11 * col[2]
        dark = lum < 0.5 or (cell.black and cell.black["layers"] and cards.coverage(cell, nozzle) > 0.6)
        ax.text(u0 + cards.CELL / 2, v0 + 3.2, cell.label, ha="center", va="center", fontsize=6.2,
                color="w" if dark else "k", zorder=5, fontweight="bold")
        hh = cards.spec_rows({"name": "", "cells": [cell]}, nozzle, h0)[0]["height_mm"]
        ax.text(u0 + cards.CELL / 2, v0 + 7.4, f"{hh:.2f}" if cell.stack else "open", ha="center", va="center",
                fontsize=5.2, color="w" if dark else "k", zorder=5)
    pitch = cards.CELL + cards.WALL
    for c in range(card["ncols"]):
        ax.text(cards.FRAME + c * pitch + cards.CELL / 2, cards.FRAME / 2, str(c + 1), ha="center", va="center", fontsize=8, color="#0086D6")
    for r in range(card["nrows"]):
        ax.text(cards.FRAME / 2, cards.FRAME + r * pitch + cards.CELL / 2, "ABCDEFGHIJ"[r], ha="center", va="center", fontsize=8, color="#0086D6")
    ax.set_xlim(-2, sx + 2); ax.set_ylim(sy + 2, -2); ax.set_aspect("equal"); ax.axis("off")
    ax.set_title(f"{card['title']} - nozzle {nozzle} mm, layers {H} mm, first layer {h0} mm - seen from the bed side "
                 f"(numbers: cell height in mm)", fontsize=9)
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def black_after_pause_mm3(gcode_path: Path, filament_d=1.75) -> float:
    """Volume extruded after the pause (all of it is black). Relative E (M83) is used by the U1 profile."""
    g = gcode_path.read_text(encoding="utf-8", errors="replace")
    i = g.find(";PAUSE_PRINT")
    if i < 0:
        return 0.0
    e = sum(float(x) for x in re.findall(r"^G[123] [^;\n]*?E(-?\d*\.?\d+)", g[i:], re.M))
    return e * np.pi * (filament_d / 2) ** 2


def build(name: str, nozzle: str, do_slice: bool, overrides: dict | None = None, suffix: str = "",
          black_head: int = 4) -> dict:
    card = cards.CARDS[name]()
    if not card["pause_after_layers"]:
        black_head = 4                      # no black on this card: nothing changes
    if black_head not in (1, 2, 3, 4):
        raise ValueError("black head must be 1 to 4")
    if black_head != 4:
        suffix = f"{suffix}_k{black_head}"
    grey = name == "card2"
    fils = [orca.SNAPSPEED[nozzle]] * 3 + [f"Snapmaker PLA Translucent @U1 {nozzle} nozzle" if grey else orca.SNAPSPEED[nozzle]]
    colours = [DISPLAY["C"], DISPLAY["M"], DISPLAY["Y"], DISPLAY["G" if grey else "W"]]
    ps = orca.project_settings(nozzle, filaments=fils, colours=colours, overrides=overrides)
    h0 = float(ps["initial_layer_print_height"])
    assert abs(float(ps["layer_height"]) - H) < 1e-9
    stem = f"{name}_n{nozzle.replace('.', '')}{suffix}"

    boxes = cell_boxes(card, nozzle, h0)
    frame, labels = frame_and_labels(card, nozzle, h0)
    meshes = {f: [mesh.boxes_mesh(boxes[f])] for f in "CMYWK"}
    meshes["W"].append(tess(frame))
    meshes["C"].append(tess(labels))
    post = swap_post(card, h0, black_head) if black_head != 4 else {}
    for f, b in post.items():
        meshes[f].append(mesh.boxes_mesh(b))
    heads = dict(cards.HEADS, K=black_head)
    names = dict(PART_NAMES, K=f"Black after the swap (head {black_head})")
    parts = []
    for f in "CMYWK":
        v, t = mesh.merge(meshes[f])
        if len(t):
            parts.append({"name": names[f].replace("White", "Grey") if grey else names[f],
                          "extruder": heads[f], "vertices": v, "triangles": t})
    pauses = []
    if card["pause_after_layers"]:
        pauses.append({"top_z": z_top(card["pause_after_layers"] + 1, h0), "type": threemf.GCODE_PAUSE,
                       "extruder": black_head, "color": DISPLAY["K"], "gcode": ps.get("machine_pause_gcode", "M600")})
    OUT.mkdir(exist_ok=True)
    src = OUT / f"{stem}.3mf"
    title = f"{card['title']} n{nozzle}" + (f" K{black_head}" if black_head != 4 else "")   # the name the printer shows
    info = threemf.write_project(src, parts, ps, title=title, pauses=pauses)

    # STEP of the solids (cells as boxes, frame, labels); dot patterns are left out of the STEP
    asm = cq.Assembly(name=stem)
    asm.add(frame, name="frame", color=cq.Color(1, 1, 1))
    asm.add(labels, name="labels", color=cq.Color(0, .53, .84))
    for f in "CMYW":
        if boxes[f]:
            sol = [cq.Solid.makeBox(b[3] - b[0], b[4] - b[1], b[5] - b[2], cq.Vector(b[0], b[1], b[2])) for b in boxes[f]
                   if (b[3] - b[0]) > 5]
            asm.add(cq.Compound.makeCompound(sol), name=f"cells_{f}")
    asm.save(str(OUT / f"{stem}.step"))

    rows = cards.spec_rows(card, nozzle, h0)
    with open(OUT / f"{stem}_spec.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    render(card, nozzle, h0, OUT / f"{stem}.png")

    sx, sy = cards.size(card["ncols"], card["nrows"])
    vol = {f: round(mesh.volume(boxes[f]), 1) for f in "CMYWK"}
    res = {"file": src.name, "card": name, "nozzle": nozzle, "first_layer_mm": h0, "size_mm": [round(sx, 1), round(sy, 1)],
           "cells": len(card["cells"]), "tallest_mm": max(r["height_mm"] for r in rows),
           "cell_volume_mm3": vol, **info}
    if do_slice:
        s = orca.slice_project(src, OUT)
        s.pop("gcode_bytes", None)
        res["slice"] = s
        if s.get("ok") and card["pause_after_layers"]:
            res["black_extruded_after_pause_mm3"] = round(black_after_pause_mm3(Path(s["gcode"])), 1)
            res["black_modelled_mm3"] = round(vol["K"] + mesh.volume(post.get("K", [])), 1)
            bed = None
            if post:
                b = post["K"][0]
                bed = (threemf.BED_CENTRE[0] + b[0], threemf.BED_CENTRE[1] + b[1],
                       threemf.BED_CENTRE[0] + b[3], threemf.BED_CENTRE[1] + b[4])
                res["swap_post_bed_xy"] = [round(q, 2) for q in bed]
            res["black_head"] = black_head
            res["pause_check"] = pause_head_check(Path(s["gcode"]), black_head, bed)
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*", default=["card1", "card2", "card3"])
    ap.add_argument("--nozzle", nargs="+", default=["0.2", "0.4"])
    ap.add_argument("--no-slice", action="store_true")
    ap.add_argument("--set", nargs="*", default=[], help="extra slicer settings key=value (experiments)")
    ap.add_argument("--suffix", default="", help="added to the output file names (experiments)")
    ap.add_argument("--black-head", type=int, default=4, help="head that takes the black at the pause (card 3)")
    a = ap.parse_args()
    summary_path = OUT / "summary.json"
    summary = json.loads(summary_path.read_text()) if summary_path.exists() else {}
    for name in a.cards:
        for nz in a.nozzle:
            r = build(name, nz, not a.no_slice, dict(x.split("=", 1) for x in a.set), a.suffix, a.black_head)
            summary[r["file"]] = r
            s = r.get("slice", {})
            print(f"{r['file']}: {r['size_mm']} mm, tallest {r['tallest_mm']} mm, {r['triangles']} triangles; "
                  f"slice ok={s.get('ok')} time={s.get('time_text')} g={s.get('filament_g')} "
                  f"head changes={s.get('tool_changes')} pauses={s.get('pauses')} layers={s.get('layers')}", flush=True)
            if "pause_check" in r:
                print(f"  pause check: {r['pause_check']}", flush=True)
                if not r["pause_check"].get("ok"):
                    print("  PAUSE CHECK FAILED: do not print this file", flush=True)
            OUT.mkdir(exist_ok=True)
            summary_path.write_text(json.dumps(summary, indent=1))
