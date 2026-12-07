"""
Interactive three.js viewer of the assembly -> out/viewer.html (one self-contained file).

Every part is tessellated straight from the FreeCAD model and embedded in the page,
so the page opens from disk (double-click). three.js itself comes from a CDN.

Run with FreeCAD's headless interpreter (see viewer.cmd):
    freecadcmd -c "import sys; sys.path.insert(0, r'<MECH>'); import viewer; viewer.main()"
"""
import base64
import json
import math
import os
import sys

import FreeCAD as App
import MeshPart

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import params as P
import parts
import build
from render import COL

V = App.Vector
OUT = os.path.join(HERE, "out")
TEMPLATE = os.path.join(HERE, "viewer_template.html")

# (key, label, group) in draw order; group decides the explode offset and the UI list
PARTS = [
    ("base", "Base / wall plate", "printed"),
    ("slider", "Slider (rack + pegs)", "printed"),
    ("top_rail", "Top rail", "printed"),
    ("pinion", "Pinion", "printed"),
    ("cover", "Cover", "printed"),
    ("inlay_white", "Cover art: white", "art"),
    ("inlay_black", "Cover art: black", "art"),
    ("inlay_orange", "Cover art: orange", "art"),
    ("servo", "SG90 servo", "ref"),
    ("horn", "Servo horn (trimmed)", "ref"),
    ("xiao", "XIAO nRF52840", "ref"),
    ("plate_screws", "Plate screws", "ref"),
    ("toggle_right", "Right toggle", "ref"),
    ("toggle_left", "Left toggle", "ref"),
]
EXPLODE = {"slider": 15, "top_rail": 72, "servo": 35, "pinion": 60, "horn": 52, "xiao": 20,
           "cover": 95, "inlay_white": 95, "inlay_black": 95, "inlay_orange": 95}


def b64(arr_bytes):
    return base64.b64encode(arr_bytes).decode("ascii")


def encode(shape, defl):
    """Mesh -> base64 float32 positions (0.001 mm grid is plenty) + uint32 indices."""
    import array
    m = MeshPart.meshFromShape(Shape=shape, LinearDeflection=defl, AngularDeflection=0.2, Relative=False)
    pts, facets = m.Topology
    pos = array.array("f", [c for p in pts for c in (p.x, p.y, p.z)])
    idx = array.array("I", [i for f in facets for i in f])
    if sys.byteorder != "little":
        pos.byteswap()
        idx.byteswap()
    return {"pos": b64(pos.tobytes()), "idx": b64(idx.tobytes()), "tris": len(facets)}


# printed parts side by side on a bed, in print orientation (as build.print_orient)
LAYOUT = [("base", "base.stl"), ("cover", "cover.stl + 3 inlays"), ("slider", "slider.stl"),
          ("top_rail", "top_rail.stl"), ("pinion", "pinion.stl")]
LAYOUT_GAP = 14.0


def print_layout(S):
    """Per printed part: flip (180 deg about X, like build.print_orient), then move by t,
    both applied to the part as placed in the assembly. Bed: z up, parts in a row along X."""
    out, x = {}, 0.0
    for k, label in LAYOUT:
        flip = k in ("cover", "top_rail")
        s = S[k].copy()
        if flip:
            s.rotate(V(0, 0, 0), V(1, 0, 0), 180)
        bb = s.BoundBox
        t = [x - bb.XMin, -(bb.YMin + bb.YMax) / 2, -bb.ZMin]
        out[k] = {"flip": flip, "t": t, "label": label,
                  "size": [round(bb.XLength, 1), round(bb.YLength, 1), round(bb.ZLength, 1)]}
        if k == "cover":                       # inlays ride with the cover
            for a in ("inlay_white", "inlay_black", "inlay_orange"):
                out[a] = {"flip": True, "t": t, "label": None}
        x += bb.XLength + LAYOUT_GAP
    w = x - LAYOUT_GAP
    for v in out.values():                     # centre the row on the origin
        v["t"] = [round(v["t"][0] - w / 2, 4), round(v["t"][1], 4), round(v["t"][2], 4)]
    return out


def run_checks(S):
    """build.checks() with its log captured, so the page can show what was verified."""
    import contextlib
    import io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        ok = build.checks(S)
    log = buf.getvalue()
    sys.stdout.write(log)
    lines = [l.strip() for l in log.splitlines()]
    n_ok = sum(1 for l in lines if l.startswith("OK"))
    bad = [l for l in lines if l.startswith(("BAD", "HIT"))]
    return {"ok": bool(ok), "passed": n_ok, "failed": bad, "log": log}


def main():
    import datetime
    S = build.build_all()
    check = run_checks(S)
    S["pinion"] = build.placed_pinion(S["pinion"], 0)        # at the shaft, 0 deg; JS turns it
    S["horn"] = build.placed_pinion(S["horn"], 0)
    S["toggle_right"] = parts.make_toggle(P.TOGGLE_X, 0)      # upright; JS tilts it about the pivot
    S["toggle_left"] = parts.make_toggle(-P.TOGGLE_X, 0)

    layout = print_layout(S)
    models = []
    total = 0
    for k, label, group in PARTS:
        s = S[k]
        defl = 0.01 if group == "art" else 0.03
        e = encode(s, defl)
        total += e["tris"]
        models.append({"key": k, "label": label, "group": group, "color": COL.get(k, "#cccccc"),
                       "explode": EXPLODE.get(k, 0), "volume": round(s.Volume, 1),
                       "layout": layout.get(k), **e})
        print(f"  {k:<14} {e['tris']:7d} triangles")

    cfg = {
        "pitchR": P.PITCH_R,
        "shaft": [P.SERVO_SHAFT_X, P.SERVO_SHAFT_Y],
        "toggleX": P.TOGGLE_X,
        "pivotZ": P.TOGGLE_PIVOT_Z,
        "batLen": P.TOGGLE_LEN,
        "batHalfT": P.TOGGLE_T / 2,
        "throw": P.TOGGLE_ANGLE,
        "pegY0": P.PEG_Y0,
        "pegZTop": P.PEG_Z_TOP,
        "pegZBot": P.PEG_Z_TOP - P.PEG_TIP_H,
        "strokeUp": P.STROKE,
        "strokeDown": P.STROKE_DOWN,
        "strokeDownMax": P.STROKE_DOWN_MAX,
        "plate": [P.PLATE_X, P.PLATE_Y],
        "coverZ1": P.COVER_Z1,
        "built": datetime.date.today().isoformat(),
        "check": check,
    }

    with open(TEMPLATE, encoding="utf-8") as f:
        html = f.read()
    html = html.replace("/*__MODELS__*/null", json.dumps(models, separators=(",", ":")))
    html = html.replace("/*__CFG__*/null", json.dumps(cfg))
    path = os.path.join(OUT, "viewer.html")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(html)
    print(f"  {total} triangles -> out/viewer.html ({os.path.getsize(path) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
