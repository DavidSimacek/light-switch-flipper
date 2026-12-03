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
        "cap": parts.make_cap(),
        "plate_screws": parts.make_plate_screws(),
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
        ("base", "cover"), ("base", "servo"), ("base", "plate_screws"),
        ("cover", "servo"), ("cover", "plate_screws"),
        ("top_rail", "cover"), ("top_rail", "base"), ("top_rail", "servo"),
    ]
    elec = ("xiao", "cap")
    for e in elec:
        for k in ("base", "cover", "servo", "top_rail") + tuple(x for x in elec if x > e):
            static.append((k, e) if k in ("base", "cover", "servo", "top_rail") else (e, k))
    for a, b in static:
        v = vol(S[a], S[b])
        flag = "OK " if v < tol else "HIT"
        ok &= v < tol
        print(f"  {flag} {a:>12} x {b:<12} {v:8.2f}")

    toggles = {a: parts.make_toggle(P.TOGGLE_X, a) for a in (-P.TOGGLE_ANGLE, 0.0, P.TOGGLE_ANGLE)}
    for a in (-P.TOGGLE_ANGLE, 0.0, P.TOGGLE_ANGLE):
        v = vol(S["base"], parts.make_toggle(-P.TOGGLE_X, a))
        flag = "OK " if v < tol else "HIT"
        ok &= v < tol
        print(f"  {flag} {'base':>12} x left toggle@{a:+.0f} {v:8.2f}")
    for a, t in toggles.items():
        for k in ("base", "cover", "servo"):
            v = vol(S[k], t)
            flag = "OK " if v < tol else "HIT"
            ok &= v < tol
            print(f"  {flag} {k:>12} x toggle@{a:+.0f}  {v:8.2f}")

    for sy in (-P.STROKE_DOWN_MAX, -P.STROKE_DOWN, -P.STROKE, 0.0, P.STROKE):
        sl = moved(S["slider"], sy)
        pin = placed_pinion(S["pinion"], sy)
        horn = placed_pinion(S["horn"], sy)
        print(f"  -- slider at {sy:+.0f} mm, pinion {math.degrees(-sy / P.PITCH_R):+.1f} deg")
        for k, s in (("base", S["base"]), ("top_rail", S["top_rail"]),
                     ("cover", S["cover"]), ("servo", S["servo"]),
                     ("xiao", S["xiao"]), ("cap", S["cap"]),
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

    print("\n=== Measured horn height (pinion sits %.1f mm lower than designed) ===" % -P.HORN_MEASURED_SHIFT)
    for sy in (-P.STROKE_DOWN_MAX, -P.STROKE, 0.0, P.STROKE):
        pin = placed_pinion(S["pinion"], sy)
        pin.translate(V(0, 0, P.HORN_MEASURED_SHIFT))
        for k, s in (("slider", moved(S["slider"], sy)), ("top_rail", S["top_rail"]), ("base", S["base"])):
            v = vol(pin, s)
            ok &= v < tol
            print(f"  {'OK ' if v < tol else 'HIT'} {'pinion@real':>12} x {k:<10} at {sy:+.0f} mm {v:8.2f}")
    z0 = P.PINION_Z0 + P.HORN_MEASURED_SHIFT
    z1 = P.PINION_Z1 + P.HORN_MEASURED_SHIFT
    gap = z0 - (P.BASE_TOP + 26.5)          # measured gear housing top, 26.5 above the plate
    inrack = z0 >= P.RACK_Z0 and z1 <= P.RACK_Z1
    ok &= gap > 0.3 and inrack
    print(f"  {'OK ' if gap > 0.3 else 'BAD'} gap to the measured gear housing {gap:.2f} mm")
    print(f"  {'OK ' if inrack else 'BAD'} pinion face {z0:.2f}..{z1:.2f} within the rack {P.RACK_Z0:.2f}..{P.RACK_Z1:.2f}")

    print("\n=== End stops ===")
    # free up to the stop, blocked just past it: bottom stop in the base rail,
    # top stop in the top rail
    for name, rail, sign, end in (("bottom (-Y), base rail", "base", -1, -P.SLIDER_Y0),
                                  ("top (+Y), top rail", "top_rail", +1, P.SLIDER_HALF_LEN)):
        free = P.STOP_Y - end - 0.05
        past = P.STOP_Y - end + 0.5
        v_free = vol(moved(S["slider"], sign * free), S[rail])
        v_past = vol(moved(S["slider"], sign * past), S[rail])
        good = v_free < tol and v_past > 0.5
        ok &= good
        print(f"  {'OK ' if good else 'BAD'} {name}: free at {sign*free:+.2f} mm ({v_free:.2f}), "
              f"blocked at {sign*past:+.2f} mm ({v_past:.1f})")

    print("\n=== Assembly path ===")
    # the slider must slide in from the open end of each rail without hitting anything
    for name, rail, sign in (("slider into top rail from -Y", "top_rail", -1),
                             ("slider into base rail from +Y", "base", +1)):
        worst = max(vol(moved(S["slider"], sign * d), S[rail]) for d in range(0, 112, 2))
        good = worst < tol
        ok &= good
        print(f"  {'OK ' if good else 'BAD'} {name}: worst overlap {worst:.2f} mm3")

    wx, wy, wd = P.WIRE_HOLE
    print(f"\n  5 V cable hole: wall side at x {wx:.2f}, y {wy}, d {wd} (must be inside the electrical box)")
    tilt = math.degrees(math.atan2(P.WIRE_EXIT_X - wx, P.BASE_TOP))
    edge = P.WIRE_EXIT_X - wd / 2 / math.cos(math.radians(tilt))
    good = edge - P.RAIL_BX1 >= 0.3
    ok &= good
    print(f"  {'OK ' if good else 'BAD'} angled {tilt:.0f} deg, exits on top at x {P.WIRE_EXIT_X}; "
          f"exit edge {edge - P.RAIL_BX1:.2f} mm beside the rail")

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
    face = P.STROKE - P.PEG_Y0
    print(f"  bat (fitted): pivot z {P.TOGGLE_PIVOT_Z:+.1f}, length {P.TOGGLE_LEN:.1f}, "
          f"+/-{P.TOGGLE_ANGLE:.0f} deg, tip {P.TOGGLE_TIP_Z:.1f} from the wall")
    print(f"  pegs z {P.PEG_Z_TOP - P.PEG_TIP_H:.1f}..{P.PEG_Z_TOP:.1f}, inner faces +/-{P.PEG_Y0:.2f} "
          f"({P.PEG_HAND_CLEAR:.1f} beyond the bat tip's outer edge {P.TOGGLE_OUTER_Y:.2f})")
    print(f"  full stroke: peg face at {face:+.1f} -> bat centre pushed to "
          f"{face + P.TOGGLE_T/2:+.1f} mm (must be > 0 to flip); DOWN travel {P.STROKE_DOWN} mm "
          f"(room for {P.STROKE_DOWN_MAX}) -> {face + P.DOWN_EXTRA + P.TOGGLE_T/2:+.1f} mm")
    return ok


def summary():
    print("\n=== Key numbers ===")
    print(f"  pinion pitch radius {P.PITCH_R} mm, rotation needed {P.ROTATION_NEEDED:.0f} deg "
          f"for +/-{P.STROKE} mm (servo range 180 deg)")
    print(f"  rack pitch line x={P.PITCH_LINE_X:.2f}, slider body x {P.SLIDER_X0}..{P.SLIDER_X1:.2f}")
    print(f"  pinion z {P.PINION_Z0:.2f}..{P.PINION_Z1:.2f}, pocket depth {P.POCKET_DEPTH:.2f}, "
          f"rack z {P.RACK_Z0:.2f}..{P.RACK_Z1:.2f}")
    print(f"  overall depth from the wall: {P.COVER_Z1:.1f} mm "
          f"({P.COVER_Z1 - P.PLATE_Z:.1f} above the plate face)")
    print(f"  plate {2 * P.PLATE_X:.1f} x {2 * P.PLATE_Y:.1f} mm, actuator x {P.COVER_X0:.1f}..{P.BASE_X1}")


def print_orient(name, s):
    s = s.copy()
    if name in ("cover", "top_rail"):         # print face-down / roof-down
        s.rotate(V(0, 0, 0), V(1, 0, 0), 180)
    bb = s.BoundBox
    s.translate(V(-bb.XMin, -bb.YMin, -bb.ZMin))
    return s


def export(S):
    for d in ("step", "stl", "3mf"):
        os.makedirs(os.path.join(OUT, d), exist_ok=True)
    printed = ("base", "slider", "top_rail", "pinion", "cover")
    for k in printed:
        s = S[k]
        s.exportStep(os.path.join(OUT, "step", f"{k}.step"))
        m = MeshPart.meshFromShape(Shape=print_orient(k, s), LinearDeflection=0.02,
                                   AngularDeflection=0.15, Relative=False)
        m.write(os.path.join(OUT, "stl", f"{k}.stl"))
        m.write(os.path.join(OUT, "3mf", f"{k}.3mf"))
        print(f"  {k:>8}: {s.Volume/1000:6.2f} cm^3  -> step/{k}.step, stl/{k}.stl, 3mf/{k}.3mf")

    # thin fit-test plate (not part of the assembly)
    s = parts.make_test_plate()
    assert s.isValid()
    m = MeshPart.meshFromShape(Shape=print_orient("test_plate", s), LinearDeflection=0.02,
                               AngularDeflection=0.15, Relative=False)
    m.write(os.path.join(OUT, "stl", "test_plate.stl"))
    m.write(os.path.join(OUT, "3mf", "test_plate.3mf"))
    print(f"  test_plate: {s.Volume/1000:6.2f} cm^3  -> stl/test_plate.stl, 3mf/test_plate.3mf")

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
