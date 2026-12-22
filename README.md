# Measured Colour Lithophanes

A colour lithophane generator for the Snapmaker U1, with the measurements behind it: a printable swatch card that measures Snapmaker's CMYK lithophane filament kit with a phone and a backlight, a light model fitted to those measurements, the generator, which turns a photo into a Snapmaker Orca project from the model, and a test strip that scores any generator's print against the photo it was given.

Everything here was printed and measured on one Snapmaker U1 in December 2026.

![The swatch card and the two proof prints on the light box](entry/images/cover.jpg)

## Why

The aim is a print whose colours are as close as possible to the photo's. No measured figures are published for Snapmaker's CMYK lithophane kit, so the card measures the filaments and the generator works from those measurements.

Where no single stack of layers gives a colour, the generator mixes 1 mm dots of different stacks. Seen close, the dots show. As they blend, the colour gets truer: over the whole picture the print's mean colour difference from the photo falls from 7.39 in 1 mm squares to 4.10 in 8 mm squares. The figures for all three prints, and what they do not show, are under "The result".

Most of the gain comes without the dots: the print made without them is already about twice as close to the photo as Snapmaker's. The dots add the in-between colours that single stacks of layers cannot make.

## The result

One photo, with the 16-patch test strip, printed on the same U1 by Snapmaker's Color Lithophane Generator and twice by this generator (with dot-mixing and without), and read over the same backlight board:

| | Snapmaker's generator | This generator, dot-mixing on | This generator, dot-mixing off |
|---|---|---|---|
| Colour difference from the target, 16 test patches (mean) | 13.7 | 6.4 | 6.8 |
| Colour difference from the target, whole picture in 4 mm squares (mean) | 10.7 | 4.8 | 5.1 |
| Contrast (brightest ÷ darkest patch) | 46 to 1 | 108 to 1 | 145 to 1 |
| Print time, first layer to end | 1 h 37 min | 3 h 49 min | 2 h 19 min |

![The picture provided, Snapmaker's print, this generator's two prints](entry/images/proofs_target_B_C_D.jpg)

Both of this generator's prints are about twice as close to the target as Snapmaker's and have more than twice the contrast. Each has a cost:

- **With dot-mixing on,** the greys stay neutral where Snapmaker's turn brown. It took 2.4 times as long to print, and it is coarse: its pale tones and greys are mixes of 1 mm dots, which show when the picture is seen close. As the dots blend the colour gets truer: over the whole picture its mean colour difference falls from 7.39 in 1 mm squares to 5.63, 4.82 and 4.10 in 2, 4 and 8 mm squares.
- **With dot-mixing off** (`--smooth`), every 1 mm spot gets the single nearest stack. Flat areas come out even and the print took 1.4 times as long as Snapmaker's. It is not free of specks: the picture is still made of 1 mm squares, and where the photo itself has fine texture, as in the ribbed blanket, neighbouring squares fall on different stacks. And one layer of colour is a large step, so pale colours fall to the nearest stack: the light skin patch comes out grey and the tan on the dog's face is lost.

Averaging over larger squares helps every print, because fine detail and small misplacements average out: Snapmaker's falls from 12.24 to 9.67 and the print with dot-mixing off from 6.60 to 4.41. The print with dot-mixing on gains the most. In 1 mm squares it is the further of this generator's two from the photo; in 2 mm squares the two are level (5.63 and 5.74); in 4 and 8 mm squares it is the closer. Averaging stands in for seeing the print small or from further back. Nobody photographed the prints from further away. The figures are in `results/proof_whole_picture_2026-12-22.csv`.

The print with dot-mixing off was also a test of the model. The forecast written before it was printed said 6.5 on the patches; it measured 6.8, and patch by patch the model was off by a mean of 1.2.

![The prints seen small, and close up](entry/images/proofs_small_and_close.jpg)

Colour differences are CIEDE2000 with the phone camera's three colour bands taken as sRGB. They compare prints with each other and with a target. They are not colorimeter figures.

## What the card found about the kit

- White passes 62% of the backlight's red at 0.36 mm and 8% at 3.16 mm.
- One 0.08 mm layer of cyan under white cuts the red to 34%, magenta cuts the green to 31%, and yellow cuts the blue to 33%. A second layer removes half or less of what is left.
- Mixed colours pass less light than the single-colour ladders add up to: typically 14% less red, 13% less green and 28% less blue.
- A model fitted to the card predicts mixes it was not fitted on to a mean colour difference of 0.84 (95th percentile 1.96). A model with one number per colour band scores 5.8 on the same test.

The tables are in `results/`, with notes on how each was made.

## What is here

| Folder | What it holds |
|---|---|
| `GUIDE.md` | Step by step: print the card, set up the light, photograph, read, fit, generate, score |
| `swatches/` | The swatch card: CadQuery source, the Snapmaker Orca project and STEP file for the 0.4 mm nozzle (printed and measured) and for the 0.2 mm nozzle (built, never printed) |
| `reader/` | The printed light box and two mask lids the prints were read with: CadQuery source, Orca projects, STEP files. The box was awkward to use and is not recommended as it is; a reading does not need it (guide, step 3) |
| `software/litho/` | Reading photos (`measure`, `cardread`, `handheld`, `proof`), the light model (`optics`), the generator (`generate`), writing Orca projects (`threemf`, `orca`) |
| `software/tests/` | Self-tests on made-up photos and cards. They test the software, not the printer or the filament |
| `results/` | The three card readings, the fitted model, the three proof readings, the whole-picture check, the forecast for the print with dot-mixing off, the model checked against both of this generator's prints, and the notes written at the time |
| `results/proof/` | The test image every generator was given, its layout, and this generator's two Orca projects for it (`proofC` with dot-mixing on, `proofD` with it off) |
| `results/proof/final/`, `results/proof/IMG_20261222_*.dng` | The eleven raw photos (DNG, 25 MB each) behind the three proof readings: four of Snapmaker's print, two of each of this generator's prints, three of the empty lit hole. The commands at the end of each part of `results/proof-readings-2026-12-21.md` read them. The raw photos of the swatch cards are not here (another 430 MB); their readings are in `results/` |
| `entry/` | The pictures above and the scripts that made them and the checks from the raw photos |
| `entry/video/photo_to_print.mp4` | A 42-second silent video of the steps, from the photo to the three pictures side by side. Its layer-by-layer shot is a drawing made from the print file and the fitted model, not footage. Its last shots are still photos of the prints, shrunk by software to show them as if from further away; nothing was filmed from a distance |

The notes in `results/` were written during the work and mention some files that are not published here.

## Quick start

```
git clone https://github.com/drew1two/measured-colour-lithophanes.git
cd measured-colour-lithophanes
pip install -r requirements.txt
cd software
python tests/test_handheld.py
python -m litho.measure -h
python -m litho.generate -h
```

Python 3.13 was used. Slicing from the command line needs Snapmaker Orca installed (2.4.1 was used; the path is set at the top of `software/litho/orca.py`). Reading photos and fitting the model do not need it.

## Limits

- One phone (Pixel 7 Pro, main rear lens, raw photos taken with the Open Camera app), one backlight board, one batch of each filament, the 0.4 mm nozzle only, one photo session for each print.
- One light set-up: our own printed box and mask lids. The box was drawn before the board arrived and was awkward: the board could not lie flat in it with its plug in. The guide lists what a reading needs instead (step 3); no other set-up has been tried.
- "Truer as the dots blend" rests on averaging the photos over larger squares. No print was photographed from a distance.
- The reading has a floor: the camera's own stray light is 0.16 to 0.26% of the backlight, and anything darker is not measured.
- A proof print has no open squares, so the phone's tilt is not taken out of its reading. The proofs' contrast figures are good to about 10% (15% for the print with dot-mixing off, whose photos show the dark mask on three sides only).
- The print with dot-mixing off was photographed a day after the other two and read against the first night's photos of the empty hole. Read with either of them alone, or with none, its mean colour difference moves by 0.15 at most. Its white patch figures assume the backlight was as bright as the night before.
- The model holds for one order of colours: yellow, then magenta, then cyan, from the bed.
- The model was off by a mean colour difference of 2.6 on the proof with dot-mixing and 1.2 on the one without, against 0.84 on the card (`results/proof_model_against_measured_2026-12-22.csv`). With dot-mixing, the dark patches pass about twice the light it expected.
- Snapmaker's generator lays its colour in smooth areas with no dots, in 0.8 mm cells of 0.1 mm layers. This one works in spots about two line widths across, 1 mm on the 0.4 mm nozzle (0.5 mm on the 0.2 mm nozzle, never printed), in 0.08 mm layers, with dot-mixing or without. So the comparison is of each generator as it comes, not of one method.
- The forecast for the print with dot-mixing off (`results/proof_smooth_prediction_2026-12-21.csv`, written before it was printed) held on the patches (6.5 forecast, 6.8 measured) and was too good over the whole picture (4.0 forecast in 4 mm squares, 5.1 measured).

The card exists so that others can measure their own light and filament.

## Where the Orca settings come from

The Orca projects written by this software carry Snapmaker Orca's own print settings for the U1. `software/profiles/template_project_settings_u1_02_008.json` is the settings block of a U1 project saved from Snapmaker Orca, and the software overrides it with the profiles of the Orca installed on your machine. No code or data from any other lithophane project is used.

## Licence

Copyright (c) 2026 Meld Tools.

- **The code** (every `.py` file): the MIT licence, in `LICENSE`.
- **The swatch card designs, the light box, the measurements, the fitted model, the notes, this README, the guide and the pictures of the swatch card:** Creative Commons Attribution 4.0 International (CC BY 4.0). You may use, change, print and sell them, as long as you credit Meld Tools. Details in `LICENSE-DESIGNS-AND-DATA.md`.
- **Not ours to license:** the Snapmaker Orca print settings inside the Orca projects and in `software/profiles/` (see the section above).

**The dog's photograph is not covered by any licence here.** It is shown with the permission of the dog's owner, for this comparison only. That applies to `results/proof/photo_proof.png` and to everything made from it: the files in `results/proof/` whose names begin with `proofC` or `proofD`, and every picture, raw photo or video in this repository that shows the photo or a print of it. Please do not reuse them. To repeat the comparison, make a proof image from a photo of your own (step 7 of the guide).

Design and code were written with AI assistance (Claude). Every print and measurement was made by the author on their own U1.
