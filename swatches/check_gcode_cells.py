"""Check the sliced G-code against the model, cell by cell.

For every cell and head, add up the plastic the G-code lays inside the cell and compare it
with the modelled volume. A ratio well under 1 means the slicer dropped features that are
too small for the nozzle (the dot patterns on card 3 are the ones at risk).

Run:  python check_gcode_cells.py card3 0.2
Written 1 Dec 2026 by Claude Fable 5.2. This checks the slicer's output, not a print.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "software"))
sys.path.insert(0, str(HERE))
from litho import cards, mesh, orca, threemf  # noqa: E402
import build_cards as bc  # noqa: E402

AREA = np.pi * (1.75 / 2) ** 2
_NUM = re.compile(r"([XYZE])(-?\d*\.?\d+)")


def extruded_by_cell(gcode: str, card: dict, step: float = 0.2):
    """Returns {(cell name, key): mm3} where key is T0..T3 before the pause and 'K' after it.
    Each extruding move is cut into pieces of about `step` mm so that long fill lines
    crossing several cells are shared out correctly."""
    sx, sy = cards.size(card["ncols"], card["nrows"])
    cx, cy = threemf.BED_CENTRE
    pitch = cards.CELL + cards.WALL
    segs = []                      # x0, y0, x1, y1, e, key index
    keys = ["T0", "T1", "T2", "T3", "K"]
    x = y = 0.0
    tool, after = 0, False
    for line in gcode.splitlines():
        if not line:
            continue
        if line[0] == "T" and len(line) <= 3 and line[1:2].isdigit():
            tool = int(line[1])
            continue
        if line.startswith(";PAUSE_PRINT"):
            after = True
            continue
        if not line.startswith(("G1 ", "G2 ", "G3 ")):
            continue
        vals = dict(_NUM.findall(line.split(";", 1)[0]))
        nx, ny = float(vals.get("X", x)), float(vals.get("Y", y))
        e = float(vals["E"]) if "E" in vals else 0.0
        if e > 0 and (nx != x or ny != y):
            segs.append((x, y, nx, ny, e, 4 if after else tool))
        x, y = nx, ny
    a = np.array(segs)
    n = np.maximum(1, np.ceil(np.hypot(a[:, 2] - a[:, 0], a[:, 3] - a[:, 1]) / step)).astype(int)
    idx = np.repeat(np.arange(len(a)), n)
    k = np.concatenate([np.arange(m) for m in n])
    t = (k + 0.5) / n[idx]
    px = a[idx, 0] + (a[idx, 2] - a[idx, 0]) * t - cx
    py = a[idx, 1] + (a[idx, 3] - a[idx, 1]) * t - cy
    vol = a[idx, 4] / n[idx] * AREA
    u, v = sx / 2 - px, sy / 2 - py
    c, r = np.floor((u - cards.FRAME) / pitch).astype(int), np.floor((v - cards.FRAME) / pitch).astype(int)
    inside = (c >= 0) & (c < card["ncols"]) & (r >= 0) & (r < card["nrows"]) &              ((u - cards.FRAME) - c * pitch <= cards.CELL) & ((v - cards.FRAME) - r * pitch <= cards.CELL)
    out: dict = {}
    key_i = a[idx, 5].astype(int)
    flat = (r * card["ncols"] + c) * 5 + key_i
    sums = np.bincount(flat[inside], weights=vol[inside], minlength=card["ncols"] * card["nrows"] * 5)
    for i in np.flatnonzero(sums):
        rc, ki = divmod(int(i), 5)
        rr, cc = divmod(rc, card["ncols"])
        out[(f"{'ABCDEFGHIJ'[rr]}{cc + 1}", keys[ki])] = float(sums[i])
    return out


def modelled_by_cell(card: dict, nozzle: str, h0: float):
    out: dict = {}
    for cell in card["cells"]:
        one = dict(card, cells=[cell])
        b = bc.cell_boxes(one, nozzle, h0)
        for f in "CMYWK":
            if b[f]:
                out[(cell.name, f)] = mesh.volume(b[f])
    return out


if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else "card3"
    nozzle = sys.argv[2] if len(sys.argv) > 2 else "0.2"
    card = cards.CARDS[name]()
    ps = orca.project_settings(nozzle)
    h0 = float(ps["initial_layer_print_height"])
    flow = float(ps["filament_flow_ratio"][0])
    suffix = sys.argv[3] if len(sys.argv) > 3 else ""
    g = (bc.OUT / f"{name}_n{nozzle.replace('.', '')}{suffix}.gcode").read_text(encoding="utf-8", errors="replace")
    ext, mod = extruded_by_cell(g, card), modelled_by_cell(card, nozzle, h0)
    tool_of = {"C": "T0", "M": "T1", "Y": "T2", "W": "T3", "K": "K"}
    labels = {c.name: c.label for c in card["cells"]}
    rows = []
    for (cell, f), v in sorted(mod.items()):
        e = ext.get((cell, tool_of[f]), 0.0)
        rows.append((cell, labels[cell], f, v, e, e / v / flow))
    bad = [r for r in rows if not 0.9 <= r[5] <= 1.1]
    ratios = np.array([r[5] for r in rows])
    print(f"{name} nozzle {nozzle}: {len(rows)} cell-filament volumes; extruded/modelled (flow ratio {flow} removed): "
          f"median {np.median(ratios):.3f}, min {ratios.min():.3f}, max {ratios.max():.3f}")
    print(f"outside 0.90-1.10: {len(bad)}")
    for r in sorted(bad, key=lambda r: r[5]):
        print(f"  {r[0]:>4} {r[1]:<8} {r[2]}  modelled {r[3]:7.2f} mm3  extruded {r[4]:7.2f} mm3  ratio {r[5]:.2f}")
