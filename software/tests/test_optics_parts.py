"""The model's optional refinements (21 Dec 2026): each camera band split into parts, reflection at the inside
of the faces, the camera's stray light. Made-up truth, no photos: does the fit recover a print whose yellow
blocks only part of the blue band, and does it then predict cells it was not fitted on?

Written 21 Dec 2026 by Claude Fable 5.2. Run: python tests/test_optics_parts.py"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from litho import cards, optics  # noqa: E402

H0, NOZZLE = 0.2, "0.4"
card = cards.CARDS["card1"]()
ok = True


def check(name, cond, detail=""):
    global ok
    ok &= bool(cond)
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}{': ' + detail if detail else ''}")


# an older model file (no parts, no inside reflection) reads exactly as before
plain = json.loads(json.dumps(optics.PLACEHOLDER))
a = optics.stack_T([("W", 1), ("Y", 3), ("M", 2), ("W", 8)], plain, H0)
b = optics.std_T(3, 2, 0, 8, 0, plain, H0)
check("plain model: stack_T and std_T agree", np.allclose(a, b, rtol=1e-12), f"{np.round(a, 5).tolist()}")
grid = optics.std_T(np.arange(4)[:, None], np.arange(3)[None, :], 0, 8, 0, plain, H0)
check("std_T keeps its shape", grid.shape == (4, 3, 3), str(grid.shape))

# a made-up print with split bands, inside reflection and stray light in the photo
truth = json.loads(json.dumps(optics.PLACEHOLDER))
truth["part_weights"] = [[0.75, 0.25], [0.6, 0.4], [0.7, 0.3]]
truth["r_inside"] = [0.0, 0.0, 0.0]
truth["t0"] = [0.9, 0.9, 0.9]
truth["filaments"]["W"] = {"K": [[0.10, 0.12], [0.10, 0.14], [0.15, 0.2]], "S": [1.3, 1.5, 1.7]}
truth["filaments"]["C"] = {"K": [[9.0, 2.5], [3.5, 1.2], [1.0, 2.2]], "S": [0.2, 0.2, 0.2]}
truth["filaments"]["M"] = {"K": [[1.5, 0.6], [9.0, 3.0], [5.0, 6.5]], "S": [0.2, 0.2, 0.2]}
truth["filaments"]["Y"] = {"K": [[0.2, 0.3], [0.3, 1.2], [25.0, 0.4]], "S": [0.3, 0.3, 0.3]}
a = optics.stack_T([("W", 1), ("Y", 3), ("M", 2), ("C", 1), ("W", 8)], truth, H0)
b = optics.std_T(3, 2, 1, 8, 0, truth, H0)
check("split model: stack_T and std_T agree", np.allclose(a, b, rtol=1e-12), f"{np.round(a, 5).tolist()}")
stray = np.array([0.004, 0.003, 0.002])
rng = np.random.default_rng(5)
measured = {c.name: (optics.cell_T(c, truth, H0, NOZZLE) * np.exp(rng.normal(0, 0.01, 3)) + stray).tolist() for c in card["cells"] if c.stack}
measured["A2"][1] = float("nan")                                  # a band lost to the sensor's limit

kinds = ("white", "ladder", "white_x", "pair")
m1, r1 = optics.fit(measured, card, H0, NOZZLE, train_kinds=kinds, stray=True)
m2, r2 = optics.fit(measured, card, H0, NOZZLE, train_kinds=kinds, parts=2, stray=True, starts=8)
print(f"  one part per band:  held-out cells, model against reading, median {r1['rel_held_out_median']}, 90th pct {r1['rel_held_out_p90']}")
print(f"  two parts per band: held-out cells, model against reading, median {r2['rel_held_out_median']}, 90th pct {r2['rel_held_out_p90']}; stray {m2['stray']} (true {stray.tolist()})")
check("a missing band does not stop the fit", r2["cells"] == len(measured) - 1 and r2["per_cell_model_over_reading"]["A2"][1] is None)
check("two parts predict the held-out cells within 6% (90th pct, every band)", max(r2["rel_held_out_p90"]) < 0.06, str(r2["rel_held_out_p90"]))
check("two parts beat one part on the held-out cells", max(r2["rel_held_out_p90"]) < 0.5 * max(r1["rel_held_out_p90"]),
      f"{max(r2['rel_held_out_p90']):.3f} against {max(r1['rel_held_out_p90']):.3f}")
# the fitted model, used the way the generator uses it, reproduces the true print (no stray light in either)
ys, ms, cs = np.meshgrid(np.arange(0, 7, 2), np.arange(0, 7, 2), np.arange(0, 7, 2), indexing="ij")
tt, tf = optics.std_T(ys, ms, cs, 8, 0, truth, H0), optics.std_T(ys, ms, cs, 8, 0, m2, H0)
big = tt > 0.01
err = np.abs(tf / tt - 1)[big]
check("fitted model against the true print over a grid of stacks (above 1% of the backlight): 90th pct under 6%",
      np.percentile(err, 90) < 0.06, f"median {np.median(err):.3f}, 90th pct {np.percentile(err, 90):.3f}, max {err.max():.3f}")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
