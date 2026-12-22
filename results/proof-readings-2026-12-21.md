# Proof prints B and C read: Snapmaker's generator against this one

- **Written:** Mon 21 Dec 2026, 10:56 pm Brisbane, by Claude Fable 5.2 (the judgement session).
- **Basis:** the author's hand-held raw photos of 21 Dec 2026, 22:17 to 22:38, in `results\proof\final\` (Pixel 7 Pro, 1/501 s, ISO 48, room dark, proof lid on the light box, each print flat side down on the diffuser). Read with `software\litho\handheld.py` through `python -m litho.measure read-proof --handheld`. The figures are in `proofB_read_2026-12-21.csv` and `proofC_read_2026-12-21.csv`; everything else here was worked out from those two files and the photos by scripts in the session's scratchpad, which are not kept.
- **Proof D was added on Tue 22 Dec 2026** (this generator without dots): see the last section. Everything above it is as written on 21 Dec.
- **What the two prints are:** the same photo with a strip of 16 test patches (`proof\photo_proof.png`, layout `proof\photo_proof.json`), 99 mm square. **Proof B** came from Snapmaker's Color Lithophane Generator and was printed on 13 Dec (print 4). **Proof C** came from this project's generator and the light model fitted from the three cards (`model_n04_2026-12-21.json`) and was printed on 21 Dec (print 11). Same printer, plate, filament and firmware.

## The result

| | Proof B (Snapmaker's generator) | Proof C (this generator) |
|---|---|---|
| Mean colour difference from the target, 16 patches (CIEDE2000) | **13.7** | **6.4** |
| 95th percentile, worst patch | 25.6, 27.2 (grey L60) | 12.9, 15.4 (cyan) |
| Contrast, brightest patch over darkest (luminance) | **46 to 1** | **108 to 1** |
| White patch passes, of the backlight (red / green / blue) | 39% / 37% / 33% | 60% / 59% / 55% |
| Black patch passes | 1.55% / 0.65% / 0.43% | 0.58% / 0.54% / 0.56% |
| Photos used | four | two |

Colour differences are against each print's own white patch, treating the camera's three bands as sRGB: they compare the prints with each other and with the target and are not colorimeter figures.

- **Proof C is about twice as close to the target and has more than twice the contrast.**
- **Proof B's greys are brown and too dark.** Its grey L60 patch reads L 36, a 8, b 15, and its black patch passes 3.6 times as much red as blue. Proof C's five greys are neutral (a within 1, b between 0 and minus 4) and within 3 to 7 of their targets.
- **Proof C is furthest off on the strong colours:** cyan 15.4, green 12.0, magenta 11.6, red 9.4. The model had said the kit's filaments cannot reach them (predicted 15.1, 10.6, 10.6 and 9.6).
- **Proof C is coarse to look at.** Its pale tones and greys are mixes of 1 mm dots, which show at arm's length; proof B is smooth and posterised. The author, 21 Dec: it "would look more natural" from far enough away, but "just doesn't look natural within a few meters because the dots are so large".
- **Proof C took 2.4 times as long to print** (3 h 49 min from the first layer to the end against 1 h 37 min).

## Patch by patch

| Patch | Target | B: light passed, % (R / G / B) | B: colour difference | C: light passed, % (R / G / B) | C: colour difference | C: the model's prediction, % (R / G / B) | C: prediction against target |
|---|---|---|---|---|---|---|---|
| P01 | white | 39.1 / 37.1 / 32.6 | 0.2 | 60.9 / 59.0 / 55.2 | 0.3 | 59.4 / 57.1 / 54.4 | 0.0 |
| P02 | grey L80 | 31.7 / 29.4 / 25.1 | 7.7 | 32.7 / 33.8 / 33.3 | 3.0 | 33.8 / 33.2 / 31.4 | 1.2 |
| P03 | grey L60 | 5.64 / 2.99 / 1.57 | 27.2 | 16.9 / 17.7 / 17.7 | 3.2 | 18.2 / 17.4 / 16.2 | 1.9 |
| P04 | grey L40 | 2.45 / 1.62 / 0.97 | 13.9 | 8.77 / 9.14 / 9.64 | 6.9 | 7.63 / 7.19 / 7.14 | 2.6 |
| P05 | grey L20 | 1.87 / 0.78 / 0.55 | 11.8 | 2.51 / 2.60 / 2.47 | 3.7 | 2.19 / 2.17 / 2.05 | 2.2 |
| P06 | black | 1.55 / 0.65 / 0.43 | 15.2 | 0.58 / 0.54 / 0.56 | 5.2 | 0.26 / 0.25 / 0.24 | 2.3 |
| P07 | skin, light | 34.0 / 32.0 / 28.1 | 16.7 | 42.4 / 27.7 / 20.4 | 6.3 | 42.4 / 30.1 / 24.2 | 6.4 |
| P08 | skin, dark | 4.07 / 2.15 / 1.09 | 7.0 | 12.5 / 6.74 / 3.84 | 6.5 | 11.3 / 4.98 / 2.61 | 2.2 |
| P09 | cyan | 7.84 / 11.7 / 14.4 | 17.6 | 20.8 / 29.3 / 36.3 | 15.4 | 18.6 / 26.9 / 34.4 | 15.1 |
| P10 | magenta | 13.6 / 3.28 / 4.01 | 17.2 | 35.2 / 11.5 / 16.4 | 11.6 | 31.3 / 9.64 / 14.4 | 10.6 |
| P11 | yellow | 31.0 / 24.8 / 6.69 | 5.2 | 48.8 / 41.9 / 12.6 | 5.5 | 47.5 / 40.8 / 11.6 | 5.0 |
| P12 | red | 12.2 / 2.62 / 1.19 | 11.4 | 27.1 / 7.60 / 3.24 | 9.4 | 26.5 / 6.99 / 2.77 | 9.6 |
| P13 | green | 3.33 / 5.44 / 2.12 | 24.2 | 20.5 / 25.3 / 9.45 | 12.0 | 17.3 / 22.4 / 7.73 | 10.6 |
| P14 | blue | 2.61 / 2.02 / 4.12 | 19.4 | 4.10 / 10.4 / 22.4 | 7.8 | 2.44 / 7.76 / 19.5 | 6.0 |
| P15 | dark blue | 1.77 / 0.77 / 0.52 | 25.0 | 1.41 / 2.45 / 8.11 | 5.1 | 0.88 / 1.77 / 7.41 | 2.5 |
| P16 | white (repeat) | 39.5 / 37.6 / 33.2 | 0.2 | 59.8 / 58.7 / 55.0 | 0.3 | 59.4 / 57.1 / 54.4 | 0.0 |

"The model's prediction" is the mean light of the stacks the generator placed in the middle half of each patch, by the model the print was made from.

## How well the model predicted proof C

- **The white patch reads 0.7% to 3.3% above the prediction** (60.9 / 59.0 / 55.2% and 59.8 / 58.7 / 55.0% read, 59.4 / 57.1 / 54.4% predicted). The prediction came from cards read against their own open squares; the reading here came from photos of the empty hole. The two routes agree.
- **Over the 16 patches the reading differs from the prediction by a mean colour difference of 2.6** (worst 5.2, blue), and by a median of 11%, 11% and 14% of the light in red, green and blue. On mixes left out of the fit on the cards the model's mean was 0.84. So the model is less good on a real picture than on the card it was fitted to.
- **Dark patches pass more light than predicted.** The black patch passes 0.56% of the backlight where the model said 0.25%; grey L40 reads 15 to 35% high, blue 68% high in red. Light spreading sideways inside the print from brighter neighbours, and the camera's own stray light inside a bright picture, are both likely; neither is in the model, and they were not told apart. This is why the print's contrast is 108 to 1 where the plan said 306 to 1.
- **The plan predicted a mean colour difference of 4.9 from the target; the print reads 6.4.**

## Checks

- **Found by itself in all six photos:** the picture's edge, no quarter turn, not mirrored (so flat side down, which the author confirmed). Patch pattern match 0.93 (B) and 0.99 (C).
- **Photo to photo:** read one by one, proof B's four photos give 13.7 to 13.8 and 44.8 to 47.7; proof C's two give 6.4 and 6.4, 106.0 and 109.1. The white patch's level differs by up to 11% between proof B's photos (the hand-held phone), which does not bear on colours or contrast.
- **The light through the proof lid's hole** (from the two empty-hole photos): over the whole picture the dimmest point is 0.76 to 0.80 of the brightest (green); over the 16 patches it is even to within 4.5% (0.955 to 1.023 of the mean).
- **The two white patches,** at opposite ends of the strip, agree to 1.4% (B) and 0.9% (C) after the empty-hole photos are applied. Without them proof C's differed by 3.3%.
- **Without the empty-hole photos** (each print against its own white only): 13.85 and 44.9 (B), 6.51 and 105.5 (C). **With all three empty-hole photos in the folder** instead of the two the author named: 13.73 and 45.4, 6.44 and 105.5.
- **Which way round the phone was held:** the reader takes it to be the same for the empty-hole photos as for the print photos. The lid's outer edge shows in several photos of both kinds and puts the box's long side along the top of the frame in all of them, so a quarter turn is ruled out. Half a turn is not ruled out by the edge, but it would make the white patches disagree by 6.2% and 3.8%, and would give 13.85 and 48.8 (B), 6.54 and 113.6 (C). So the comparison stands either way.

## Limits

- **One photo session, one phone, one backlight board, one print of each proof.**
- **The contrast figures are known to about 10%.** A proof has no open squares, so the phone's tilt is not taken out as it is for a card: across the morning's card photos the slope of the light differed from the empty-hole photos by 4% to 19% from one hand-held photo to the next.
- **Proof C's black patch is near the reading's floor.** It passes 0.56% of the backlight; the stray light taken off is 0.26% (0.43% of the white patch). Its contrast may be higher than 108 to 1; it is not lower.
- **Light the print throws back into the box is not allowed for,** so every patch reads a little high by the same factor. Colours against the print's own white, and contrast, are not affected.
- **A fault in the reader was found and fixed before these figures were made** (21 Dec, about 10:45 pm): with a square hole the empty-hole light could be laid on the print a quarter turn round. Three new checks in `software\tests\test_handheld.py` cover it.

## Commands

From `software\`:

```
python -m litho.measure read-proof --handheld --layout ..\results\proof\photo_proof.json --photos ..\results\proof\final\IMG_20261221_221705.dng ..\results\proof\final\IMG_20261221_221950.dng ..\results\proof\final\IMG_20261221_221955.dng ..\results\proof\final\IMG_20261221_222000.dng --flat ..\results\proof\final\IMG_20261221_223841.dng ..\results\proof\final\IMG_20261221_223845.dng --picture-mm 96 --frame-mm 1.5 --out ..\results\proofB_read_2026-12-21.csv
python -m litho.measure read-proof --handheld --layout ..\results\proof\photo_proof.json --photos ..\results\proof\final\IMG_20261221_221807.dng ..\results\proof\final\IMG_20261221_221833.dng --flat ..\results\proof\final\IMG_20261221_223841.dng ..\results\proof\final\IMG_20261221_223845.dng --picture-mm 96 --frame-mm 1.5 --out ..\results\proofC_read_2026-12-21.csv
```

## Not verified

- A second photo session, or a second print of either proof.
- How much of the dark patches' extra light is the print and how much the camera.
- Whether a smooth version (proof D, generated, not printed, not approved) looks or reads better.

## Added 11:21 pm: the whole picture, not only the 16 patches

Written by Claude Fable 5.2 (the entry's judgement session) from the same raw photos, with `..\entry\whole_picture_check.py`; table in `proof_whole_picture_2026-12-21.csv`.

Each print and the target are averaged over squares of 1, 2, 4 and 8 mm across the photo part of the picture (92 x 72 mm; 88 x 72 mm for 8 mm squares), and the colour difference is taken square by square. The treatment is the same as for the patches: zero level off, the empty hole's light (223841, 223845) divided out, colours against the print's own white patches, CIEDE2000 with the camera's bands taken as sRGB. All four photos of proof B and both of proof C are averaged.

| Squares | Proof B (Snapmaker's): mean, median, 95th percentile | Proof C (ours): mean, median, 95th percentile |
|---|---|---|
| 1 mm (6,624) | 12.24, 11.52, 23.83 | 7.39, 5.83, 17.86 |
| 2 mm (1,656) | 11.76, 10.83, 22.60 | 5.63, 4.61, 12.92 |
| 4 mm (414) | 10.74, 9.48, 21.52 | 4.82, 3.86, 12.73 |
| 8 mm (99) | 9.67, 8.73, 18.44 | 4.10, 3.56, 9.21 |

- Photo by photo, 4 mm squares: B 10.75, 10.78, 10.84, 10.94; C 4.78, 4.88.
- Lightness, print minus target, mean over the squares: B about -2, C about +3.5 (C's picture is a little lighter than asked, which fits its dark tones passing more light than the model expected).
- **What it shows:** with the dots averaged out, proof C is about twice as close to the photo as proof B over the whole picture, as it is on the patches. This is the author's observation of 21 Dec in numbers: "It is only when I see windows 'extra large icons' within file explorer does it really show how good the colors are without the pixely look."
- **Limits:** each print is placed by the outline the reader found and nothing else, so the 1 mm figures include any small misplacement; the photos of proof B are less sharp than those of proof C; the tilt limit of the patch reading applies here too.

## Added 11:34 pm: how proof B was made, and dots against smooth (the author's fairness question)

Written by Claude Fable 5.2 (the entry's judgement session). The author asked, through the operator: "was proof B printed with smoothing? If that's the case then maybe we do need to print D so the users/evaluators of the competition are comparing apples with apples. Maybe proof B would've looked better if it had used pixels as well?"

**Proof B has no dots.** Three checks:

- **The photos:** smooth areas in bands, no dot pattern.
- **The print file** (`..\entry\colour_runs_check.py`, the uploaded G-code of each proof, colour heads only, tower and brim left out): proof B's colour runs have a median length of 6.3, 6.3 and 5.2 mm (cyan, magenta, yellow) and 5 to 7% of their length is in runs under 4 mm. Proof C's medians are 2.3, 2.3 and 2.6 mm, with 20 to 31% in runs under 4 mm.
- **Snapmaker's own file** (`proof\Snapmaker_lithophane.3mf`): the colour is three bodies in cells 0.8 mm wide (116 across), cyan between 0.2 and 0.7 mm from the bed, magenta 0.3 to 0.7, yellow 0.4 to 0.7, so at most five 0.1 mm colour layers under the white relief. The settings the generator saved in `Metadata/space_info.json` are: version 5, mode color, shape plate, 100 x 100, detail 300, brightness, contrast, exposure, highlights, shadows, saturation, hue and colour temperature 0, gamma 1, colorMode CMY, border 2 and 2.5, nozzle 0.4. **Nothing in that list is a setting for dots or mixing.** Not verified: whether the web tool has such a control somewhere we did not look.

**Dots against smooth, by the model** (`..\entry\smooth_prediction_check.py` -> `proof_smooth_prediction_2026-12-21.csv`; the model's figures, NOT measurements):

| | Patches (mean) | Whole picture, 4 mm squares (mean) |
|---|---|---|
| Proof B, Snapmaker's generator, measured | 13.74 | 10.74 |
| Proof C, ours with dots: planned, then measured | 4.88, 6.40 | 1.97, 4.82 |
| Ours without dots (`--smooth`, proof D): planned; not printed | 6.53 | 4.04 |

- **What it says:** with the dots switched off, the plan is still about twice as close as proof B measured. Most of the gain is in choosing each stack from measured figures, not in the dots. This rests on the model: proof C came in above its plan by 1.5 on the patches and 2.9 on the squares, so a printed proof D would probably read between 6.5 and 8 on the patches (my estimate).
- **What smooth loses:** the tints that only a mix of dots can make. By the model the light skin patch goes from 6.4 to 13.7 and the greys from 1.2 to 2.6 up to 4.4 to 8.0; the strong colours do not change.
- **Would dots have helped proof B?** Probably not much (my judgement, not tested): its worst errors are flat patches of the wrong colour (the mid grey is off by 27), which is the choice of stack, not the lack of dots.
- **Is B against C fair?** It is each generator as it comes, on default settings, with the same picture, printer, filament and light, and the entry says theirs is smooth and ours uses dots. It is not like for like in method; proof D would make it so. My advice to the author: post without D, give the model's figure for smooth in the post, and if D is printed later add its row in the reply. His decision.

## Added Tue 22 Dec 2026, 12:17 pm: proof D, this generator without dots, printed and read

Written by Claude Fable 5.2 (the judgement session).

- **What proof D is:** the same photo and patch strip as B and C, from this project's generator with dot-mixing off (`--smooth`): every 1 mm spot gets the single stack of layers nearest its colour. Same model as proof C (`model_n04_2026-12-21.json`), same printer, plate, filament and firmware. File `proof\proofD.3mf`. Printed 22 Dec, 00:24 to 03:15 (print 12 in `print-log.md`), on the author's yes of 22 Dec, 12:19 am.
- **Basis:** two hand-held raw photos by the author, 22 Dec 2026, 11:58 am, `results\proof\IMG_20261222_115855.dng` and `IMG_20261222_115856.dng` (1/501 s, ISO 48, proof lid on, print flat side down). **No photo of the empty hole was taken with them,** so the reading uses the empty-hole photos of 21 Dec (`proof\final\IMG_20261221_223841.dng`, `223845`). Figures in `proofD_read_2026-12-22.csv`.
- **Checked by the operator, not by me:** the room was dark enough at midday (raw level of the dark surround 0.0016 to 0.0021 against 0.0016 around B and C); nothing clipped; same lens and settings.

| | Proof B, Snapmaker's | Proof C, ours with dots | Proof D, ours without dots |
|---|---|---|---|
| Colour difference from target, 16 patches: mean, 95th percentile, worst | 13.74, 25.57, 27.24 (grey L60) | 6.40, 12.87, 15.41 (cyan) | 6.78, 14.26, 15.45 (cyan) |
| Whole picture, squares of 1 / 2 / 4 / 8 mm (mean) | 12.24 / 11.76 / 10.74 / 9.67 | 7.39 / 5.63 / 4.82 / 4.10 | 6.60 / 5.74 / 5.12 / 4.41 |
| Contrast, brightest / darkest patch | 45.8 | 107.5 | 144.6 |
| White patch, share of the backlight's red / green / blue | 39.4 / 37.3 / 32.9% | 60.3 / 58.9 / 55.1% | 62.3 / 60.6 / 56.9% |
| Print time, first layer to end (slicer) | 1 h 37 min (1 h 36) | 3 h 49 min (3 h 37) | 2 h 19 min (2 h 13) |

**What it shows.**

- **Without dots the print is no closer to the target than with dots, and no further.** Patches 6.78 against 6.40; whole picture better at 1 mm (6.60 against 7.39, because there are no dots to see) and a little worse at 2, 4 and 8 mm.
- **It loses the pale colours.** The light skin patch reads L 83, a 0.0, b +4.0 against a target of L 85, a +10.4, b +19.4: grey, colour difference 13.9 (6.3 with dots). In the picture the tan on the dog's face is gone, the fur is flat steps of grey with dark outlines at the steps, and the tan on the body, which is strong enough to have a stack of its own, is clean. The greys take a tint: L60 reads b +7.4 (yellowish), L40 reads a -3.8, b -6.4 (blue-green); with dots they are within 4 of neutral.
- **By eye it is the same story:** the author, looking at the three prints on 22 Dec, judged proof D poorer than proof C and probably better than proof B (the words are in the hand-over note).
- **It printed in 60% of proof C's time** (8,311 s against 13,762 s) and 1.43 times proof B's (5,832 s).
- **The forecast held on the patches.** `proof_smooth_prediction_2026-12-21.csv` was written on 21 Dec, before proof D was printed: 6.53 on the patches, light skin 13.65. Measured: 6.78 and 13.86. Patch by patch the model's colours differ from the measured ones by a mean of 1.20 (worst 2.50, blue), against 2.57 for proof C (`proof_model_against_measured_2026-12-22.csv`, by `..\entry\model_against_proofs_check.py`). A patch without dots is one stack over its whole area, like a card cell; with dots it is a mix of stacks with edges between them, and that is where the model is weaker.
- **The forecast was too good over the whole picture:** 5.56 / 4.52 / 4.04 / 3.63 forecast in 1 / 2 / 4 / 8 mm squares, 6.60 / 5.74 / 5.12 / 4.41 measured. My estimate of 21 Dec for a printed D, 6.5 to 8 on the patches, held.

**Patch by patch** (colour difference from the target; the last column is the model's colour against the measured colour):

| Patch | Snapmaker's (B) | Ours with dots (C) | Ours without dots (D) | D as forecast on 21 Dec | D: model against measured |
|---|---|---|---|---|---|
| P01 white | 0.2 | 0.3 | 0.5 | 0.0 | 0.5 |
| P02 grey L80 | 7.7 | 3.0 | 4.2 | 4.4 | 1.4 |
| P03 grey L60 | 27.2 | 3.2 | 7.1 | 7.3 | 0.8 |
| P04 grey L40 | 13.9 | 6.9 | 8.1 | 8.0 | 0.5 |
| P05 grey L20 | 11.8 | 3.7 | 5.2 | 4.8 | 1.1 |
| P06 black | 15.2 | 5.2 | 3.8 | 1.8 | 2.1 |
| P07 skin, light | 16.7 | 6.3 | 13.9 | 13.7 | 0.8 |
| P08 skin, dark | 7.0 | 6.5 | 3.9 | 4.0 | 1.3 |
| P09 cyan | 17.6 | 15.4 | 15.4 | 15.1 | 0.5 |
| P10 magenta | 17.2 | 11.6 | 11.3 | 10.6 | 2.3 |
| P11 yellow | 5.2 | 5.5 | 5.0 | 4.8 | 0.8 |
| P12 red | 11.4 | 9.4 | 6.9 | 7.7 | 1.6 |
| P13 green | 24.2 | 12.0 | 11.1 | 10.6 | 1.0 |
| P14 blue | 19.4 | 7.8 | 6.1 | 7.3 | 2.5 |
| P15 dark blue | 25.0 | 5.1 | 5.4 | 4.4 | 1.5 |
| P16 white (repeat) | 0.2 | 0.3 | 0.5 | 0.0 | 0.5 |
| **Mean** | **13.74** | **6.40** | **6.78** | **6.53** | **1.20** |

**How much the day-old photos of the empty hole matter.** Proof D read with `223841` alone: mean 6.80, contrast 148.2. With `223845` alone: 6.80 and 143.8. With no empty-hole photo at all: 6.93 and 140.4. With both (the figures used): 6.78 and 144.6. So the mean colour difference moves by 0.15 at most. The white patch's share of the backlight (62 / 61 / 57%) does depend on the backlight's level being what it was the night before; the two 21 Dec photos themselves differ by 4.1% in level.

**Contrast.** Proof D's photos were framed closer than C's, so the dark mask shows on three sides only (bottom, left, right). The zero level is 0.0050 of the white patch, with the three sides between 0.0037 and 0.0058; the darkest patch is 0.0069 after the zero level is taken off. A change of 0.0008 in the zero level moves the contrast by about 12%. So 145 to 1 is good to about 15%, and it is higher than proof C's 108 to 1 by more than that.

**Notes.**

- The reader placed both photos by the picture's edge (match 0.99, no quarter turn, not mirrored), the same way round as proof C's.
- Head 2 (magenta) was laid at pressure advance 0.070 in proof D against 0.087 in proof C (same calibration acceleration). The magenta patch reads 11.3 against 11.6 on proof C, and the model is off by 2.3 on it (2.8 on C). Nothing shows from it.
- The pictures (`..\entry\images\`) draw proof D from `115856`. Where a picture's margin runs past the edge of a photo it is now left in the background colour (it used to repeat the photo's edge pixels); that changes 16 rows at the top of the card's picture and nothing in proofs B and C.

**Commands** (from `software\`):

```
python -m litho.measure read-proof --handheld --layout ..\results\proof\photo_proof.json --photos ..\results\proof\IMG_20261222_115855.dng ..\results\proof\IMG_20261222_115856.dng --flat ..\results\proof\final\IMG_20261221_223841.dng ..\results\proof\final\IMG_20261221_223845.dng --picture-mm 96 --frame-mm 1.5 --label "..." --out ..\results\proofD_read_2026-12-22.csv
python ..\entry\whole_picture_check.py        (writes proof_whole_picture_2026-12-22.csv: B, C and D)
python ..\entry\model_against_proofs_check.py (writes proof_model_against_measured_2026-12-22.csv)
python ..\entry\make_entry_images.py
```

**Not verified:** that the backlight was as bright on 22 Dec as on 21 Dec (no empty-hole photo of the day); the room-light check (the operator's, above); which side of the print was down, beyond the reader finding it the same way round as proof C.

## Added Tue 22 Dec 2026, 12:25 pm: proof D is more even, not smooth (the operator's point)

Written by Claude Fable 5.2 (the judgement session).

The operator, looking at the picture of the three prints: the proof D panel still shows scattered light specks across the blanket and round the ears, and the 1 mm squares are plain to see in both of this generator's prints. Checked against the generator's plan:

- **The specks are in the plan** (`proof\proofD_preview.png` shows them in the same places). They are not dot-mixing and not a print fault. The blanket in the photo is ribbed, and at 1 mm a square on a rib and the square beside it fall on different stacks.
- **By the model, the colour step between neighbouring 1 mm squares over the photo area:** with dot-mixing on, median 11.5, and 52% of the steps are over 10; with it off, median 1.6, and 18% are over 10 (25% in the blanket at the top left, 6% on the dog's body). So proof D is much more even than proof C, and it is not smooth. These are the model's figures, not measurements, from a script in the session's scratchpad that is not kept.
- **In both plans most squares differ from a neighbour:** 84% of neighbouring pairs with dot-mixing on, 67% with it off.
- **Wording changed** in the entry, the README and the picture labels: "with dots" and "without dots" became "dot-mixing on" and "dot-mixing off", and "smooth" became "smoother" or "more even". Proof D's own picture is now `proof_D_this_generator_dot_mixing_off.jpg`.
