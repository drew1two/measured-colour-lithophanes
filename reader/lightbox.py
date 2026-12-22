"""Light box for measuring swatch cards over a lithophane backlight board (CadQuery).

Run:  python lightbox.py
Written 1 Dec 2026 by Claude Fable 5.2. Unprinted; the board has not been seen.

NOTE, 22 Dec 2026 (Claude Fable 5.2): THIS BOX WAS AWKWARD TO USE AND IS NOT RECOMMENDED AS IT IS. It was drawn
before the board was seen. The cradle lifts the board 8 mm and our board's plug and cable need more below it (not
measured; about 50 mm was allowed), so
the board would not sit flat with the plug in: its socket end had to hang over the edge of a flat top, and the
box stood over it there. A print also does not drop into a cap's window once the cap is on the box; the cap goes
down over the print. Every figure in this project was read with this box and its caps, which is why they are
here. A reading does not need this box: what it needs is listed in GUIDE.md, step 3. If you build one, measure
your board, your plug and the bend of your cable first. `--lift H` (added the same day) sets how far the cradle
raises the board, in mm, with every command here; only the 8 mm rig for a 156 x 120 mm board has been printed.

Why: the backlight board is a grid of bare LEDs (Bambu's page lists 99 "beads" over
144 x 108 mm, so roughly 13 mm apart). A swatch cell is 9 mm, so the card must not sit
on the LEDs. This box holds a diffuser sheet 25 mm above the board, which blends the
LEDs into an even field, and a black mask keeps stray light out of the camera.

Parts (all print flat, no supports):
  box      a rectangular wall that stands over the board on the table, with a 45-degree
           ledge inside the top for the diffuser and a cable notch in the middle of each side
  diffuser a thin white plate that rests on the ledge (print in the kit's white; a sheet
           of white baking paper taped over the top also works)
  mask12   black plate, sits on the box, window for cards 1 and 2 (134.5 x 92.5 mm)
  mask3    black strip that drops into mask12's window beside card 3 (card 3 goes against the left edge)
  strips   four loose black strips (125 x 32 mm) to lay round a print that mask12's window does not
           fit, such as the square proof prints: two down the sides, two across the top and bottom

The real board (measured by the author, 19 Dec 2026): 156 x 120 x 1.58 mm, 99 LEDs (11 columns of 9), and its
USB-C socket is on the BACK face, in the middle of one 120 mm edge, opening outwards. Lying on a table
the board would rest on its socket and no plug would go in. So the board now sits on a printed cradle
(two rails LIFT mm tall), the box is LIFT mm taller to keep the diffuser the same distance from the
LEDs, and one short wall has a tall notch for the plug. Put the socket end at that wall.

CORRECTION, 20 Dec 2026 (Claude Fable 5.2): "opening outwards" was a misreading of the author's photo. The socket's
opening points straight out of the back face, so the plug goes in at right angles to the board and needs
about 50 mm below it, not LIFT (an allowance, not a measurement: note added 22 Dec 2026). The printed rig is used as it is: stand it at the edge of a table (or on a
stack of books 5 cm high) with the socket end about 25 mm past the edge, and the plug and cable hang down.
The rails and ties are clear of the socket and the plug passes just inside the box's short wall. The plug
notch is not used. A reprinted rig would need a hole in its base instead; none is planned.

Box, cradle and diffuser on one plate, white, head 4 (added 18 Dec 2026, cradle 19 Dec, Claude Fable 5.2):
    lightbox.py rig [--board 156 120] [--lift 8]
writes out/lightbox_rig.*. --board gives the board's measured outside size in mm and works with
every command here, so the box, the diffuser and the mask cap all follow one measurement.

Black masks on one plate, for a head other than 4 (added 15 Dec 2026 by Claude Fable 5.2):
    lightbox.py masks --head 1
writes out/lightbox_masks_k1.*: mask12 with two strips inside its window and two below it, all on that
head. Black was on head 1 that day (it shares cyan's head; it never goes through the white's head 4).
mask12 fits over a box 162.8 x 126.8 mm outside, so once it is printed the box is made to fit it.

Mask caps printed from the kit's own colours (added 20 Dec 2026 by Claude Fable 5.2):
    lightbox.py cap card      writes out/lightbox_cap_card.*   window for cards 1 and 2 (134.5 x 92.5 mm)
    lightbox.py cap proof     writes out/lightbox_cap_proof.*  window for the proof prints (99 x 99 mm)
The author would not use loose cardboard round the print and asked for a printed mask that fits the prints and
covers everything out to the outside of the box. Black is not allowed on the printer until proof C is off
the bed, so the cap is a solid plate of cyan, then magenta, then yellow, each on its own head: together
they block all three of the camera's bands. It drops over the box like a lid (a short skirt keeps it in
place) and the print lies in its window, on the diffuser. Cyan is printed first, so head 1 probes the bed
mesh and the cyan face is the one the camera sees; yellow faces the light. Thicknesses: see CAP_SLABS.

Board size used: 156 x 120 mm outer (Bambu AU product page, read 1 Dec 2026; Snapmaker's
guide gives the same). CHECK THE REAL BOARD WITH CALIPERS BEFORE PRINTING and change
BOARD below if it differs.

Heat (note added 12 Dec 2026): Bambu's Australian page gives the board's temperature during
operation as 70 C, above where PLA softens. This box is closed at the top, so it traps the
board's 5 W. Before printing it, run the real board as measurement-method step 4 says, and
add vents low in the walls or switch the diffuser to baking paper if it runs hot.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import cadquery as cq
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "software"))
from litho import cards, mesh, orca, threemf  # noqa: E402

OUT = HERE / "out"
BOARD = (156.0, 120.0)      # mm, outer size of the backlight board (listed; --board L W overrides it)
if "--board" in sys.argv:
    _i = sys.argv.index("--board")
    BOARD = (float(sys.argv[_i + 1]), float(sys.argv[_i + 2]))
CLEAR = 1.0                 # mm gap around the board
WALL = 2.4
LIFT = 8.0                  # the cradle raises the board this far, so a plug fits under it (socket on the back face)
if "--lift" in sys.argv:    # --lift H: your own plug and cable set this; only 8 mm has been printed
    LIFT = float(sys.argv[sys.argv.index("--lift") + 1])
HEIGHT = 27.0 + LIFT        # box height; the diffuser sits about 24 mm above the LEDs
LEDGE = 3.0                 # how far the ledge reaches in
DIFF_T = 0.6                # diffuser plate thickness
MASK_T = 1.2
NOTCH = (16.0, 7.0)         # vent notch width, height (three walls)
PLUG_NOTCH = (20.0, 12.0)   # the plug's notch, in the +x short wall: the socket end of the board goes there
# The cradle follows the board (changed 22 Dec 2026: until then it was 140 x 8 mm rails at +-51 mm whatever --board
# said, right only for the 156 x 120 mm board). For that board these give the same 140, 8 and 51.
RAIL = (BOARD[0] - 16.0, 8.0)   # cradle rail length (stops 8 mm short of each end of the board), width
RAIL_Y = BOARD[1] / 2 - 9.0     # rail centres, either side of the middle, 9 mm inside the board's long edges
TIE_X = round(BOARD[0] * 45.0 / 156.0, 1)   # where the two ties cross, either side of the middle

ix, iy = BOARD[0] + 2 * CLEAR, BOARD[1] + 2 * CLEAR          # inner opening
ox, oy = ix + 2 * WALL, iy + 2 * WALL


def box():
    seat = HEIGHT - DIFF_T - 0.4                              # top of the ledge
    outer = cq.Workplane("XY").box(ox, oy, HEIGHT, centered=(True, True, False))
    hole = cq.Workplane("XY").box(ix, iy, HEIGHT, centered=(True, True, False))
    b = outer.cut(hole)
    # ledge: a frame LEDGE wide whose underside slopes at 45 degrees, so it prints without support
    ring = (cq.Workplane("XY").workplane(offset=seat - LEDGE).rect(ix, iy).workplane(offset=LEDGE)
            .rect(ix, iy).loft(combine=True))
    core = (cq.Workplane("XY").workplane(offset=seat - LEDGE).rect(ix, iy).workplane(offset=LEDGE)
            .rect(ix - 2 * LEDGE, iy - 2 * LEDGE).loft(combine=True))
    b = b.union(ring.cut(core))
    for ang in (0, 90, 180, 270):
        nw, nh = PLUG_NOTCH if ang == 90 else NOTCH               # 90 degrees puts the notch in the +x wall
        n = cq.Workplane("XY").box(nw, WALL * 4, nh, centered=(True, True, False))
        r = (oy - WALL) / 2 if ang in (0, 180) else (ox - WALL) / 2
        n = n.translate((0, -r, 0)).rotate((0, 0, 0), (0, 0, 1), ang)
        b = b.cut(n)
    return b


def cradle():
    """Two rails the board lies on, joined by two flat ties so they stay parallel. Nothing touches the
    socket: the rails stop 8 mm short of each end and the ties are 1 mm thick and well inboard."""
    c = None
    for y in (-RAIL_Y, RAIL_Y):
        r = cq.Workplane("XY").box(RAIL[0], RAIL[1], LIFT, centered=(True, True, False)).translate((0, y, 0))
        c = r if c is None else c.union(r)
    for x in (-TIE_X, TIE_X):
        c = c.union(cq.Workplane("XY").box(8.0, 2 * RAIL_Y, 1.0, centered=(True, True, False)).translate((x, 0, 0)))
    return c


def diffuser():
    return cq.Workplane("XY").box(ix - 0.8, iy - 0.8, DIFF_T, centered=(True, True, False))


def mask12():
    sx, sy = cards.size(12, 8)
    lip = (cq.Workplane("XY").box(ox + 2 * 1.6 + 0.6, oy + 2 * 1.6 + 0.6, MASK_T + 4.0, centered=(True, True, False))
           .cut(cq.Workplane("XY").box(ox + 0.6, oy + 0.6, 4.0, centered=(True, True, False))))      # cap with a skirt
    win = cq.Workplane("XY").box(sx + 1.0, sy + 1.0, MASK_T + 4.0, centered=(True, True, False))
    return lip.cut(win).rotate((0, 0, 0), (1, 0, 0), 180).translate((0, 0, MASK_T + 4.0))             # print cap-side down


def mask3():
    """One black strip. Card 3 sits against the left edge of the mask12 window; this fills the rest."""
    sx, sy = cards.size(12, 8)
    s3 = cards.size(8, 8)[0]
    return cq.Workplane("XY").box(sx + 1.0 - s3 - 0.6, sy + 0.6, MASK_T, centered=(True, True, False))


STRIP = (125.0, 32.0)       # loose black strips: long enough to span the diffuser's short side


def strip():
    return cq.Workplane("XY").box(STRIP[0], STRIP[1], MASK_T, centered=(True, True, False))


def masks_plate(head: int):
    """mask12 and four strips placed on one plate (coordinates from the bed's centre), all on one head."""
    sx, sy = cards.size(12, 8)
    m = mask12()
    bb = m.val().BoundingBox()
    up = 36.5                                                  # shift the mask towards the back of the bed
    m = m.translate((-(bb.xmin + bb.xmax) / 2, -(bb.ymin + bb.ymax) / 2 + up, -bb.zmin))
    my = bb.ylen
    gap_in = (sy + 1.0 - 2 * STRIP[1]) / 3                     # two strips inside the window, even gaps
    ys = [up + gap_in / 2 + STRIP[1] / 2, up - gap_in / 2 - STRIP[1] / 2,
          up - my / 2 - 5.0 - STRIP[1] / 2, up - my / 2 - 5.0 - STRIP[1] - 4.0 - STRIP[1] / 2]
    parts = [to_part(m, "mask12", head)]
    for i, y in enumerate(ys):
        parts.append(to_part(strip().translate((0, y, 0)), f"strip{i + 1}", head))
    return parts


def build_masks(head: int):
    OUT.mkdir(exist_ok=True)
    colours = ["#0086D6", "#EC008C", "#FCE300", "#FFFFFF"]
    colours[head - 1] = "#000000"                              # the head that holds black for this print
    ps = orca.project_settings("0.4", filaments=[orca.SNAPSPEED["0.4"]] * 4, litho=False, colours=colours,
                               process="0.20mm Standard @Snapmaker U1 (0.4 nozzle)",
                               overrides={"enable_prime_tower": "0", "enable_support": "0", "brim_type": "no_brim"})
    name = f"lightbox_masks_k{head}"
    src = OUT / f"{name}.3mf"
    threemf.write_project(src, masks_plate(head), ps, title=f"LIGHTBOX MASKS K{head}")
    s = orca.slice_project(src, OUT)
    g = Path(s["gcode"]).read_text(encoding="utf-8", errors="replace") if s.get("ok") else ""
    xs, ys_, x, y = [], [], None, None
    import re
    for ln in g.splitlines():
        if ln.startswith(("G1 ", "G0 ")):
            mx, my_, me = re.search(r" X([-\d.]+)", ln), re.search(r" Y([-\d.]+)", ln), re.search(r" E([-\d.]+)", ln)
            if mx: x = float(mx.group(1))
            if my_: y = float(my_.group(1))
            if me and float(me.group(1)) > 0 and (mx or my_) and x is not None and y is not None:
                xs.append(x); ys_.append(y)
    res = {"ok": s.get("ok"), "time": s.get("time_text"), "grams": s.get("weight_g"), "layers": s.get("layers"),
           "max_z": s.get("max_z"), "tools_used": s.get("tools_used"), "head_changes": len(s.get("tools_used") or []) - 1,
           "pauses": s.get("pauses"), "m600": len(re.findall(r"^M600", g, re.M)),
           "extrusion_bed_x": [min(xs), max(xs)] if xs else None,
           "extrusion_bed_y": [min(ys_), max(ys_)] if ys_ else None,
           "gcode_bytes": s.get("gcode_bytes"), "head": head}
    res["pass"] = bool(res["ok"] and res["tools_used"] == [f"T{head - 1}"] and res["pauses"] == 0 and res["m600"] == 0)
    (OUT / f"{name}.json").write_text(json.dumps(res, indent=1))
    print(name, json.dumps(res, indent=1), flush=True)
    if not res["pass"]:
        print("MASK CHECK FAILED: do not print this file", flush=True)
    return res


def gcode_facts(s: dict) -> dict:
    """Heads used, pauses and where on the bed plastic is laid, from a slice result."""
    import re
    g = Path(s["gcode"]).read_text(encoding="utf-8", errors="replace") if s.get("ok") else ""
    xs, ys, x, y = [], [], None, None
    for ln in g.splitlines():
        if ln.startswith(("G1 ", "G0 ")):
            mx, my, me = re.search(r" X([-\d.]+)", ln), re.search(r" Y([-\d.]+)", ln), re.search(r" E([-\d.]+)", ln)
            if mx: x = float(mx.group(1))
            if my: y = float(my.group(1))
            if me and float(me.group(1)) > 0 and (mx or my) and x is not None and y is not None:
                xs.append(x); ys.append(y)
    return {"ok": s.get("ok"), "time": s.get("time_text"), "grams": s.get("weight_g"), "layers": s.get("layers"),
            "max_z": s.get("max_z"), "tools_used": s.get("tools_used"),
            "head_changes": len(s.get("tools_used") or []) - 1, "pauses": s.get("pauses"),
            "m600": len(re.findall(r"^M600", g, re.M)),
            "prime_tower_lines": len(re.findall(r"^;TYPE:Prime tower", g, re.M)),
            "extrusion_bed_x": [min(xs), max(xs)] if xs else None,
            "extrusion_bed_y": [min(ys), max(ys)] if ys else None, "gcode_bytes": s.get("gcode_bytes")}


def build_rig(head: int = 4):
    """Box, cradle and diffuser on one plate, one head (white): the box at the back with the cradle
    inside its footprint, the diffuser in front of it."""
    OUT.mkdir(exist_ok=True)
    gap = 5.0
    b, d, c = box(), diffuser(), cradle()
    dy = iy - 0.8
    b = b.translate((0, (dy + gap) / 2, 0))
    c = c.translate((0, (dy + gap) / 2, 0))
    d = d.translate((0, -(oy + gap) / 2, 0))
    ps = orca.project_settings("0.4", filaments=[orca.SNAPSPEED["0.4"]] * 4, litho=False,
                               process="0.20mm Standard @Snapmaker U1 (0.4 nozzle)",
                               overrides={"enable_prime_tower": "0", "enable_support": "0", "brim_type": "no_brim"})
    name = "lightbox_rig"
    src = OUT / f"{name}.3mf"
    threemf.write_project(src, [to_part(b, "box", head), to_part(c, "cradle", head), to_part(d, "diffuser", head)], ps,
                          title="LIGHTBOX RIG W4")
    res = gcode_facts(orca.slice_project(src, OUT))
    res.update({"head": head, "board_mm": list(BOARD), "box_outside_mm": [round(ox, 1), round(oy, 1), HEIGHT],
                "box_inside_mm": [round(ix, 1), round(iy, 1)], "diffuser_mm": [round(ix - 0.8, 1), round(dy, 1), DIFF_T],
                "lift_mm": LIFT, "plug_notch_mm": list(PLUG_NOTCH), "cradle_mm": [RAIL[0], 2 * RAIL_Y + RAIL[1], LIFT]})
    res["pass"] = bool(res["ok"] and res["tools_used"] == [f"T{head - 1}"] and res["pauses"] == 0
                       and res["m600"] == 0 and res["prime_tower_lines"] == 0
                       and res["extrusion_bed_y"][1] < 268 and res["extrusion_bed_x"][1] < 268)
    (OUT / f"{name}.json").write_text(json.dumps(res, indent=1))
    print(name, json.dumps(res, indent=1), flush=True)
    if not res["pass"]:
        print("RIG CHECK FAILED: do not print this file", flush=True)
    return res


# The cap: how thick each colour is. From the author's first real photo of card 1c on 20 Dec 2026 (over-exposed,
# no mask, so rough): each further 0.08 mm layer of cyan passed about 0.6 to 0.7 of the red, of magenta
# about 0.6 to 0.8 of the green and 0.7 of the blue, of yellow about 0.9 of what blue was left after its
# first layer. Carried on at the slower end of those rates, 1.8 mm of cyan, 1.2 mm of magenta and 1.0 mm
# of yellow together pass under 0.01% of the backlight in every band. NOT MEASURED: an estimate carried
# four decades past the data. The first photos with the cap on check it (the band beside the card).
CAP_SLABS = (("cyan", 1, 1.8), ("magenta", 2, 1.2), ("yellow", 3, 1.0))      # from the bed up: name, head, mm
CAP_SKIRT = (4.0, 1.6)      # the skirt: how far it reaches down the outside of the box, and its wall
CAP_FIT = 1.0               # total play between the skirt and the box (0.5 mm a side)
CAP_WIN = 0.8               # total play between the window and the print (0.4 mm a side)
CAP_PRINTS = {"card": cards.size(12, 8), "proof": (99.0, 99.0)}


def cap_parts(kind: str):
    """The cap as it lies on the bed: the plate down (its bed face is the top in use), the skirt standing
    up. One part for each colour slab, and the skirt in the last colour. Centred on the bed's centre."""
    w, h = CAP_PRINTS[kind][0] + CAP_WIN, CAP_PRINTS[kind][1] + CAP_WIN
    inx, iny = ox + CAP_FIT, oy + CAP_FIT
    outx, outy = inx + 2 * CAP_SKIRT[1], iny + 2 * CAP_SKIRT[1]
    parts, z = [], 0.0
    for name, head, t in CAP_SLABS:
        slab = (cq.Workplane("XY").box(outx, outy, t, centered=(True, True, False))
                .cut(cq.Workplane("XY").box(w, h, t, centered=(True, True, False))).translate((0, 0, z)))
        parts.append(to_part(slab, f"cap_{kind}_{name}", head))
        z += t
    skirt = (cq.Workplane("XY").box(outx, outy, CAP_SKIRT[0], centered=(True, True, False))
             .cut(cq.Workplane("XY").box(inx, iny, CAP_SKIRT[0], centered=(True, True, False))).translate((0, 0, z)))
    parts.append(to_part(skirt, f"cap_{kind}_skirt", CAP_SLABS[-1][1]))
    return parts, {"outside_mm": [round(outx, 1), round(outy, 1), round(z + CAP_SKIRT[0], 2)],
                   "plate_mm": round(z, 2), "window_mm": [round(w, 1), round(h, 1)],
                   "fits_over_mm": [round(inx, 1), round(iny, 1)], "box_outside_mm": [round(ox, 1), round(oy, 1)],
                   "print_mm": list(CAP_PRINTS[kind]),
                   "mask_beyond_window_mm": [round((outx - w) / 2, 1), round((outy - h) / 2, 1)]}


def build_cap(kind: str):
    import re
    OUT.mkdir(exist_ok=True)
    parts, dims = cap_parts(kind)
    ps = orca.project_settings("0.4", filaments=[orca.SNAPSPEED["0.4"]] * 4, litho=False,
                               process="0.20mm Standard @Snapmaker U1 (0.4 nozzle)",
                               # 100% infill with the profile's grid pattern makes the Orca window ask "Grid infill
                               # pattern doesn't support 100% density. Switch to rectilinear pattern?" (seen 20 Dec 2026;
                               # Yes is right, No would hollow the plate). Naming rectilinear here avoids the question.
                               overrides={"enable_prime_tower": "0", "enable_support": "0", "brim_type": "no_brim",
                                          "sparse_infill_density": "100%", "sparse_infill_pattern": "zig-zag"})
    name = f"lightbox_cap_{kind}"
    src = OUT / f"{name}.3mf"
    threemf.write_project(src, parts, ps, title=f"LIGHTBOX CAP {kind.upper()} CMY")
    s = orca.slice_project(src, OUT)
    res = gcode_facts(s)
    g = Path(s["gcode"]).read_text(encoding="utf-8", errors="replace") if s.get("ok") else ""
    order = []
    for t in re.findall(r"^T(\d)\s*$", g, re.M):                 # every head pick in the file, in order
        if not order or order[-1] != f"T{t}":
            order.append(f"T{t}")
    first = re.search(r"^T(\d)\s*$", g, re.M)
    res.update(dims)
    res.update({"heads_in_order": order, "first_tool_in_file": f"T{first.group(1)}" if first else None,
                "filament_g_by_head": s.get("filament_g"),
                "sparse_infill_lines": len(re.findall(r"^;TYPE:Sparse infill", g, re.M)),
                "slabs": [list(x) for x in CAP_SLABS]})
    want = [f"T{h - 1}" for _, h, _ in CAP_SLABS]
    res["pass"] = bool(res["ok"] and order == want and res["first_tool_in_file"] == want[0] and res["pauses"] == 0
                       and res["m600"] == 0 and res["prime_tower_lines"] == 0 and res["sparse_infill_lines"] == 0
                       and res["extrusion_bed_x"][0] > 2 and res["extrusion_bed_x"][1] < 268
                       and res["extrusion_bed_y"][1] < 268          # the lowest y is the printer's start line at the front edge
                       and abs(res["max_z"] - dims["outside_mm"][2]) < 0.11)   # the first layer is 0.25 mm in this profile
    (OUT / f"{name}.json").write_text(json.dumps(res, indent=1))
    print(name, json.dumps(res, indent=1), flush=True)
    if not res["pass"]:
        print("CAP CHECK FAILED: do not print this file", flush=True)
    return res


def to_part(wp, name, extruder):
    v, t = [], []
    for o in wp.vals():
        vv, tt = o.tessellate(0.05, 0.2)
        v.append((np.array([[p.x, p.y, p.z] for p in vv]), np.array(tt, dtype=np.int64)))
    vs, ts = mesh.merge(v)
    return {"name": name, "extruder": extruder, "vertices": vs, "triangles": ts}


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "rig":
        build_rig()
        sys.exit(0)
    if len(sys.argv) > 1 and sys.argv[1] == "cap":
        build_cap(sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else "card")
        sys.exit(0)
    if len(sys.argv) > 1 and sys.argv[1] == "masks":
        build_masks(int(sys.argv[sys.argv.index("--head") + 1]) if "--head" in sys.argv else 4)
        sys.exit(0)
    OUT.mkdir(exist_ok=True)
    # Every part prints on head 4 (changed 13 Dec 2026). Heads 1 to 3 hold cyan, magenta and yellow for the
    # whole project, so head 4 is the only one whose filament changes: white for the box and the diffuser,
    # black for the masks. Until this date the box and the masks were assigned to head 1, which holds cyan.
    parts = {"lightbox_box": (box(), 4), "lightbox_diffuser": (diffuser(), 4),
             "lightbox_mask12": (mask12(), 4), "lightbox_mask3": (mask3(), 4)}
    ps = orca.project_settings("0.4", filaments=[orca.SNAPSPEED["0.4"]] * 4, litho=False,
                               process="0.20mm Standard @Snapmaker U1 (0.4 nozzle)",
                               overrides={"enable_prime_tower": "0", "enable_support": "0", "brim_type": "no_brim"})
    summary = {}
    for name, (wp, ext) in parts.items():
        cq.exporters.export(wp, str(OUT / f"{name}.step"))
        bb = wp.val().BoundingBox()
        # centre each part on the bed
        wp2 = wp.translate((-(bb.xmin + bb.xmax) / 2, -(bb.ymin + bb.ymax) / 2, -bb.zmin))
        src = OUT / f"{name}.3mf"
        threemf.write_project(src, [to_part(wp2, name, ext)], ps, title=name)
        s = orca.slice_project(src, OUT)
        summary[name] = {"size_mm": [round(bb.xlen, 1), round(bb.ylen, 1), round(bb.zlen, 1)],
                         "time": s.get("time_text"), "grams": s.get("weight_g"), "ok": s.get("ok")}
        print(name, summary[name], flush=True)
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1))
