"""Generator test: a drawn test chart -> standard and black-last lithophanes -> sliced G-code.

Run:  python test_generate.py [0.2|0.4] [width_mm]
Written 1 Dec 2026 by Claude Fable 5.2.

The light model used is the INVENTED placeholder, so the previews and the contrast and
colour-difference figures printed here only show that the software runs end to end.
They are not predictions of what a print will look like.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from litho import generate, optics, orca  # noqa: E402

OUT = Path(__file__).resolve().parent / "out"
OUT.mkdir(exist_ok=True)
nozzle = sys.argv[1] if len(sys.argv) > 1 else "0.2"
width = float(sys.argv[2]) if len(sys.argv) > 2 else 80.0


def chart(w=480, h=360) -> Image.Image:
    """Grey ramp, colour ramps, skin-like patches, a dark area with detail, a bright area and soft gradients."""
    y, x = np.mgrid[0:h, 0:w] / np.array([h, w]).reshape(2, 1, 1)
    img = np.zeros((h, w, 3))
    img[:60] = x[:60, :, None]                                             # grey ramp
    for i, col in enumerate(((1, 0, 0), (0, 1, 0), (0, 0, 1), (0, 1, 1), (1, 0, 1), (1, 1, 0))):
        band = slice(60 + i * 25, 85 + i * 25)
        img[band] = x[band, :, None] * np.array(col) + (1 - x[band, :, None]) * 0.02
    skins = ((0.96, 0.80, 0.69), (0.87, 0.67, 0.53), (0.71, 0.49, 0.36), (0.45, 0.30, 0.22), (0.98, 0.90, 0.84), (0.25, 0.16, 0.12))
    for i, s in enumerate(skins):
        img[210:270, i * 80:(i + 1) * 80] = s
    yy, xx = np.mgrid[270:h, 0:w]
    sky = np.stack([0.35 + 0.4 * (yy - 270) / 90, 0.55 + 0.3 * (yy - 270) / 90, 0.95 * np.ones_like(yy, float)], 2)
    img[270:] = sky
    dark = (xx < 200)
    tex = 0.03 + 0.05 * (np.sin(xx / 5.0) * np.sin(yy / 4.0) > 0)
    img[270:][dark] = np.stack([tex, tex, tex * 1.1], 2)[dark]
    r = np.hypot(xx - 380, yy - 315)
    img[270:][r < 30] = (1.0, 0.97, 0.85)
    return Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))


photo = OUT / "test_chart.png"
chart().save(photo)
model_path = OUT / "placeholder_model.json"
optics.save(optics.PLACEHOLDER, model_path)
for mode in ("standard", "black_last"):
    r = generate.run(photo, model_path, OUT, mode=mode, nozzle=nozzle, width_mm=width)
    s = r.get("slice", {})
    print(f"{mode} n{nozzle}: {r['size_mm']} mm, {r['pixels']} px, thickest {r['thickest_mm']} mm, mean {r['mean_thickness_mm']} mm, "
          f"{r['triangles']} triangles, black on {r['black_pixels_pct']}% of pixels, swaps {r['filament_swaps']}")
    print(f"   placeholder-model figures (not predictions): contrast available {r['contrast_available']}:1, "
          f"dE00 mean {r['dE00_mean']}, within 2: {r['pct_within_dE2']}%, within 5: {r['pct_within_dE5']}%")
    print(f"   slice ok={s.get('ok')} time={s.get('time_text')} g={s.get('filament_g')} head changes={s.get('tool_changes')} "
          f"(lower bound from the model {r['head_changes_min']}) pauses={s.get('pauses')} layers={s.get('layers')}")
    if mode == "standard":
        # Added 21 Dec 2026: without black the dark end of the tone scale comes from colour mixes, not from the thickest
        # all-white stack (which left the first real proof C washed out, L 42 to 100).
        pal = generate.palette(optics.PLACEHOLDER, 0.2, "standard")
        thick_white = float(pal["lab"][pal["stacks"][:, :3].sum(axis=1) == 0, 0].min())
        d = r["dark_end"]
        assert d is not None and r["darkest_tone_L"] < thick_white - 5, (r["darkest_tone_L"], thick_white)
        assert all(t >= f for t, f in zip(d["T"], d["floor"])), d
        print(f"   dark end of the tone scale: L {r['darkest_tone_L']} from stack Y, M, C, W {d['stack_YMCW']} "
              f"(thickest all-white stack L {thick_white:.1f}); contrast used {r['contrast_used']}:1")
