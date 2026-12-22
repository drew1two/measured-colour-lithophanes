"""Write a Snapmaker Orca project file (3MF) from triangle meshes.

Written 1 Dec 2026 by Claude Fable 5.2. The package layout copies a project saved by
Snapmaker Orca 2.4.1 (one parent object whose parts each carry an extruder number).

A "part" is a dict: {"name": str, "extruder": int (1-4), "vertices": (N,3) array,
"triangles": (M,3) int array}. Coordinates are millimetres, z = 0 on the bed, and the
model is centred on x = y = 0; the build item moves it to the bed centre.
"""
from __future__ import annotations

import io
import json
import zipfile
from xml.sax.saxutils import quoteattr

import numpy as np

BED_CENTRE = (135.5, 136.0)  # Snapmaker U1, from a project saved by Snapmaker Orca 2.4.1
APP = "Snapmaker_Orca-2.4.1"

# CustomGCode::Type values used by Orca in custom_gcode_per_layer.xml
GCODE_COLOR_CHANGE, GCODE_PAUSE, GCODE_TOOL_CHANGE, GCODE_TEMPLATE, GCODE_CUSTOM = range(5)

_CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
 <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
 <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
 <Default Extension="png" ContentType="image/png"/>
 <Default Extension="gcode" ContentType="text/x.gcode"/>
</Types>
"""

_RELS = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>
"""

_MODEL_RELS = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Target="/3D/Objects/object_1.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>
"""

_NS = ('xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
       'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p"')


def _uuid(a: int, b: int) -> str:
    return f"{a:08x}-0000-4000-8000-{b:012x}"


def _mesh_xml(out: io.StringIO, vertices: np.ndarray, triangles: np.ndarray) -> None:
    v = np.asarray(vertices, dtype=np.float64)
    t = np.asarray(triangles, dtype=np.int64)
    out.write("   <mesh>\n    <vertices>\n")
    out.write("".join(f'     <vertex x="{x:.5g}" y="{y:.5g}" z="{z:.5g}"/>\n' for x, y, z in np.round(v, 4).tolist())
              if len(v) < 200000 else
              "".join(f'<vertex x="{x}" y="{y}" z="{z}"/>\n' for x, y, z in np.round(v, 4).tolist()))
    out.write("    </vertices>\n    <triangles>\n")
    out.write("".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>\n' for a, b, c in t.tolist()))
    out.write("    </triangles>\n   </mesh>\n")


def write_project(path, parts, project_settings: dict, title: str = "model",
                  pauses=(), plate_name: str = "") -> dict:
    """Write the project. `pauses` is a list of dicts {"top_z": float, "type": int,
    "extruder": int, "color": str, "extra": str, "gcode": str} for
    Metadata/custom_gcode_per_layer.xml. Returns basic counts for a log line."""
    parts = [p for p in parts if len(p["triangles"])]
    n = len(parts)
    parent_id = n + 1

    obj = io.StringIO()
    obj.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" {_NS}>\n')
    obj.write(' <metadata name="Snapmaker_Orca:3mfVersion">1</metadata>\n <resources>\n')
    for i, p in enumerate(parts, start=1):
        obj.write(f'  <object id="{i}" p:UUID="{_uuid(0x10000 + i, 1)}" type="model">\n')
        _mesh_xml(obj, p["vertices"], p["triangles"])
        obj.write("  </object>\n")
    obj.write(" </resources>\n <build/>\n</model>\n")

    main = io.StringIO()
    main.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" {_NS}>\n')
    for k, v in (("Application", APP), ("Snapmaker_Orca:3mfVersion", "1"), ("Title", title)):
        main.write(f' <metadata name="{k}">{v}</metadata>\n')
    main.write(f' <resources>\n  <object id="{parent_id}" p:UUID="{_uuid(1, 2)}" type="model">\n   <components>\n')
    for i in range(1, n + 1):
        main.write(f'    <component p:path="/3D/Objects/object_1.model" objectid="{i}" '
                   f'p:UUID="{_uuid(0x10000 + i, 3)}" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>\n')
    main.write("   </components>\n  </object>\n </resources>\n")
    main.write(f' <build p:UUID="{_uuid(2, 4)}">\n  <item objectid="{parent_id}" p:UUID="{_uuid(3, 5)}" '
               f'transform="1 0 0 0 1 0 0 0 1 {BED_CENTRE[0]} {BED_CENTRE[1]} 0" printable="1"/>\n </build>\n</model>\n')

    ms = io.StringIO()
    ms.write('<?xml version="1.0" encoding="UTF-8"?>\n<config>\n')
    ms.write(f'  <object id="{parent_id}">\n    <metadata key="name" value={quoteattr(title)}/>\n'
             f'    <metadata key="extruder" value="{parts[0]["extruder"]}"/>\n')
    for i, p in enumerate(parts, start=1):
        ms.write(f'    <part id="{i}" subtype="normal_part">\n'
                 f'      <metadata key="name" value={quoteattr(p["name"])}/>\n'
                 f'      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>\n'
                 f'      <metadata key="extruder" value="{p["extruder"]}"/>\n'
                 f'    </part>\n')
    ms.write("  </object>\n  <plate>\n    <metadata key=\"plater_id\" value=\"1\"/>\n"
             f'    <metadata key="plater_name" value={quoteattr(plate_name or title)}/>\n'
             '    <metadata key="locked" value="false"/>\n    <model_instance>\n'
             f'      <metadata key="object_id" value="{parent_id}"/>\n'
             '      <metadata key="instance_id" value="0"/>\n'
             '      <metadata key="identify_id" value="123"/>\n    </model_instance>\n  </plate>\n'
             f'  <assemble>\n   <assemble_item object_id="{parent_id}" instance_id="0" '
             f'transform="1 0 0 0 1 0 0 0 1 {BED_CENTRE[0]} {BED_CENTRE[1]} 0" offset="0 0 0" />\n  </assemble>\n</config>\n')

    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.writestr("[Content_Types].xml", _CONTENT_TYPES)
        z.writestr("_rels/.rels", _RELS)
        z.writestr("3D/3dmodel.model", main.getvalue())
        z.writestr("3D/_rels/3dmodel.model.rels", _MODEL_RELS)
        z.writestr("3D/Objects/object_1.model", obj.getvalue())
        z.writestr("Metadata/model_settings.config", ms.getvalue())
        z.writestr("Metadata/project_settings.config", json.dumps(project_settings, indent=4))
        if pauses:
            cg = ['<?xml version="1.0" encoding="utf-8"?>', "<custom_gcodes_per_layer>", "<plate>",
                  '<plate_info id="1"/>']
            for q in pauses:
                cg.append(f'<layer top_z="{q["top_z"]:.5g}" type="{q.get("type", GCODE_PAUSE)}" '
                          f'extruder="{q.get("extruder", 1)}" color={quoteattr(q.get("color", ""))} '
                          f'extra={quoteattr(q.get("extra", ""))} gcode={quoteattr(q.get("gcode", ""))}/>')
            cg += ['<mode value="MultiExtruder"/>', "</plate>", "</custom_gcodes_per_layer>"]
            z.writestr("Metadata/custom_gcode_per_layer.xml", "\n".join(cg) + "\n")
    return {"parts": n, "triangles": int(sum(len(p["triangles"]) for p in parts))}
