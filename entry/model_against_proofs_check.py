"""The model against the measurements, patch by patch, for this generator's two proofs: with dot-mixing (proof C)
and without (proof D). For each of the 16 patches: the colour the model gives for the generator's plan, against
the colour measured on the print. Both are taken against white, as in the patch readings.

Written 22 Dec 2026 by Claude Fable 5.2 (the entry's judgement session). Run from `software\\`:

    python ..\\entry\\model_against_proofs_check.py

Writes `results\\proof_model_against_measured_2026-12-22.csv`."""
import csv, io, json, sys
import numpy as np
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "software"))
from litho import generate, colour
photo, model, layout_path = (str(ROOT / "results" / p) for p in ("proof/photo_proof.png", "model_n04_2026-12-21.json", "proof/photo_proof.json"))
layout = json.load(open(layout_path))

def measured(path):
    lines = [l for l in open(path, encoding="utf-8") if not l.startswith("#")]
    r = list(csv.DictReader(io.StringIO("".join(lines))))
    return np.array([[float(x["L"]), float(x["a"]), float(x["b"])] for x in r]), [x["name"] for x in r], np.array([float(x["dE00"]) for x in r])

rows = ["print,plan,patches,model_against_measured_dE00_mean,median,max,measured_against_target_dE00_mean," + ",".join("P%02d" % i for i in range(1, 17))]
for name, plan, diffuse, path in (("C", "dots", True, "results/proofC_read_2026-12-21.csv"), ("D", "smooth", False, "results/proofD_read_2026-12-22.csv")):
    st = generate.plan(photo, model, mode="standard", nozzle="0.4", width_mm=96.0, max_layers=24, diffuse=diffuse)
    pal, idx = st["pal"], st["idx"]
    t = pal["T"][idx] / pal["white"]
    ny, nx = idx.shape; k = nx / layout["panel_mm"][0]
    pred = []
    for p in layout["patches"]:
        x0, y0, x1, y1 = [v * k for v in p["rect_mm"]]
        reg = t[int(round(y0 + (y1 - y0) * 0.25)):int(round(y1 - (y1 - y0) * 0.25)), int(round(x0 + (x1 - x0) * 0.25)):int(round(x1 - (x1 - x0) * 0.25))].reshape(-1, 3)
        pred.append(colour.linear_to_lab(reg.mean(axis=0)[None])[0])
    meas, names, de_t = measured(str(ROOT / path))
    de = colour.delta_e2000(np.array(pred), meas)
    print(f"proof {name} ({plan}): model against measured, mean {de.mean():.2f}, median {np.median(de):.2f}, max {de.max():.2f} ({names[int(de.argmax())]}); measured against target, mean {de_t.mean():.2f}")
    rows.append(",".join([name, plan, str(len(de)), "%.2f" % de.mean(), "%.2f" % np.median(de), "%.2f" % de.max(), "%.2f" % de_t.mean()] + ["%.2f" % v for v in de]))
head = ["# The model (results/model_n04_2026-12-21.json) against the measured patches of this generator's two proofs; CIEDE2000, both against white",
        "# C = with dot-mixing (results/proofC_read_2026-12-21.csv), D = without (results/proofD_read_2026-12-22.csv)",
        "# the model's colour for a patch is the mean of the plan's stacks over the middle half of the patch, as in smooth_prediction_check.py"]
(ROOT / "results" / "proof_model_against_measured_2026-12-22.csv").write_text("\n".join(head + rows) + "\n", encoding="utf-8")
