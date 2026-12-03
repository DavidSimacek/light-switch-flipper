"""
Build all parts, run interference checks, export STEP / STL / FCStd.

Run with FreeCAD's headless interpreter (see build.cmd):
    freecadcmd -c "import sys; sys.path.insert(0, r'<MECH>'); import build; build.main()"
"""
import math
import os
import sys

import FreeCAD as App
import Part
import Mesh
import MeshPart

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import params as P
import parts

V = App.Vector
OUT = os.path.join(HERE, "out")


def placed_pinion(pinion, sy):
    """Pinion moved to the servo shaft and rotated to mesh with slider offset sy."""
    s = pinion.copy()
    s.rotate(V(0, 0, 0), V(0, 0, 1), math.degrees(-sy / P.PITCH_R))
    s.translate(V(P.SERVO_SHAFT_X, P.SERVO_SHAFT_Y, 0))
    return s


def moved(shape, dy):
    s = shape.copy()
    s.translate(V(0, dy, 0))
    return s


def build_all():
    shapes = {
        "base": parts.make_base(),
        "slider": parts.make_slider(),
        "top_rail": parts.make_top_rail(),
        "pinion": parts.make_pinion(),
        "cover": parts.make_cover(),
        "servo": parts.make_servo(),
        "horn": parts.make_horn(),
        "xiao": parts.make_xiao(),
        "hlk_pm01": parts.make_hlk(),
        "cap": parts.make_cap(),
        "plate_screws": parts.make_plate_screws(),
        "wall_plate": parts.make_wall_plate(),
    }
    for k, s in shapes.items():
        if not s.isValid():
            print(f"WARNING: {k} shape is not valid")
    return shapes


def vol(a, b):
    try:
        return a.common(b).Volume
    except Exception as e:  # pragma: no cover
        print("  common() failed:", e)
        return float("nan")


def checks(S):
    tol = 0.05  # mm^3, numerical noise
    ok = True
    print("\n=== Interference checks (common volume, mm^3) ===")
    static = [
        ("base", "cover"), ("base", "servo"), ("base", "plate_screws"), ("base", "wall_plate"),
        ("cover", "servo"), ("cover", "plate_screws"),
        ("top_rail", "cover"), ("top_rail", "base"), ("top_rail", "servo"),
    ]
    elec = ("xiao", "hlk_pm01", "cap")
    for e in elec:
        for k in ("base", "cover", "servo", "top_rail") + tuple(x for x in elec if x > e):
            static.append((k, e) if k in ("base", "cover", "servo", "top_rail") else (e, k))
    for a, b in static:
        v = vol(S[a], S[b])
        flag = "OK " if v < tol else "HIT"
        ok &= v < tol
        print(f"  {flag} {a:>12} x {b:<12} {v:8.2f}")

    toggles = {a: parts.make_toggle(P.TOGGLE_X, a) for a in (-P.TOGGLE_ANGLE, 0.0, P.TOGGLE_ANGLE)}
    for a, t in toggles.items():
        for k in ("base", "cover", "servo"):
            v = vol(S[k], t)
            flag = "OK " if v < tol else "HIT"
            ok &= v < tol
            print(f"  {flag} {k:>12} x toggle@{a:+.0f}  {v:8.2f}")

    for sy in (-P.STROKE, 0.0, P.STROKE):
        sl = moved(S["slider"], sy)
        pin = placed_pinion(S["pinion"], sy)
        horn = placed_pinion(S["horn"], sy)
        print(f"  -- slider at {sy:+.0f} mm, pinion {math.degrees(-sy / P.PITCH_R):+.1f} deg")
        for k, s in (("base", S["base"]), ("top_rail", S["top_rail"]),
                     ("cover", S["cover"]), ("servo", S["servo"]),
                     ("xiao", S["xiao"]), ("hlk_pm01", S["hlk_pm01"]), ("cap", S["cap"]),
                     ("plate_screws", S["plate_screws"]),
                     ("pinion", pin), ("horn", horn)):
            v = vol(sl, s)
            flag = "OK " if v < tol else "HIT"
            ok &= v < tol
            print(f"  {flag} {'slider':>12} x {k:<12} {v:8.2f}")
        for k in ("cover", "servo", "base", "top_rail"):
            v = vol(pin, S[k])
            flag = "OK " if v < tol else "HIT"
            ok &= v < tol
            print(f"  {flag} {'pinion':>12} x {k:<12} {v:8.2f}")
        v = vol(pin, horn)
        flag = "OK " if v < tol else "HIT"
        ok &= v < tol
        print(f"  {flag} {'pinion':>12} x {'horn':<12} {v:8.2f}")
        v = vol(horn, S["top_rail"])
        flag = "OK " if v < tol else "HIT"
        ok &= v < tol
        print(f"  {flag} {'horn':>12} x {'top_rail':<12} {v:8.2f}")

    print("\n=== End stops ===")
    # free up to the stop, blocked just past it: bottom stop in the base rail,
    # top stop in the top rail
    free = P.STOP_Y - P.SLIDER_HALF_LEN - 0.05
    past = P.STOP_Y - P.SLIDER_HALF_LEN + 0.5
    for name, rail, sign in (("bottom (-Y), base rail", "base", -1), ("top (+Y), top rail", "top_rail", +1)):
        v_free = vol(moved(S["slider"], sign * free), S[rail])
        v_past = vol(moved(S["slider"], sign * past), S[rail])
        good = v_free < tol and v_past > 0.5
        ok &= good
        print(f"  {'OK ' if good else 'BAD'} {name}: free at {sign*free:+.2f} mm ({v_free:.2f}), "
              f"blocked at {sign*past:+.2f} mm ({v_past:.1f})")

    print("\n=== Mains compartment ===")
    ok &= mains_check(S)

    print("\n=== Function: pegs vs toggle ===")
    # centred slider must leave the toggle free in both positions (manual use)
    for a, t in toggles.items():
        v = vol(S["slider"], t)
        flag = "OK " if v < tol else "HIT"
        ok &= v < tol
        print(f"  {flag} slider@0 x toggle@{a:+.0f}: {v:.2f} (must be 0 -> hand operation free)")
    # full stroke must push through the toggle that is on the other side
    for sy, a in ((P.STROKE, -P.TOGGLE_ANGLE), (-P.STROKE, P.TOGGLE_ANGLE)):
        v = vol(moved(S["slider"], sy), toggles[a])
        flag = "OK " if v > 1 else "MISS"
        ok &= v > 1
        print(f"  {flag} slider@{sy:+.0f} x toggle@{a:+.0f}: {v:.1f} (must be > 0 -> peg drives bat)")
    # peg face position vs bat centre-line at stroke end
    face = P.PEG_Y0 - P.STROKE
    print(f"  peg inner face at full stroke: {face:+.1f} mm past centre "
          f"(bat half-width {P.TOGGLE_W/2:.1f}) -> bat pushed to {face + P.TOGGLE_W/2:+.1f} mm")
    return ok


def mains_check(S):
    """The air inside the mains compartment (box minus base, cover and HLK)
    must be one closed pocket: probe each face of the compartment for openings
    by checking that the walls around it are solid."""
    ok = True
    x0, x1, y0, y1 = P.MAINS_X0, P.MAINS_X1, P.MAINS_Y0, P.MAINS_Y1
    z0, z1 = P.BASE_TOP, P.COVER_INNER_TOP
    t = 0.6  # probe slab thickness
    solid = S["base"].fuse(S["cover"])
    slabs = {
        "toggle-side wall": parts.box(x0 - t, x0, y0, y1, z0, z1),
        "partition": parts.box(x0, x1, y1, y1 + t, z0, z1),
        "outer +X wall": parts.box(x1, x1 + t, y0, y1, z0, z1),
        "outer -Y wall": parts.box(x0, x1, y0 - t, y0, z0, z1),
        "ceiling": parts.box(x0, x1, y0, y1, z1, z1 + t),
    }
    allowed = {"partition": math.pi * (P.DC_EXIT[2] / 2) ** 2 * t}
    for name, slab in slabs.items():
        gap = slab.Volume - vol(slab, solid)
        good = gap <= allowed.get(name, 0) * 1.1 + 0.05
        ok &= good
        print(f"  {'OK ' if good else 'GAP'} {name:<17} open {gap:6.2f} mm^3"
              + ("  (5 V lead hole)" if name in allowed else ""))
    mx0, mx1, my0, my1 = P.MAINS_ENTRY
    print(f"  mains entry slot x {mx0}..{mx1}, y {my0}..{my1} -> drill the wall plate here "
          "(must be inside the electrical box)")

    print(f"  HLK-PM01 at x {P.HLK_X0:.1f}..{P.HLK_X0 + P.HLK_W:.1f}, y {P.HLK_Y0:.1f}..{P.HLK_Y0 + P.HLK_L:.1f}")
    return ok


def summary():
    print("\n=== Key numbers ===")
    print(f"  pinion pitch radius {P.PITCH_R} mm, rotation needed {P.ROTATION_NEEDED:.0f} deg "
          f"for +/-{P.STROKE} mm (servo range 180 deg)")
    print(f"  rack pitch line x={P.PITCH_LINE_X:.2f}, slider body x {P.SLIDER_X0}..{P.SLIDER_X1:.2f}")
    print(f"  pinion z {P.PINION_Z0:.2f}..{P.PINION_Z1:.2f}, pocket depth {P.POCKET_DEPTH:.2f}, "
          f"rack z {P.RACK_Z0:.2f}..{P.RACK_Z1:.2f}")
    print(f"  overall height above wall plate: {P.COVER_Z1 - P.PLATE_Z:.1f} mm")
    print(f"  footprint x {P.BASE_X0}..{P.BASE_X1}, y +/-{P.BASE_Y}")


def print_orient(name, s):
    s = s.copy()
    if name in ("cover", "top_rail"):         # print face-down / roof-down
        s.rotate(V(0, 0, 0), V(1, 0, 0), 180)
    bb = s.BoundBox
    s.translate(V(-bb.XMin, -bb.YMin, -bb.ZMin))
    return s


def export(S):
    for d in ("step", "stl"):
        os.makedirs(os.path.join(OUT, d), exist_ok=True)
    printed = ("base", "slider", "top_rail", "pinion", "cover")
    for k in printed:
        s = S[k]
        s.exportStep(os.path.join(OUT, "step", f"{k}.step"))
        m = MeshPart.meshFromShape(Shape=print_orient(k, s), LinearDeflection=0.02,
                                   AngularDeflection=0.15, Relative=False)
        m.write(os.path.join(OUT, "stl", f"{k}.stl"))
        print(f"  {k:>8}: {s.Volume/1000:6.2f} cm^3  -> step/{k}.step, stl/{k}.stl")

    # assembly (centred slider) as STEP + FreeCAD document
    asm = dict(S)
    asm["pinion"] = placed_pinion(S["pinion"], 0)
    asm["horn"] = placed_pinion(S["horn"], 0)
    asm["toggle_right"] = parts.make_toggle(P.TOGGLE_X, -P.TOGGLE_ANGLE)
    asm["toggle_left"] = parts.make_toggle(-P.TOGGLE_X, -P.TOGGLE_ANGLE)
    doc = App.newDocument("Actuator")
    objs = []
    for k, s in asm.items():
        o = doc.addObject("Part::Feature", k)
        o.Shape = s
        objs.append(o)
    doc.recompute()
    import Import
    Import.export(objs, os.path.join(OUT, "step", "assembly.step"))
    doc.saveAs(os.path.join(OUT, "assembly.FCStd"))
    App.closeDocument(doc.Name)
    print("  assembly -> step/assembly.step, assembly.FCStd")
    return asm


def main(render=True):
    S = build_all()
    summary()
    ok = checks(S)
    print("\n=== Export ===")
    asm = export(S)
    if render:
        import render as R
        R.render_all(S, asm)
    print("\nRESULT:", "ALL CHECKS PASSED" if ok else "CHECKS FAILED")
    return ok


if __name__ == "__main__":
    main()
