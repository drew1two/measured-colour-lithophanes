"""Swatch card layouts: one table drives the CAD model, the slicing and the reading.

Written 1 Dec 2026 by Claude Fable 5.2, from colour-lithophanes/PROJECT-PLAN.md section 5A.
Nothing here has been printed.

Conventions
-----------
* A stack is a list of runs (filament, layers) from the BED upward. The bed side is the
  side the viewer (and the camera) looks at; the top faces the backlight (plan D6).
* Filament codes: W white (head 4), C cyan (head 1), M magenta (head 2), Y yellow
  (head 3), K black (head 4, loaded at the one pause, plan D2). On card 2 head 4
  carries grey instead of white; the geometry is the same.
* Layer 0 is the first layer (height h0, from Snapmaker's profile); all others are h.
* The standard stack is: 1 white skin layer, then yellow, magenta, cyan, then white.
  The white skin keeps colour off the bed, so every colour layer is a normal 0.08 mm
  layer on top of plastic. (Our choice; a few cells test the alternatives.)
* Cells are addressed as seen from the bed side: row A at the top, column 1 at the left.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

HEADS = {"C": 1, "M": 2, "Y": 3, "W": 4, "K": 4}
LAYER_H = 0.08
CELL = 9.0      # mm
WALL = 1.5      # mm between cells
FRAME = 5.0     # mm outer border (labels)
# Sizes are chosen so a whole card sits inside the lit area of ONE standard lithophane
# backlight board (144 x 108 mm lit; Snapmaker and Bambu boards share that size):
# card 1 and 2 are 134.5 x 92.5 mm, card 3 is 92.5 x 92.5 mm.
LATTICE_LAYERS = 9          # frame and lattice height in layers (skin + 8): kept LOW so
                            # walls do not shade the cells from the backlight
WHITE_BASE = 8              # white layers behind the colour in the ladders ("fixed white base")
BAYER4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]])


@dataclass
class Cell:
    row: int
    col: int
    label: str
    kind: str                       # hole, white, ladder, pair, triple, white_x, order, ref, black, dither, target
    stack: list = field(default_factory=list)       # runs (filament, layers) from the bed up
    black: dict | None = None       # {"layers": n, "pattern": name, "arg": value} printed after the pause
    note: str = ""

    @property
    def name(self) -> str:
        return f"{'ABCDEFGHIJ'[self.row]}{self.col + 1}"

    def layers(self) -> int:
        return sum(n for _, n in self.stack) + (self.black["layers"] if self.black else 0)

    def count(self, fil: str) -> int:
        return sum(n for f, n in self.stack if f == fil)


def std(y=0, m=0, c=0, w=WHITE_BASE):
    """Standard stack: skin, yellow, magenta, cyan, white."""
    return [r for r in (("W", 1), ("Y", y), ("M", m), ("C", c), ("W", w)) if r[1] > 0]


def height(cell: Cell, h0: float, h: float = LAYER_H) -> float:
    n = cell.layers()
    return 0.0 if n == 0 else h0 + (n - 1) * h


def size(ncols: int, nrows: int) -> tuple[float, float]:
    return (2 * FRAME + ncols * CELL + (ncols - 1) * WALL, 2 * FRAME + nrows * CELL + (nrows - 1) * WALL)


def cell_origin_view(cell_or_rc, ncols=None) -> tuple[float, float]:
    """Top-left corner of a cell in view millimetres (u right, v down, origin top-left of the card)."""
    r, c = (cell_or_rc.row, cell_or_rc.col) if isinstance(cell_or_rc, Cell) else cell_or_rc
    return FRAME + c * (CELL + WALL), FRAME + r * (CELL + WALL)


# ------------------------------------------------------------------ card 1 (and 2)
def card1() -> dict:
    """Cyan, magenta, yellow, white: the standard kit. 12 x 8 = 96 cells.
    Card 2 is the same geometry printed with grey on head 4."""
    cells: list[Cell] = []

    def add(r, c, label, kind, stack, note=""):
        cells.append(Cell(r, c, label, kind, stack, None, note))

    # Row A: hole, then the white ladder (white layers behind the skin)
    add(0, 0, "HOLE", "hole", [], "open: the backlight itself; locator A1")
    for i, w in enumerate((2, 4, 6, 8, 10, 12, 15, 18, 22, 26, 31)):
        add(0, i + 1, f"W{w}", "white", std(w=w), "white ladder" + ("; the white base" if w == WHITE_BASE else ""))
    # Rows B-D: colour ladders 1-8 layers on the white base
    for r, f in ((1, "Y"), (2, "M"), (3, "C")):
        for n in range(1, 9):
            add(r, n - 1, f"{f}{n}", "ladder", std(**{f.lower(): n}), f"{f} ladder on the white base")
    add(1, 8, "W8b", "white", std(w=8), "repeat of the white base, placed beside the tallest cell on purpose: shade check")
    add(1, 9, "W37", "white", std(w=37), "white ladder, thickest")
    add(1, 10, "FOIL", "ref", std(w=37), "cover the back with kitchen foil: zero-light reference (lens flare)")
    add(1, 11, "DARK", "ref", std(8, 8, 8, 13), "darkest standard-kit stack at the tallest height")
    add(2, 8, "T333b", "triple", std(3, 3, 3), "repeat of Y3 M3 C3 (position check)")
    add(2, 9, "rT444", "order", [("W", 1), ("C", 4), ("M", 4), ("Y", 4), ("W", 8)], "Y4 M4 C4 in reverse order")
    add(2, 10, "nsM3", "order", [("M", 3), ("W", 9)], "no white skin: magenta is the first layer")
    add(2, 11, "HOLE", "hole", [], "open; locator C12")
    add(3, 8, "bwM4", "order", [("W", 9), ("M", 4)], "magenta BEHIND the white (faces the backlight)")
    add(3, 9, "W8c", "white", std(w=8), "repeat of the white base (position check)")
    add(3, 10, "Y2w3", "white_x", std(y=2, w=3), "colour on thin white (3 layers)")
    add(3, 11, "Y5w3", "white_x", std(y=5, w=3), "colour on thin white (3 layers)")
    # Rows E-G: pairs, then four triples at the end of each row
    combos = ((1, 1), (2, 2), (4, 4), (6, 6), (1, 4), (4, 1), (2, 6), (6, 2))
    triples = ((1, 1, 1), (2, 2, 2), (3, 3, 3), (4, 4, 4), (6, 6, 6), (8, 8, 8),
               (4, 1, 1), (1, 4, 1), (1, 1, 4), (6, 2, 2), (2, 6, 2), (2, 2, 6))
    for k, (r, (f1, f2)) in enumerate(((4, "YM"), (5, "YC"), (6, "MC"))):
        for i, (a, b) in enumerate(combos):
            add(r, i, f"{f1}{a}{f2}{b}", "pair", std(**{f1.lower(): a, f2.lower(): b}), "pair: checks the model")
        for i, (y, m, c) in enumerate(triples[4 * k:4 * k + 4]):
            add(r, 8 + i, f"Y{y}M{m}C{c}", "triple", std(y, m, c), "triple: checks the model")
    # Row H: holes at both ends, colour on thin and on thick white
    add(7, 0, "HOLE", "hole", [], "open; locator H1")
    wx = [(f, n, 3) for f in "MC" for n in (2, 5)] + [(f, n, 20) for f in "YMC" for n in (2, 5)]
    for i, (f, n, w) in enumerate(wx):
        add(7, 1 + i, f"{f}{n}w{w}", "white_x", std(**{f.lower(): n}, w=w),
            f"colour on {'thin' if w == 3 else 'thick'} white ({w} layers)")
    add(7, 11, "HOLE", "hole", [], "open; locator H12")
    assert len(cells) == 96 and len({(c.row, c.col) for c in cells}) == 96
    return {"id": 1, "name": "card1", "title": "CARD 1 CMY+W", "ncols": 12, "nrows": 8, "cells": cells,
            "locators": ["A1", "C12", "H12", "H1"], "pause_after_layers": None}


def card2() -> dict:
    d = card1()
    d.update(id=2, name="card2", title="CARD 2 CMY+GREY")
    for c in d["cells"]:
        c.note = c.note.replace("white", "grey")
    return d


# ------------------------------------------------------------------ card 3 (black last)
COMMON = 15     # layers in every black-topped cell before the pause (skin + 14): the common height
MAX_K = 6       # most black layers on any cell


def base(y=0, m=0, c=0):
    """A stack built up to the common height with white (plan D2 step 1)."""
    return std(y, m, c, w=COMMON - 1 - y - m - c)


def card3() -> dict:
    """Cyan, magenta, yellow, white, then black on head 4 after one pause. 8 x 8 cells.
    Every cell that gets black is first built to the same height in white."""
    cells: list[Cell] = []

    def add(r, c, label, kind, stack, black=None, note=""):
        cells.append(Cell(r, c, label, kind, stack, black, note))

    def k(n, pattern="solid", arg=None):
        return {"layers": n, "pattern": pattern, "arg": arg} if n else None

    # Row A: solid black ladder on the plain common-height base
    add(0, 0, "HOLE", "hole", [], None, "open; locator A1")
    for i, n in enumerate((0, 1, 2, 3, 4, 6)):
        add(0, 1 + i, f"K{n}", "black", base(), k(n), "solid black ladder" if n else "common-height base, no black")
    add(0, 7, "FOIL", "ref", base(), k(6), "cover the back with kitchen foil: zero-light reference")
    # Row B: one black layer as dots, coverage ladder (Bayer pattern, 2 x 2 pixel dots)
    for i, lev in enumerate((2, 4, 6, 8, 10, 12, 14)):
        add(1, i, f"D{lev}", "dither", base(), k(1, "bayer", lev), f"1 black layer as dots, nominal {lev / 16:.1%} cover")
    add(1, 7, "K0b", "black", base(), None, "repeat of the base without black")
    # Row C: dots in 2 and 3 layers, then the smallest checkers
    for i, (n, lev) in enumerate(((2, 4), (2, 8), (2, 12), (3, 4), (3, 8), (3, 12))):
        add(2, i, f"D{lev}x{n}", "dither", base(), k(n, "bayer", lev), f"{n} black layers as dots, nominal {lev / 16:.0%} cover")
    add(2, 6, "D1", "dither", base(), k(1, "bayer", 1), "1 black layer as dots, nominal 6% cover (the lightest tint)")
    add(2, 7, "Q2", "target", base(), k(1, "checker", 2), "checkerboard, 2 pixel squares")
    # Row D: larger checkers, bars, hole
    for i, s in enumerate((3, 4, 6)):
        add(3, i, f"Q{s}", "target", base(), k(1, "checker", s), f"checkerboard, {s} pixel squares: when do dots show through the white?")
    for i, s in enumerate((1, 2, 4, 8)):
        add(3, 3 + i, f"B{s}", "target", base(), k(3, "bars", s), f"black bars {s} pixels wide, 3 layers: sharpness through the white")
    add(3, 7, "HOLE", "hole", [], None, "open; locator D8")
    # Rows E-G: black over colour
    col = (("Y4", dict(y=4)), ("M4", dict(m=4)), ("C4", dict(c=4)), ("Y4M4", dict(y=4, m=4)))
    for i, (lab, kw) in enumerate(col):
        add(4, 2 * i, f"{lab}K0", "black", base(**kw), None, "colour on the common-height base, no black")
        add(4, 2 * i + 1, f"{lab}K1", "black", base(**kw), k(1), "the same with 1 black layer")
    for i, (lab, kw) in enumerate((("Y4C4", dict(y=4, c=4)), ("M4C4", dict(m=4, c=4)))):
        add(5, 2 * i, f"{lab}K0", "black", base(**kw), None, "colour on the common-height base, no black")
        add(5, 2 * i + 1, f"{lab}K1", "black", base(**kw), k(1), "the same with 1 black layer")
    add(5, 4, "T333K0", "black", base(3, 3, 3), None, "Y3 M3 C3 on the base, no black")
    add(5, 5, "T333K1", "black", base(3, 3, 3), k(1), "the same with 1 black layer")
    add(5, 6, "T333K3", "black", base(3, 3, 3), k(3), "the same with 3 black layers")
    add(5, 7, "Y4K3", "black", base(y=4), k(3), "yellow with 3 black layers")
    add(6, 0, "M4K3", "black", base(m=4), k(3), "magenta with 3 black layers")
    add(6, 1, "C4K3", "black", base(c=4), k(3), "cyan with 3 black layers")
    add(6, 2, "EV", "target", std(w=4), k(3, "half", "v"), "left half thin and bright, right half common height + 3 black: edge check")
    add(6, 3, "EH", "target", std(w=4), k(3, "half", "h"), "top half thin and bright, bottom half common height + 3 black: edge check")
    add(6, 4, "EW", "target", std(w=4), k(0) or {"layers": 0, "pattern": "half", "arg": "v"},
        "left half thin, right half common height, no black: the white step alone")
    for i, w in enumerate((4, 8, 11)):
        add(6, 5 + i, f"W{w}", "white", std(w=w), None, "white ladder, links to card 1")
    # Row H: holes, dots over colour, repeats
    add(7, 0, "HOLE", "hole", [], None, "open; locator H1")
    for i, (lab, kw) in enumerate((("Y4", dict(y=4)), ("M4", dict(m=4)), ("C4", dict(c=4)), ("T333", dict(y=3, m=3, c=3)))):
        add(7, 1 + i, f"{lab}D8", "dither", base(**kw), k(1, "bayer", 8), "colour with 1 black layer as 50% dots")
    add(7, 5, "K1b", "black", base(), k(1), "repeat of 1 solid black layer (position and purge check)")
    add(7, 6, "K3b", "black", base(), k(3), "repeat of 3 solid black layers")
    add(7, 7, "HOLE", "hole", [], None, "open; locator H8")
    assert len(cells) == 64 and len({(c.row, c.col) for c in cells}) == 64
    return {"id": 3, "name": "card3", "title": "CARD 3 BLACK LAST", "ncols": 8, "nrows": 8, "cells": cells,
            "locators": ["A1", "D8", "H8", "H1"], "pause_after_layers": COMMON}


# ------------------------------------------------------------------ black patterns
def pixel_pitch(nozzle: str) -> float:
    """Pattern pixel, a little over one line width: 0.25 mm on the 0.2 nozzle, 0.5 mm on the 0.4."""
    return {"0.2": 0.25, "0.4": 0.5}[nozzle]


def black_mask(black: dict, nozzle: str) -> np.ndarray:
    """Boolean mask over one cell, rows = v (down), columns = u (right), as seen from the bed side."""
    p = pixel_pitch(nozzle)
    n = int(round(CELL / p))
    vv, uu = np.mgrid[0:n, 0:n]
    pat, arg = black["pattern"], black.get("arg")
    if pat == "solid":
        return np.ones((n, n), bool)
    if pat == "bayer":       # dots are 2 x 2 pixels
        return BAYER4[(vv // 2) % 4, (uu // 2) % 4] < arg
    if pat == "checker":
        return ((vv // arg) + (uu // arg)) % 2 == 0
    if pat == "bars":
        return (uu // arg) % 2 == 0
    if pat == "half":
        return (uu >= n // 2) if arg == "v" else (vv >= n // 2)
    raise ValueError(pat)


def coverage(cell: Cell, nozzle: str) -> float:
    if not cell.black or not cell.black["layers"]:
        return 0.0
    return float(black_mask(cell.black, nozzle).mean())


CARDS = {"card1": card1, "card2": card2, "card3": card3}


def spec_rows(card: dict, nozzle: str, h0: float) -> list[dict]:
    rows = []
    for c in card["cells"]:
        half = c.black is not None and c.black["pattern"] == "half"
        rows.append({
            "card": card["name"], "cell": c.name, "label": c.label, "kind": c.kind,
            "stack_bed_up": " ".join(f"{f}{n}" for f, n in c.stack) or "-",
            "Y": c.count("Y"), "M": c.count("M"), "C": c.count("C"), "W": c.count("W"),
            "K_layers": c.black["layers"] if c.black else 0,
            "K_pattern": c.black["pattern"] if c.black else "",
            "K_arg": "" if not c.black or c.black.get("arg") is None else c.black["arg"],
            "K_cover": round(coverage(c, nozzle), 4),
            "height_mm": round(height(c, h0), 3) if not half else round(h0 + (COMMON - 1 + c.black["layers"]) * LAYER_H, 3),
            "note": c.note,
        })
    return rows
