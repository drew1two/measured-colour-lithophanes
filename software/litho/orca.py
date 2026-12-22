"""Snapmaker Orca: build project settings for the U1, slice from the command line, read results.

Written 1 Dec 2026 by Claude Fable 5.2.

Settings are built from a full project_settings file saved by Snapmaker Orca 2.4.1
(software/profiles/template_project_settings_u1_02_008.json) and then overridden with
Snapmaker's own system profiles, flattened through their "inherits" chains, so the
values are Snapmaker's and not ours. Our own changes go on last and are listed in
LITHO_OVERRIDES so anyone can see exactly what differs from stock.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

ORCA_DIR = Path(r"C:\Program Files\Snapmaker_Orca")
ORCA_EXE = ORCA_DIR / "snapmaker-orca.exe"
PROFILES = ORCA_DIR / "resources" / "profiles" / "Snapmaker"
TEMPLATE = Path(__file__).resolve().parents[1] / "profiles" / "template_project_settings_u1_02_008.json"

NOZZLES = {
    "0.2": {"machine": "Snapmaker U1 (0.2 nozzle)", "process": "0.08mm High Quality @Snapmaker U1 (0.2 nozzle)"},
    "0.4": {"machine": "Snapmaker U1 (0.4 nozzle)", "process": "0.08mm Standard @Snapmaker U1 (0.4 nozzle)"},
}
# Snapmaker Orca 2.4.2 (installed 12 Dec 2026) renamed the 0.4 mm SnapSpeed profile from
# "Snapmaker PLA SnapSpeed @U1" to "... @U1 0.4 nozzle" (same values), and changed the U1's
# start and head-change G-code (a head change now waits for the nozzle to reach temperature).
# The 2.4.1 profiles are kept in software/profiles/snapmaker-orca-2.4.1/ for comparison.
SNAPSPEED = {"0.2": "Snapmaker PLA SnapSpeed @U1 0.2 nozzle", "0.4": "Snapmaker PLA SnapSpeed @U1 0.4 nozzle"}
_OLD_NAMES = {"Snapmaker PLA SnapSpeed @U1 0.4 nozzle": "Snapmaker PLA SnapSpeed @U1"}   # name in 2.4.1

# Our changes to Snapmaker's 0.08 mm process, and why.
LITHO_OVERRIDES = {
    "sparse_infill_density": "100%",        # every cell is solid: the stack is the measurement
    "sparse_infill_pattern": "zig-zag",        # at 100% this prints as solid infill (monotonic lines)
    "wall_loops": "1",                      # one wall, the rest lines: fewer seams inside small cells
    "top_shell_layers": "0", "bottom_shell_layers": "0",
    "brim_type": "no_brim",
    "elefant_foot_compensation": "0",       # cells of different filaments must meet on layer 1
    "enable_prime_tower": "1",              # primes each head after it has been parked
    "enable_support": "0",
    "ironing_type": "no ironing",
    "timelapse_type": "0",
    "interface_shells": "0",
    "infill_combination": "0",
    "detect_thin_wall": "1",
    "reduce_infill_retraction": "1",
    # Pinned 12 Dec 2026. The Orca window sliced card 1 (0.4 mm) with "monotonicline" while the command
    # line used the template's "monotonic": the window takes its own preset's value for any key that is
    # not listed as changed (probable, not verified). Listing it here makes both give the same toolpaths.
    "internal_solid_infill_pattern": "monotonicline",
}

_SKIP = {"name", "inherits", "from", "type", "setting_id", "instantiation", "filament_id", "renamed_from",
         "description", "compatible_printers", "compatible_prints", "version", "compatible_printers_condition",
         "compatible_prints_condition", "is_custom_defined", "printer_variant", "nozzle_volume_type"}


def _find(kind: str, name: str) -> Path:
    p = PROFILES / kind / f"{name}.json"
    if p.exists():
        return p
    for q in (PROFILES / kind).glob("*.json"):       # a few file names differ from the profile name
        try:
            if json.loads(q.read_text(encoding="utf-8-sig")).get("name") == name:
                return q
        except Exception:
            pass
    raise FileNotFoundError(f"{kind} profile {name!r} not found under {PROFILES}")


def flatten(kind: str, name: str) -> dict:
    """A system profile with every inherited value filled in (child overrides parent)."""
    chain = []
    while name:
        try:
            d = json.loads(_find(kind, name).read_text(encoding="utf-8-sig"))
        except FileNotFoundError:
            if not chain and name in _OLD_NAMES:     # an older Snapmaker Orca: try that version's name
                name = _OLD_NAMES[name]
                continue
            if not chain:
                raise                                # the profile itself is missing: never return {} silently
            break                                    # base presets outside the Snapmaker folder
        chain.append(d)
        name = d.get("inherits", "")
    out: dict = {}
    for d in reversed(chain):
        out.update(d)
    return out


def project_settings(nozzle: str = "0.2", filaments=None, colours=None, overrides=None,
                     filament_names=None, process: str | None = None, litho: bool = True) -> dict:
    """Full project settings for a 4-head U1. `filaments` are system filament profile
    names for heads 1-4 (default SnapSpeed PLA); `colours` are display colours."""
    s = json.loads(TEMPLATE.read_text(encoding="utf-8-sig"))
    machine = flatten("machine", NOZZLES[nozzle]["machine"])
    process_name = process or NOZZLES[nozzle]["process"]
    process = flatten("process", process_name)
    filaments = list(filaments or [SNAPSPEED[nozzle]] * 4)
    fils = [flatten("filament", f) for f in filaments]

    for src in (machine, process):
        for k, v in src.items():
            if k not in _SKIP:
                s[k] = v
    for k in sorted(set().union(*[set(f) for f in fils]) - _SKIP):
        vals = []
        for i, f in enumerate(fils):
            v = f.get(k)
            if v is None:
                t = s.get(k)
                v = t[i] if isinstance(t, list) and len(t) > i else (t if t is not None else "")
            vals.append(v[0] if isinstance(v, list) and v else v)
        s[k] = vals
    s["printer_settings_id"] = NOZZLES[nozzle]["machine"]
    s["print_settings_id"] = process_name
    s["filament_settings_id"] = filaments
    s["printer_model"] = "Snapmaker U1"
    s["printer_variant"] = nozzle
    s["print_compatible_printers"] = [NOZZLES[nozzle]["machine"]]
    s["nozzle_diameter"] = [nozzle] * 4
    s["filament_colour"] = list(colours or ["#0086D6", "#EC008C", "#FCE300", "#FFFFFF"])
    # The Orca window loads its own preset and seems to apply only the keys the project lists as changed
    # (probable, from card 1 on 12 Dec 2026). So list every process-level override, not only ours:
    # an unlisted one (the light box's brim and prime tower settings were) would be dropped in the window.
    changed = set(LITHO_OVERRIDES) if litho else set()
    changed |= {k for k in (overrides or {}) if k not in machine and not any(k in f for f in fils)}
    s["different_settings_to_system"] = [";".join(sorted(changed)), "", "", "", "", ""]
    if litho:
        s.update(LITHO_OVERRIDES)
    s.update(overrides or {})
    if filament_names:
        s["filament_notes"] = list(filament_names)
    return s


def slice_project(src: Path, out_dir: Path, timeout: int = 3600) -> dict:
    """Slice plate 1 with the settings stored in the project and keep the G-code as
    <name>.gcode. (Asking the command line to also save a sliced project crashes
    Snapmaker Orca 2.4.1 after the G-code is written, so we don't ask.)
    --allow-newer-file is needed because the command line compares the project's
    "2.4.1" with its internal version number 01.10.01.50 and otherwise refuses."""
    src, out_dir = Path(src), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = out_dir / "plate_1.gcode"
    if tmp.exists():
        tmp.unlink()
    cmd = [str(ORCA_EXE), "--debug", "2", "--allow-newer-file", "--slice", "1", "--outputdir", str(out_dir), str(src)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, errors="replace")
    log = (r.stdout or "") + (r.stderr or "")
    (out_dir / (src.stem + ".slice.log")).write_text(log, encoding="utf-8")
    out = out_dir / (src.stem + ".gcode")
    res = {"returncode": r.returncode, "gcode": str(out), "ok": tmp.exists()}
    if tmp.exists():
        if out.exists():
            out.unlink()
        tmp.rename(out)
        res.update(read_gcode(out.read_text(encoding="utf-8", errors="replace")))
    else:
        res["log_tail"] = log[-1500:]
    return res


def read_gcode(g: str) -> dict:
    """Print time, filament use, head changes and pauses from Snapmaker Orca G-code."""
    res: dict = {"gcode_bytes": len(g)}
    tools = re.findall(r"^(T[0-9])\s*(?:;.*)?$", g, re.M)
    m = re.search(r"; total filament change = (\d+)", g)
    res["tool_changes"] = int(m.group(1)) if m else max(0, len(tools) - 1)
    res["tools_used"] = sorted(set(tools))
    res["pauses"] = len(re.findall(r"^;PAUSE_PRINT", g, re.M))
    m = re.search(r"; total layers count = (\d+)", g)
    res["layers"] = int(m.group(1)) if m else None
    m = re.search(r"; max_z_height: ([\d.]+)", g)
    res["max_z"] = float(m.group(1)) if m else None
    m = re.search(r"; estimated printing time \(normal mode\) = (.+)", g)
    if m:
        res["time_text"] = m.group(1).strip()
        res["time_s"] = _seconds(m.group(1))
    m = re.search(r"; filament used \[g\] = (.+)", g)
    if m:
        res["filament_g"] = [float(x) for x in m.group(1).split(",")]
        res["weight_g"] = round(sum(res["filament_g"]), 2)
    m = re.search(r"; filament used \[mm\] = (.+)", g)
    if m:
        res["filament_mm"] = [float(x) for x in m.group(1).split(",")]
    return res


def _seconds(text: str) -> int:
    tot = 0
    for n, u in re.findall(r"(\d+)\s*([dhms])", text):
        tot += int(n) * {"d": 86400, "h": 3600, "m": 60, "s": 1}[u]
    return tot


def fmt_time(seconds) -> str:
    if not seconds:
        return "?"
    h, m = divmod(int(round(seconds / 60)), 60)
    return f"{h} h {m:02d} min" if h else f"{m} min"
