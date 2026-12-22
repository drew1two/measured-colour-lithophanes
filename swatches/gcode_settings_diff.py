"""List the slicer settings that differ between two G-code files.

Snapmaker Orca writes every setting it used as "; key = value" lines at the end of a
G-code file. This prints the keys whose values differ, so a file sliced in the Orca
window can be compared with one sliced from the command line before it is printed.

    python gcode_settings_diff.py <reference.gcode> <candidate.gcode>

Written 12 Dec 2026 (Claude Fable 5.2) after the pause test showed the Orca window and the
command line slicing the same project with three different values.

Differences seen on 12 Dec 2026 between the two routes and judged harmless (list formats,
ids and display colours): cooling_perimeter_transition_distance, cooling_slowdown_logic,
different_settings_to_system, filament_flow_step_size, filament_flow_support, filament_ids,
filament_multi_colors, inherits_group, overhang_threshold_participating_cooling.
internal_solid_infill_pattern also differed (monotonicline in the window, monotonic from
the command line) until the reference was sliced with monotonicline. Since the evening of
12 Dec 2026 software/litho/orca.py sets monotonicline itself and lists every process
override as changed, so a file built after that needs no special reference.

filament_flow_step_size and filament_flow_support look like bookkeeping for how many nozzle
types each filament carries values for (two in the window, one from the command line), not
print settings. That is a reading of the values, not something checked in the slicer's code.
"""
import re
import sys

KNOWN_HARMLESS = {
    "cooling_perimeter_transition_distance", "cooling_slowdown_logic", "different_settings_to_system",
    "filament_flow_step_size", "filament_flow_support", "filament_ids", "filament_multi_colors",
    "inherits_group", "overhang_threshold_participating_cooling",
}


def settings(path: str) -> dict:
    d = {}
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            m = re.match(r"^; ([A-Za-z0-9_]+) = (.*)$", line.rstrip("\n"))
            if m:
                d[m.group(1)] = m.group(2)
    return d


if __name__ == "__main__":
    a, b = settings(sys.argv[1]), settings(sys.argv[2])
    print(f"settings read: {len(a)} in the reference, {len(b)} in the candidate")
    other = 0
    for k in sorted(set(a) | set(b)):
        va, vb = a.get(k, "<missing>"), b.get(k, "<missing>")
        if va != vb:
            tag = "known, harmless" if k in KNOWN_HARMLESS else "NEW: ask before printing"
            other += k not in KNOWN_HARMLESS
            print(f"{k}  [{tag}]\n   reference: {va[:160]}\n   candidate: {vb[:160]}")
    print(f"differences outside the known list: {other}")
