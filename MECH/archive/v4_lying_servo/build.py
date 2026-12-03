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
PRINTED = ("base", "slider", "pinion", "cover")


def placed_pinion(local, sy):
    """Pinion (or horn) on the servo shaft, turned to mesh with slider offset sy."""
    return parts.on_shaft(local, math.degrees(sy / P.PITCH_R))


def moved(shape, dy):
    s = shape.copy()
    s.translate(V(0, dy, 0))
    return s


def build_all():
    shapes = {
        "base": parts.make_base(),
        "slider": parts.make_slider(),
        "pinion": parts.make_pinion(),          # local frame (print orientation)
        "cover": parts.make_cover(),
        "servo": parts.make_servo(),
        "horn": parts.make_horn(),              # local frame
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

    def check(a_name, a, b_name, b, must_hit=False, note=""):
        nonlocal ok
        v = vol(a, b)
        good = v > 1 if must_hit else v < tol
        ok &= good
        flag = ("OK " if good else "MISS") if must_hit else ("OK " if good else "HIT")
        print(f"  {flag} {a_name:>12} x {b_name:<14} {v:8.2f}{note}")

    print("\n=== Interference checks (common volume, mm^3) ===")
    fixed = ("base", "cover", "servo", "xiao", "hlk_pm01", "cap", "plate_screws")
    for i, a in enumerate(fixed):
        for b in fixed[i + 1:]:
            check(a, S[a], b, S[b])
    check("base", S["base"], "wall_plate", S["wall_plate"])

    toggles = {a: parts.make_toggle(P.TOGGLE_X, a) for a in (-P.TOGGLE_ANGLE, 0.0, P.TOGGLE_ANGLE)}
    for a, t in toggles.items():
        for k in ("base", "cover", "servo"):
            check(k, S[k], f"toggle@{a:+.0f}", t)

    for sy in (-P.STROKE, 0.0, P.STROKE):
        sl = moved(S["slider"], sy)
        pin = placed_pinion(S["pinion"], sy)
        horn = placed_pinion(S["horn"], sy)
        print(f"  -- slider at {sy:+.0f} mm, pinion {math.degrees(sy / P.PITCH_R):+.1f} deg")
        for k in fixed:
            check("slider", sl, k, S[k])
        check("slider", sl, "pinion", pin)
        check("slider", sl, "horn", horn)
        for k in ("base", "cover", "servo", "hlk_pm01", "xiao", "cap"):
            check("pinion", pin, k, S[k])
        check("pinion", pin, "horn", horn)

    print("\n=== Mesh ===")
    # pinion turned by half a tooth must collide with the rack (proves the teeth engage)
    half = 180.0 / P.PINION_Z
    v = vol(S["slider"], parts.on_shaft(S["pinion"], half))
    ok &= v > 0.5
    print(f"  {'OK ' if v > 0.5 else 'BAD'} pinion turned half a tooth hits the rack ({v:.1f} mm^3) -> teeth engage")

    print("\n=== End stops (both in the base) ===")
    free = P.STOP_Y - P.SLIDER_HALF_LEN - 0.05
    past = P.STOP_Y - P.SLIDER_HALF_LEN + 0.5
    for name, sign in (("bottom (-Y)", -1), ("top (+Y)", +1)):
        v_free = vol(moved(S["slider"], sign * free), S["base"])
        v_past = vol(moved(S["slider"], sign * past), S["base"])
        good = v_free < tol and v_past > 0.5
        ok &= good
        print(f"  {'OK ' if good else 'BAD'} {name}: free at {sign*free:+.2f} mm ({v_free:.2f}), "
              f"blocked at {sign*past:+.2f} mm ({v_past:.1f})")

    print("\n=== Hold-down: slider lifted 1 mm must hit the guide lip ===")
    lifted = S["slider"].copy()
    lifted.translate(V(0, 0, 1.0))
    v = vol(lifted, S["base"])
    ok &= v > 0.5
    print(f"  {'OK ' if v > 0.5 else 'BAD'} lifted slider x base: {v:.1f} mm^3")

    print("\n=== Function: pegs vs toggle ===")
    for a, t in toggles.items():
        v = vol(S["slider"], t)
        good = v < tol
        ok &= good
        print(f"  {'OK ' if good else 'HIT'} slider@0 x toggle@{a:+.0f}: {v:.2f} (must be 0 -> hand operation free)")
    for sy, a in ((P.STROKE, -P.TOGGLE_ANGLE), (-P.STROKE, P.TOGGLE_ANGLE)):
        v = vol(moved(S["slider"], sy), toggles[a])
        good = v > 1
        ok &= good
        print(f"  {'OK ' if good else 'MISS'} slider@{sy:+.0f} x toggle@{a:+.0f}: {v:.1f} (must be > 0 -> peg drives bat)")
    face = P.PEG_Y0 - P.STROKE
    print(f"  peg inner face at full stroke: {face:+.1f} mm past centre "
          f"(bat half-width {P.TOGGLE_W/2:.1f}) -> bat pushed to {face + P.TOGGLE_W/2:+.1f} mm")

    mx0, mx1, my0, my1 = P.MAINS_ENTRY
    print(f"\n  mains entry slot x {mx0}..{mx1}, y {my0}..{my1} -> drill the wall plate here "
          "(must be inside the electrical box)")
    return ok


def summary():
    print("\n=== Key numbers ===")
    print(f"  pinion pitch radius {P.PITCH_R} mm, rotation needed {P.ROTATION_NEEDED:.0f} deg "
          f"for +/-{P.STROKE} mm (servo range 180 deg)")
    print(f"  slider bar x {P.SLIDER_X0}..{P.SLIDER_X1:.2f}, z {P.SLIDER_ZB}..{P.SLIDER_ZT}, "
          f"rack tips z {P.RACK_TIP_Z:.2f}, peg fingers to z {P.PEG_Z_TOP}")
    print(f"  servo shaft z {P.SHAFT_Z:.2f}, servo x {P.SERVO_X0:.2f}..{P.SERVO_X1:.2f}, "
          f"pinion x {P.PINION_X0:.2f}..{P.PINION_X1:.2f}, pocket depth {P.POCKET_DEPTH:.2f}")
    print(f"  overall height above wall plate: {P.COVER_Z1 - P.PLATE_Z:.1f} mm")
    print(f"  footprint x {P.BASE_X0}..{P.BASE_X1}, y +/-{P.BASE_Y}")


def print_orient(name, s):
    s = s.copy()
    if name == "cover":                    # print face-down
        s.rotate(V(0, 0, 0), V(1, 0, 0), 180)
    bb = s.BoundBox
    s.translate(V(-bb.XMin, -bb.YMin, -bb.ZMin))
    return s


def export(S):
    for d in ("step", "stl"):
        os.makedirs(os.path.join(OUT, d), exist_ok=True)
    for stale in ("step/top_rail.step", "stl/top_rail.stl"):
        p = os.path.join(OUT, stale)
        if os.path.exists(p):
            os.remove(p)
    for k in PRINTED:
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
