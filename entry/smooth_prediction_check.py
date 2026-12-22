"""By the model: dots (proof C's plan) against smooth (proof D's plan), on the 16 patches and over the whole picture in squares.
Same squares and target as whole_picture_check.py.

Written 21 Dec 2026 by Claude Fable 5.2 (the entry's judgement session). Run from `software\\`:

    python ..\\entry\\smooth_prediction_check.py

Writes `results\\proof_smooth_prediction_2026-12-21.csv`. These are the model's figures, not measurements."""
import sys, json, numpy as np
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "software"))
from PIL import Image
from litho import generate, colour
photo, model, layout_path = (str(ROOT / "results" / p) for p in ("proof/photo_proof.png", "model_n04_2026-12-21.json", "proof/photo_proof.json"))
rows = ["plan,patches_dE00_mean,squares_1mm,squares_2mm,squares_4mm,squares_8mm," + ",".join("P%02d" % i for i in range(1, 17))]
layout = json.load(open(layout_path))
tgt = colour.srgb_to_linear(np.asarray(Image.open(photo).convert("RGB"), dtype=np.float64) / 255.0)
def blocks(arr, b, px_per_mm, x0=2, y0=2, w=92, h=72):
    nx, ny = w // b, h // b; out = np.zeros((ny, nx, 3))
    for j in range(ny):
        for i in range(nx):
            a = arr[int(round((y0 + j * b) * px_per_mm)):int(round((y0 + (j + 1) * b) * px_per_mm)),
                    int(round((x0 + i * b) * px_per_mm)):int(round((x0 + (i + 1) * b) * px_per_mm))]
            out[j, i] = a.reshape(-1, 3).mean(axis=0)
    return out
for name, diffuse in (("dots (proof C's plan)", True), ("smooth (proof D's plan)", False)):
    st = generate.plan(photo, model, mode="standard", nozzle="0.4", width_mm=96.0, max_layers=24, diffuse=diffuse)
    pal, idx = st["pal"], st["idx"]
    t = pal["T"][idx] / pal["white"]
    ny, nx = idx.shape; k = nx / layout["panel_mm"][0]
    de = []
    for p in layout["patches"]:
        x0, y0, x1, y1 = [v * k for v in p["rect_mm"]]
        reg = t[int(round(y0 + (y1 - y0) * 0.25)):int(round(y1 - (y1 - y0) * 0.25)), int(round(x0 + (x1 - x0) * 0.25)):int(round(x1 - (x1 - x0) * 0.25))].reshape(-1, 3)
        de.append(float(colour.delta_e2000(colour.linear_to_lab(reg.mean(axis=0)[None]), np.array(p["lab"])[None])[0]))
    line = f"{name}: pixels {nx}x{ny}; patches mean {np.mean(de):.2f}"
    sq = []
    for b in (1, 2, 4, 8):
        d = colour.delta_e2000(colour.linear_to_lab(blocks(tgt, b, tgt.shape[1] / 96).reshape(-1, 3)), colour.linear_to_lab(blocks(t, b, nx / 96).reshape(-1, 3)))
        line += f" | {b} mm squares mean {d.mean():.2f}"
        sq.append(d.mean())
    print(line)
    rows.append(",".join([name.split(" (")[0], "%.2f" % np.mean(de)] + ["%.2f" % v for v in sq] + ["%.2f" % v for v in de]))
    names = [p["name"] for p in layout["patches"]]
    print("   patches:", ", ".join(f"{n} {v:.1f}" for n, v in zip(names, de)))
head = ["# By the model (results/model_n04_2026-12-21.json), NOT measured: the generator's plan with dot-mixing (proof C) and without (--smooth, proof D, not printed)",
        "# colour difference (CIEDE2000) from the target: the 16 patches against the layout's values, and the photo area in squares as in proof_whole_picture_2026-12-21.csv",
        "# measured for comparison: proof C patches 6.40, 4 mm squares 4.82; proof B (Snapmaker's generator) patches 13.74, 4 mm squares 10.74"]
(ROOT / "results" / "proof_smooth_prediction_2026-12-21.csv").write_text("\n".join(head + rows) + "\n", encoding="utf-8")
