"""Pictures for the forum entry, made from the raw photos the measurements used.

Written 21 Dec 2026 by Claude Fable 5.2 (the entry's judgement session). Run from `software\\`:

    python ..\\entry\\make_entry_images.py

Every picture is drawn the way the measurements treat the photos, so the pictures and the numbers agree:
the raw sensor values with the phone's own lens-shading map, the camera's three colour bands shown as sRGB,
the light of the empty lit hole taken as white (level and shape from the photos of the empty hole), and the
print straightened with the outline the reader found. No white balance, sharpening or colour change is
applied, and every print is drawn at the same scale and the same brightness. The files carry no camera
tags (no location, no date): they are written from pixel values alone.

Writes into `entry\\images\\`.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps
from scipy import ndimage

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "software"))
from litho import cardread, cards, colour, handheld  # noqa: E402

RES = ROOT / "results"
OUT = HERE / "images"
PROOF_FLATS = ["proof/final/IMG_20261221_223841.dng", "proof/final/IMG_20261221_223845.dng"]    # the empty hole, 21 Dec
PROOFS = {"B": "proof/final/IMG_20261221_221955.dng", "C": "proof/final/IMG_20261221_221833.dng"}
# Proof D (this generator with dot-mixing off, printed 22 Dec) is photographed on its own day, with its own photos
# of the empty hole. While PROOF_D is empty the pictures show B and C.
# 22 Dec: D's two photos were taken at 11:58 with no photo of the empty hole, so D is read against the empty hole of
# 21 Dec. Read with either of those photos alone, or with none, D's mean colour difference moves by 0.15 at most.
PROOF_D = "proof/IMG_20261222_115856.dng"
PROOF_D_FLATS = list(PROOF_FLATS)
FLATS = {"B": PROOF_FLATS, "C": PROOF_FLATS, "D": PROOF_D_FLATS}
if PROOF_D:
    PROOFS["D"] = PROOF_D
COVER_PRINTS = ["B", "C"]                                       # the prints shown under the card on the cover
CARD = "proof/1c/IMG_20261221_091652.dng"
CARD_FLATS = ["proof/IMG_20261221_101126.dng", "proof/IMG_20261221_101128.dng", "proof/IMG_20261221_101139.dng"]
PICTURE_MM, FRAME_MM, GAP_MM = 96.0, 1.5, 0.4
BG = (14, 14, 16)


def font(size):
    for name in ("arial.ttf", "segoeui.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def sample(arr, px):
    return np.stack([ndimage.map_coordinates(arr[..., c], [px[:, 1], px[:, 0]], order=1, mode="nearest") for c in range(3)], axis=1)


def draw(photo, h, to_units, size_mm, margin_mm, scale, open_at):
    """The print straightened: real millimetres -> picture. h maps the reader's own units to raw pixels,
    to_units turns real millimetres into those units, open_at(points in units) is the empty hole's light."""
    w = int(round((size_mm[0] + 2 * margin_mm) * scale))
    hgt = int(round((size_mm[1] + 2 * margin_mm) * scale))
    yy, xx = np.mgrid[0:hgt, 0:w]
    mm = np.c_[(xx.ravel() + 0.5) / scale - margin_mm, (yy.ravel() + 0.5) / scale - margin_mm]
    units = mm * to_units
    px = cardread.apply_h(h, units)
    val = sample(photo["lin"] * photo["gain"], px)
    t = val / np.maximum(open_at(units), 1e-9)
    rgb = colour.linear_to_srgb(np.clip(t, 0, 1)).reshape(hgt, w, 3)
    out = (rgb * 255).round().astype(np.uint8)
    # where the margin runs past the edge of the photo there is nothing to draw: leave the background colour
    ph_h, ph_w = photo["lin"].shape[:2]
    outside = (px[:, 0] < 0) | (px[:, 0] > ph_w - 1) | (px[:, 1] < 0) | (px[:, 1] > ph_h - 1)
    out[outside.reshape(hgt, w)] = BG
    return Image.fromarray(out)


def proof_fields(name, layout, _cache={}):
    """The backlight's shape under a proof, from the photos of the empty hole taken with that proof."""
    key = tuple(FLATS[name])
    if key not in _cache:
        size = layout["panel_mm"]
        hole = (FRAME_MM + GAP_MM) * size[0] / PICTURE_MM
        _cache[key] = [handheld.window_field(cardread.load_raw(str(RES / p)), size, "auto", margin=hole) for p in key]
    return _cache[key]


def labels():
    """What each print is called under its picture, and the line under the small ones."""
    if "D" in PROOFS:
        return ({"B": "Snapmaker's generator", "C": "This project's generator, dot-mixing on", "D": "This project's generator, dot-mixing off"},
                "Seen small: picture provided, Snapmaker's generator, this project's with dot-mixing on, and with it off")
    return ({"B": "Snapmaker's generator", "C": "This project's generator"},
            "Seen small: picture provided, Snapmaker's generator, this project's generator")


def proof_picture(name, layout, fields, scale, margin_mm=5.0):
    ph = cardread.load_raw(str(RES / PROOFS[name]))
    res = handheld.read_proof([ph], layout, flats=None, picture_mm=PICTURE_MM, frame_mm=FRAME_MM, gap_mm=GAP_MM)
    e = res["photos"][0]
    h, edge = e["h"], e["edge"]
    u_dir, v_dir = edge[1] - edge[0], edge[3] - edge[0]
    size = layout["panel_mm"]
    level = np.mean([np.array(f["per_unit"]) for f in fields], axis=0) * ph["exposure"] * ph["iso"]

    def open_at(units):
        inside = np.clip(units, 0, [size[0], size[1]])
        shape = np.mean([handheld.field_on_print(f, inside, u_dir, v_dir) for f in fields], axis=0)
        return shape * level

    k = size[0] / PICTURE_MM
    # the picture's origin is its own top-left corner; the rim lies outside it
    return draw(ph, h, k, (PICTURE_MM, PICTURE_MM * size[1] / size[0]), FRAME_MM + margin_mm, scale, open_at)


def card_picture(scale, margin_mm=5.0):
    card = cards.card1()
    size = cards.size(card["ncols"], card["nrows"])
    ph = cardread.load_raw(str(RES / CARD))
    flats = [cardread.load_raw(str(RES / p)) for p in CARD_FLATS]
    fields = [handheld.window_field(f, size, "card") for f in flats]
    rp = handheld.read_photo(ph, card)
    level = np.mean([np.array(f["per_unit"]) for f in fields], axis=0) * ph["exposure"] * ph["iso"]

    def open_at(units):
        inside = np.clip(units, 0, [size[0], size[1]])
        shapes = []
        for f in fields:
            fu = float(np.dot(f["u_dir"], rp["u_dir"])) < 0
            fv = float(np.dot(f["v_dir"], rp["v_dir"])) < 0
            shapes.append(handheld.field_at(f, inside, fu, fv))
        return np.mean(shapes, axis=0) * level

    im = draw(ph, rp["pose"], 1.0, size, margin_mm, scale, open_at)
    # the card's own millimetres run as its design is drawn; flat side down it faces the camera the other way
    # round, so turn the picture back to what the camera (and the eye) saw
    return im.transpose(Image.FLIP_LEFT_RIGHT) if rp["mirrored"] else im


def labelled(im, text, size=22):
    f = font(size)
    pad = int(size * 1.9)
    out = Image.new("RGB", (im.width, im.height + pad), BG)
    out.paste(im, (0, 0))
    d = ImageDraw.Draw(out)
    tw = d.textlength(text, font=f)
    d.text(((im.width - tw) / 2, im.height + int(size * 0.35)), text, fill=(235, 235, 235), font=f)
    return out


def row(images, gap=24):
    hgt = max(i.height for i in images)
    out = Image.new("RGB", (sum(i.width for i in images) + gap * (len(images) - 1), hgt), BG)
    x = 0
    for i in images:
        out.paste(i, (x, (hgt - i.height) // 2))
        x += i.width + gap
    return out


def stack(images, gap=24, pad=28):
    w = max(i.width for i in images)
    out = Image.new("RGB", (w + 2 * pad, sum(i.height for i in images) + gap * (len(images) - 1) + 2 * pad), BG)
    y = pad
    for i in images:
        out.paste(i, (pad + (w - i.width) // 2, y))
        y += i.height + gap
    return out


def main():
    OUT.mkdir(exist_ok=True)
    layout = json.load(open(RES / "proof" / "photo_proof.json"))
    lab, small_line = labels()

    s = 7.0                                                     # pixels per millimetre, the same for every print
    prints = {n: proof_picture(n, layout, proof_fields(n, layout), s) for n in PROOFS}
    card = card_picture(s)
    b = prints["B"]
    b.save(OUT / "proof_B_snapmaker_generator.jpg", quality=92)
    prints["C"].save(OUT / "proof_C_this_generator.jpg", quality=92)
    if "D" in prints:
        prints["D"].save(OUT / "proof_D_this_generator_dot_mixing_off.jpg", quality=92)
    card.save(OUT / "swatch_card_lit.jpg", quality=92)

    # the target the two generators were given, at the same scale and with the same border as the prints
    tgt = Image.open(RES / "proof" / "photo_proof.png").convert("RGB")
    inner = int(round(PICTURE_MM * s))
    tgt = tgt.resize((inner, int(round(inner * tgt.height / tgt.width))), Image.LANCZOS)
    framed = Image.new("RGB", b.size, BG)
    framed.paste(tgt, ((b.width - tgt.width) // 2, (b.height - tgt.height) // 2))

    cover_lab = {"B": "Snapmaker's generator", "C": "This project's generator"}     # the cover keeps its two plain labels
    target = labelled(framed, "Picture provided")              # the author's wording, 22 Dec 2026 (was "The picture asked for")
    shown = [labelled(prints[n], lab[n]) for n in prints]
    if "D" in prints:                                           # four pictures: two rows of two
        stack([row([target, shown[0]]), row(shown[1:])]).save(OUT / "proofs_target_B_C_D.jpg", quality=90)
    else:
        stack([row([target] + shown)]).save(OUT / "proofs_target_B_C.jpg", quality=90)

    # the same pictures small, as they look from across a room, and a close-up of each print's patches and picture
    small = [im.resize((im.width // 4, im.height // 4), Image.LANCZOS) for im in [framed] + list(prints.values())]
    crop = lambda im: im.crop((int(im.width * 0.30), int(im.height * 0.36), int(im.width * 0.80), int(im.height * 0.74)))   # noqa: E731
    big = lambda im: crop(im).resize((crop(im).width * 2, crop(im).height * 2), Image.LANCZOS)                              # noqa: E731
    close = row([labelled(big(prints[n]), lab[n] + ", close up") for n in prints])
    stack([labelled(row(small, gap=16), small_line, 18), close]).save(OUT / "proofs_small_and_close.jpg", quality=90)

    cover = stack([labelled(card, "The swatch card on the light box: 96 cells of Snapmaker's CMYK lithophane kit"),
                   row([labelled(prints[n], cover_lab.get(n, lab[n])) for n in COVER_PRINTS])])
    cover.save(OUT / "cover.jpg", quality=90)
    # two ordinary phone photos for the reply, written again from their pixels alone (no camera tags)
    for src, name in (("photos-2026-12-20/06-1c-top.jpg", "card_on_the_plate_unlit.jpg"),
                      ("photos-2026-12-20/08-card1c-backlit-handheld.jpg", "card_lit_ordinary_phone_photo.jpg")):
        im = ImageOps.exif_transpose(Image.open(RES / src)).convert("RGB")
        im.thumbnail((1600, 1600), Image.LANCZOS)
        Image.fromarray(np.asarray(im)).save(OUT / name, quality=90)

    for p in sorted(OUT.glob("*.jpg")):
        im = Image.open(p)
        print(p.name, im.size, "camera tags:", len(im.getexif()))


if __name__ == "__main__":
    main()
