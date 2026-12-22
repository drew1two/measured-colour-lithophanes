# Step-by-step guide

How to measure your own filament and light with the swatch card, and how to make and score a colour lithophane from the measurements. Each step says what was actually done for the figures in this repository.

## What you need

- A Snapmaker U1 with its four 0.4 mm nozzles, and Snapmaker Orca (2.4.1 was used).
- Snapmaker's CMYK lithophane filament kit (SnapSpeed PLA): cyan on head 1, magenta on head 2, yellow on head 3, white on head 4.
- An LED backlight board for lithophanes. Ours is Bambu Lab's CMYK LED backlight board: 156 × 120 mm outside, 144 × 108 mm lit, with a USB-C socket on its back face. Measure yours, and the room its plug and cable need, before making anything for it.
- A diffuser and a dark mask over the board (step 3). We printed a box and lids for this. They did the job and were awkward to use.
- A phone that saves raw (DNG) photos with a fixed shutter time and ISO. Ours is a Pixel 7 Pro with the Open Camera app.
- A room you can make dark.
- Python 3.13 and the packages in `requirements.txt`.

In our set-up nothing is cut, taped or glued: every part is printed.

## 1. Install and check the software

```
pip install -r requirements.txt
cd software
python tests/test_handheld.py
```

The test makes its own photos of a made-up card and reads them back. It ends with `ALL PASS`. It says nothing about your phone, light or filament.

## 2. Print the swatch card

Open `swatches/out/card1_n04.3mf` in Snapmaker Orca, slice it and print it. The project carries its own settings: 0.08 mm layers on a 0.2 mm first layer, textured PEI plate.

- The card is 134.5 × 92.5 mm with 96 cells: ladders of white, cyan, magenta and yellow, 41 mixes, and four open squares.
- Ours took about two hours of printing, two and a half from Start with the printer's own flow calibration and bed levelling.
- To rebuild the card from source: `python swatches/build_cards.py card1 --nozzle 0.4`. This needs CadQuery, and Snapmaker Orca for the slicing step (`--no-slice` skips it).
- `python swatches/check_gcode_cells.py card1 0.4` checks the sliced G-code cell by cell against the design. On our file all 223 cell-and-filament volumes are within 1.5%.

The 0.2 mm card (`card1_n02.3mf`) is built but was never printed.

## 3. Set up the light

**What a reading needs,** whatever it is made of:

1. The backlight board lying flat and steady, with room for its plug and cable.
2. A diffuser above the LEDs. The board is a grid of bare LEDs about 13 mm apart, so a print laid straight on it sees single LEDs. Ours is a 0.6 mm printed white plate about 25 mm above them.
3. An opaque mask on the diffuser with a window the size of the print (ours leave 0.4 mm of play a side), dark for at least 13 mm all round the window. The software samples the mask from 5 to 13 mm out from the print.
4. A dark room.
5. Nothing moved, and the camera setting left alone, between the photos of the print and the photos of the empty window.

The software asks for nothing else. It knows the size of the print, finds it by the lit window, takes the shape of the backlight from the photos of the empty window, and takes the camera's stray light from the dark mask beside the print. It knows nothing about the box. One exception: with no mask at all it takes the lit area to be our diffuser plate (157.2 × 121.2 mm), so without a mask it fits only our box.

**Only our own box and lids have been tried.** Another set-up that meets the five points should read the same way. Nobody has tried one.

### What we used: a printed box and lids (awkward; not recommended as they are)

Every figure in this repository was read with the parts below, so their files are here. The box was drawn before we had the board in hand, and it was clumsy to work with:

- Our board's USB-C socket points straight out of its back face. The cradle lifts the board 8 mm, and the plug with the bend of its cable needs more than that. We did not measure how much; we allowed about 50 mm. With the plug in, the board could not lie flat on a table. We let the socket end hang past the edge of a flat top (a freezer's), with the plug and cable hanging down, and stood the box over the board there.
- The 99 mm proof prints would not go into the proof lid's window flat side down, so the lid was lowered over the print instead (step 9).

| File | What it is | Slicer estimate |
|---|---|---|
| `reader/out/lightbox_rig.3mf` | Box, cradle and diffuser on one plate, white (head 4) | 1 h 44 min, 76 g |
| `reader/out/lightbox_cap_card.3mf` | Mask lid with a window for the card (135.3 × 93.3 mm) | 57 min, 49 g |
| `reader/out/lightbox_cap_proof.3mf` | Mask lid with a window for a 99 mm square print (99.8 × 99.8 mm) | 1 h 6 min, 62 g |

The lids are solid slabs of cyan, magenta and yellow on top of each other, so together they block all three of the camera's colour bands without black filament.

How we put it together:

1. The cradle on the flat top with the board on it, LEDs up, and the socket end past the edge so the plug and cable hang down.
2. The box over the board. The diffuser on the ledge inside the top of the box.
3. A mask lid lowered over the box.

**If you make your own,** measure three things first: the board's outside size, where its socket is, and how far the plug and the bend of the cable stand out from the board.

- `python reader/lightbox.py rig --board L W --lift H` draws the box, cradle and diffuser for a board L × W mm, raised H mm. Use the same `--board` for `cap card` and `cap proof`. The lift has to be more than your plug and cable need.
- Only the files here have been printed: a 156 × 120 mm board and an 8 mm lift. Any other size or lift is drawn by the script and has not been printed or used.
- Or leave the box out and meet the five points another way.

The board gets warm. We used it for short photo sessions and did not measure how warm it gets in the closed box over a long run.

## 4. Photograph the card

1. Make the room dark and switch the board on.
2. Set the camera once: raw (DNG) on, lowest ISO, shutter about 1/500 s. Ours was 1/501 s at ISO 48. Check that the bare lit window is not blown out. Change nothing after that.
3. Lay the card in the card lid's window, flat (bed) side down on the diffuser, bumpy side to the camera.
4. Hold the phone over the box and take two photos. No tripod is needed.
5. Lift the card out and take two photos of the empty lit window, holding the phone the same way round.

## 5. Read the card

From the `software` folder:

```
python -m litho.measure read --handheld --card card1 --nozzle 0.4 --photos card_a.dng card_b.dng --flat window_a.dng window_b.dng --out ../results/my_card.csv
```

The reader finds the card in each photo, uses the lens-shading map stored in the raw file, takes the shape of the backlight from the window photos and the phone's tilt from the four open squares, and writes how much light each cell passes in red, green and blue. It also prints the level on the mask outside the card, which is the camera's own stray light.

To see how well two readings agree: `python -m litho.measure check --a first.csv --b second.csv`.

## 6. Fit the model

This is the command that made `results/model_n04_2026-12-21.json`, from three prints of the card:

```
python -m litho.measure fit --card1 ../results/card1a_read_2026-12-21.csv ../results/card1b_read_2026-12-21.csv ../results/card1c_read_2026-12-21.csv --nozzle 0.4 --train white,ladder,white_x,pair,triple,order,ref --parts 3 --inside --stray --starts 12 --check-groups 6 --basis "what was printed, on what, when" --out ../results/my_model.json
```

One reading file is enough. `--check-groups 6` runs the left-out check: the 41 mixes are dealt into six groups and each group is predicted by a fit that never saw it. The result is written into the model file. Ours was a mean colour difference of 0.84.

## 7. Add the test strip to a photo

```
python -m litho.measure proof-image --photo photo.jpg --width 100 --out-dir ../results/proof
```

This writes one image with 16 patches along its edge and a layout file that says where they are. Give this one image to every generator you want to compare. Ours are `results/proof/photo_proof.png` and `photo_proof.json`.

## 8. Generate a print

This is the command that made `results/proof/proofC.3mf`:

```
python -m litho.generate ../results/proof/photo_proof.png --model ../results/model_n04_2026-12-21.json --out ../results/proof --mode standard --nozzle 0.4 --width 96 --frame 1.5 2.5 --name proofC --view relief --max-layers 24
```

- The picture is 96 × 96 spots of 1 mm, the smallest dot the 0.4 mm nozzle prints reliably. `--frame 1.5 2.5` adds a white rim 1.5 mm wide and 2.5 mm tall, which is the size Snapmaker's generator gave its print, so both fit the same lid.
- It writes the Orca project, a preview, and a quote: size, stacks used, the predicted mean colour difference, slicer time and filament. Ours sliced to 3 h 37 min and 15.8 g.
- `--smooth` gives every spot the single nearest stack, with no dot-mixing. It is smoother close up, quicker to print (2 h 19 min against 3 h 49 min for the proof), and loses the pale tints: `results/proof/proofD.3mf` was made with it and printed on 22 Dec 2026.
- `--mode black_last` has not been printed either.

## 9. Score a print

Photograph the print as in step 4, with the proof lid: lay the print flat side down on the diffuser, lower the lid over it, take two photos, lift the print out and take two photos of the empty hole.

```
python -m litho.measure read-proof --handheld --layout ../results/proof/photo_proof.json --photos print_a.dng print_b.dng --flat window_a.dng window_b.dng --picture-mm 96 --frame-mm 1.5 --label "which print this is" --out ../results/my_proof.csv
```

The reader finds the picture, works out which way round it lies, reads the 16 patches and reports the mean colour difference from the target and the contrast. Colours are taken against the print's own white patch.

If your mask's window leaves a different play round the print, give it with `--gap-mm` (ours is 0.4 mm a side, which is the default).

A print from any generator can be scored this way, as long as it was given the image from step 7.

## What was not tried

- Any nozzle but 0.4 mm, any filament but the kit's, any phone but one Pixel 7 Pro, any board but one.
- Any light set-up but our own printed box and lids, and any box or lid size but the ones printed.
- A second photo session on another day.
- Smooth mode and black-last mode on the printer.
