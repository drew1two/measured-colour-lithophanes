# Card 1 readings, the fitted colour model and proof C's file

**Written Mon 21 Dec 2026, 11:02 am (laptop clock), by Claude Fable 5.2 (judgement session).** Basis: the author's hand-held raw photos of this morning (Pixel 7 Pro, Open Camera, 1/501 s, ISO 48, room dark, printed mask lid on, cards flat side down), read with `software\litho` as it stood at 11:00 am. Everything here is my own run unless it says otherwise. One camera session only; nothing has been repeated on another day.

This replaces the findings in `card1-night-photos-2026-12-20-first-read.md` wherever the two disagree (that note read Sunday night's 1/90 s photos, which were clipped and had no backlight correction).

## What was read

| Card | Photos | Empty hole (lid on) |
|---|---|---|
| 1a (printed 12 Dec) | `proof\1a\IMG_20261221_092041.dng`, `proof\IMG_20261221_100857.dng` | `proof\IMG_20261221_101126.dng`, `101128`, `101139` |
| 1b (printed 13 Dec) | `proof\1b\IMG_20261221_091851.dng`, `proof\IMG_20261221_101014.dng` | the same three |
| 1c (printed 20 Dec) | `proof\1c\IMG_20261221_091652.dng`, `proof\1c\IMG_20261221_091735.dng` | the same three |

Readings files: `card1a_read_2026-12-21.csv`, `card1b_read_2026-12-21.csv`, `card1c_read_2026-12-21.csv`.

## Was the photo session good enough?

- **Nothing at the sensor's limit.** Brightest cell 0.26 to 0.30 of the range in the card photos; 0.63 in the empty-hole photos.
- **The empty-hole photos were taken from about 40% higher than the cards (operator's measurement). It did not matter.** After the backlight's shape is taken out, the four open squares of each card photo differ by 3 to 15% before the tilt of the phone is allowed for, and by **0.4 to 1.1% after** (1a 0.49 and 0.67%; 1b 0.44 and 0.46%; 1c 1.08 and 0.98%). No retake.
- **Sharpness:** cell edges spread over 0.67 to 1.07 mm at 13.2 to 13.9 px/mm (softer than Sunday night's 0.5 mm; cells are 9 mm and the middle half is read).
- **Stray light:** the lid 5 to 8 mm outside the card reads 0.33 to 0.42% of the open squares; 10 to 13 mm out, 0.27 to 0.34%. It is taken off as the zero.
- **A card's two photos against each other:** median difference from their mean 0.70% (1a), 0.46% (1b), 0.83% (1c); 95th percentile 6.7%, 2.1%, 3.1%; largest 12.1%, 8.8%, 11.2% (the largest are the darkest cells).
- **The same stack at three places on a card** (W8 at A5, B9, D10): within 1.2% on 1a, 0.8% on 1b, 2.9% on 1c.
- **Three cells are lit by an open square beside them**, the same on all three cards: H11 (C5w20, beside H12) reads 39% more red than the model gives, B12 (DARK, beside C12) reads twice the model, G12 is within 11% of it. They were left in the fit; leaving them out changes the colours predicted for proof C's stacks by 0.36 on average (largest 1.1, colour difference units).

## Do the three cards pass the same light? (the author's question)

**Yes, within a few per cent.**

| Compared | Median difference, red / green / blue | Middle two thirds of cells | `check`: colour difference mean, 95th pct, max |
|---|---|---|---|
| 1b against 1a | −0.3 / +0.2 / +0.5% | within −1.9 to +2.2% | 0.27, 0.49, 0.57 |
| 1c against 1a | +1.2 / +1.5 / +2.8% | −3.1 to +5.1% | 0.54, 1.15, 1.38 |
| 1c against 1b | +1.3 / +1.4 / +1.9% | −2.5 to +5.2% | 0.53, 1.21, 1.84 |

(Median and spread over the 50 cells that pass more than 2% in every band; `check` over all 92.)

Where 1c differs: the deep magenta squares pass 6 to 7.5% more green and the yellow squares 5 to 9% more blue than on 1a; cyan in red is within 3%; white is within 4%.

**Withdrawn:** this morning's first answer (1c darker in its deep colours by 11 to 26%). It came from Sunday night's photos: uneven backlight not corrected, green and blue scaled from one unclipped open square, and 1c lying half a turn round from the others.

## What the readings say about the filaments

- **The first layer of a colour takes out far more light than each later layer** (now on corrected readings, mean of three cards, stray light taken off). Drop in light per added layer, as absorbance: cyan in red 1.06, 0.66, 0.59, 0.55…; magenta in green 1.18, 0.62, 0.53, 0.42…; yellow in blue 1.12, 0.30, 0.18, 0.15….
- **Mixes pass less light than the single-colour ladders add up to:** median 14% less red, 13% less green, 28% less blue over the 37 pairs and triples; yellow with cyan the most (Y6C6: 0.0056 blue read, 0.016 from the ladders).
- **Reversed order (C10, cyan-magenta-yellow from the bed up) passes about twice the red** the model gives. The generator always lays yellow, magenta, cyan, so this does not touch proof C; the model should not be used for another order.

## Kit figures (mean of the three cards, camera stray light taken off)

Share of the backlight passed, red / green / blue:

| White only | Thickness | Passes |
|---|---|---|
| skin + 2 layers (A2) | 0.36 mm | 62.3 / 60.7 / 57.6% |
| skin + 4 (A3) | 0.52 mm | 54.2 / 51.9 / 48.2% |
| skin + 8 (A5; B9 and D10 agree) | 0.84 mm | 42.8 / 40.0 / 35.6% |
| skin + 18 (A9) | 1.64 mm | 23.9 / 21.0 / 16.7% |
| skin + 37 (B10) | 3.16 mm | 7.7 / 6.0 / 3.9% |

The three cards differ on these cells by up to 1 to 5%.

One 0.08 mm layer of colour between the skin and 8 layers of white, against the same white without it (red / green / blue): cyan 34.5 / 53.5 / 75.3%; magenta 68.4 / 30.8 / 43.0%; yellow 89.9 / 83.5 / 32.6%.

Each further layer passes this share of what the layer before left, in the colour's own band (layers 1 to 8): cyan in red 34, 51, 55, 57, 62, 69, 76, 85%; magenta in green 31, 54, 59, 66, 72, 77, 80, 81%; yellow in blue 33, 74, 84, 86, 90, 91, 93, 93%. (The last cyan and magenta steps are close to the stray-light floor and are the least certain.) Eight layers pass 1.6% (cyan, red), 2.3% (magenta, green), 12.4% (yellow, blue).

## Choosing the form of the model

Chosen by a left-out check, not by fit: ladders always fitted; the 41 mixes dealt into six groups; each group predicted by a fit that never saw it.

| Form | Left-out mixes: typical error R / G / B | 90th pct | Colour difference mean | 95th pct |
|---|---|---|---|---|
| one part (the simple model), with stray light | 7 / 25 / 45% | 38 / 72 / 160% | 5.76 | 12.5 |
| one part, inside reflection | 13 / 22 / 26% | 26 / 44 / 68% | 3.34 | 6.9 |
| two parts | 11 / 17 / 15% | 31 / 37 / 33% | 2.78 | 5.7 |
| two parts, inside reflection | 8 / 9 / 14% | 28 / 24 / 36% | 1.99 | 6.3 |
| three parts | 8 / 9 / 9% | 23 / 34 / 23% | 1.75 | 3.7 |
| **three parts, inside reflection** | **5 / 3 / 5%** | **14 / 11 / 18%** | **0.84** | **1.96** |

Repeated with a different dealing of the groups: three parts with inside reflection 0.80 (95th pct 1.62); two parts with inside reflection 2.18.

Fitted on the ladders alone (as the method note first described), no form predicts the mixes (typical error above 50% in red and above 100% in blue for every form): the pairs have to be in the fit.

## The model used: `model_n04_2026-12-21.json`

- Mean of the three cards, all 91 printed cells fitted, three parts per band, inside reflection, camera stray light fitted alongside.
- Fit: median 2.2 / 1.9 / 2.0% of the reading, 90th percentile 9.7 / 7.6 / 8.3%.
- Left-out check (written into the file): typical 5 / 3 / 5%, 90th pct 14 / 11 / 18%, largest 56 / 50 / 49% (the darkest cells); colour difference mean 0.84, 95th pct 1.96, max 5.71. For the 20 mixes above 1% in every band: typical 4 / 3 / 4%, colour difference mean 0.87, 95th pct 2.0.
- Camera stray light: 0.26 / 0.18 / 0.16% of the backlight. **Below about that a cell is not measured by this method.**
- Worst fitted cells: C10 (reversed order) 5.6; D9 (bwM4) 2.5; H11 2.5; B10 (W37) 2.0; B12 1.4.

Not to be read as physics: the inside reflection (0.49 / 0.64 / 0.50) and the surface factor (1.38 / 1.5 / 1.5, two on their limit) are not separately determined (raising the limit moved both and did not improve prediction); yellow's very large numbers sit in slices of 2% and 5% of the red and green bands and mean only "yellow blocks that slice". The colour differences treat the camera's three bands as sRGB; they compare prints with each other and with targets the same way, and are not colorimeter figures.

## Generator change found on the first real file

The first proof C from this model came out washed out (contrast used 10.8 : 1, 0.7 g of colour in 14 g). Cause: in standard mode (no black) the generator set the darkest tone from the thickest all-white stack (L 42). Now the darkest tone is the darkest near-grey stack that still passes at least the camera's stray light in every band (`generate.palette()`; checked in `tests\test_generate.py`). On this kit that is 2 yellow, 3 magenta, 5 cyan under 5 white at 24 layers, L 3.9.

## Proof C's file

`results\proof\proofC.3mf`, reference slice `proofC.gcode`, figures `proofC_quote.json`. From `software\`:

```powershell
python -m litho.generate ..\results\proof\photo_proof.png --model ..\results\model_n04_2026-12-21.json --out ..\results\proof --mode standard --nozzle 0.4 --width 96 --frame 1.5 2.5 --name proofC --view relief --max-layers 24
```

| | |
|---|---|
| Time, material | 3 h 36 min 58 s; cyan 1.16 g, magenta 0.71 g, yellow 0.48 g, white 13.42 g (15.77 g) |
| Layers | 30 (picture up to 2.04 mm, rim 2.52 mm); 29 filament changes; no pause |
| First tool | T3 (head 4 probes the mesh) |
| Settings | identical to the reviewed dry-run file (613 settings; only result lines differ) |
| Way round | from above: patch strip along the front, cyan patch front left, white front right (checked from where each colour is laid) |
| Relief | 137 single pixels stand 1 mm or more above all four neighbours, 118 sit 1 mm or more below; a lone pixel stands at most 1.44 mm proud; largest step between neighbours 1.6 mm |
| Contrast used | 306 : 1 |
| Plastic laid against the plan | inside the panel the reference slice lays 93.8% (cyan), 93.0% (magenta), 94.2% (yellow) and 94.8% (white) of the plan's volume: the same share for every filament, so the single dots (9 to 21% of the colour) are not being dropped |

**What to expect from the patches if the model were exact** (colour difference from the targets): greys and black 1.2 to 2.6; skin tones 6.4 and 2.2; dark blue 2.5; yellow 5.0; blue 6.0; red 9.6; magenta 10.5; green 10.6; cyan 15.1; mean 4.9. The saturated targets are outside what this kit can show, whoever generates the file.

Why 24 layers and not the default 38: the predicted patch colours are the same (mean 4.9 against 4.75), white over colour is at most 22 layers (4 in the middle of the range; the cards hold 3, 8 and 20), and the print is half an hour shorter (38 layers: 4 h 6 min 54 s).

## Not verified

- A second photo session (the 1/90 s set of Sunday night could serve as a rough check; not run).
- Whether the first-layer effect is the filament or the way the first colour layer prints on the skin.
- The model below the stray-light floor, and for any order other than yellow, magenta, cyan.
- Proof C on the printer: nothing has been printed from this model yet.
