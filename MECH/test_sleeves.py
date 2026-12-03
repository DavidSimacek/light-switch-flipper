"""Test sleeves for the UPPER peg: a small cap that slips over the peg tip and adds
thickness on the bat side, so the peg pushes the bat further down.

One sleeve per extra thickness (SLEEVE_T). Dots engraved in the top = extra in 0.5 mm steps
(1 dot = +0.5 mm ... 6 dots = +3.0 mm). Printed as one plate: out/3mf/test/peg_sleeves_upper.3mf

Run: freecadcmd -c "import sys; sys.path.insert(0, r'<MECH>'); import test_sleeves; test_sleeves.main()"
"""
import os

import MeshPart

from params import PEG_X0, PEG_Y0, PEG_Y1, PEG_Z_TOP, PEG_TIP_H, COVER_X0
from parts import box, cyl, fuse, V

SLEEVE_T = (0.5, 1.0, 1.5, 2.0, 2.5, 3.0)   # extra thickness on the bat side (-Y)
FIT = 0.15        # clearance per side around the peg (slip fit; add a drop of CA if loose)
WALL = 0.8        # outer side wall, top wall and end cap
LEN = COVER_X0 - 0.3 - PEG_X0   # along the peg, stops short of the cover wall

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "3mf", "test")


def make_sleeve(t, dots):
    """Built in place on the upper peg (assembly coordinates)."""
    x0, x1 = PEG_X0 - WALL, PEG_X0 + LEN
    y0, y1 = PEG_Y0 - FIT - t, PEG_Y1 + FIT + WALL
    z0, zc = PEG_Z_TOP - PEG_TIP_H, PEG_Z_TOP + FIT
    s = box(x0, x1, y0, y1, z0, zc + WALL)
    s = s.cut(box(PEG_X0, x1 + 1, PEG_Y0 - FIT, PEG_Y1 + FIT, z0 - 1, zc))   # pocket, open at +X and below
    # dots engraved 0.3 deep into the top (no support needed in any orientation)
    for i in range(dots):
        s = s.cut(cyl(0.45, (x0 + x1) / 2, y0 + 0.9 + i * 1.2, zc + WALL - 0.3, zc + WALL + 1))
    return s


def main():
    os.makedirs(OUT, exist_ok=True)
    shapes = []
    for i, t in enumerate(SLEEVE_T):
        s = make_sleeve(t, i + 1)
        bb = s.BoundBox
        s.translate(V(-bb.XMin + (i % 3) * 14, -bb.YMin + (i // 3) * 14, -bb.ZMin))  # print as modelled: open side down
        shapes.append(s)
        print(f"  sleeve +{t:.1f} mm: {i + 1} dot(s), {bb.XLength:.1f} x {bb.YLength:.1f} x {bb.ZLength:.1f} mm")
    m = MeshPart.meshFromShape(Shape=fuse(shapes), LinearDeflection=0.02, AngularDeflection=0.15, Relative=False)
    m.write(os.path.join(OUT, "peg_sleeves_upper.3mf"))
    m.write(os.path.join(OUT, "peg_sleeves_upper.stl"))
    print("  ->", os.path.join(OUT, "peg_sleeves_upper.3mf"))
