"""
Solid models for the right-toggle servo actuator (FreeCAD Part API).
Printed parts: base, slider, pinion, cover.
Reference parts (not printed): wall plate, toggles, servo, horn, XIAO nRF52840,
HLK-PM01, capacitor, screws.

The pinion and horn are built in a local frame (shaft = local Z, local z = 0 at
the pinion's servo-side face, increasing towards the slider) and placed on the
lying servo's shaft with on_shaft().
"""
import math
import FreeCAD as App
import Part
from params import *

V = App.Vector


# ----------------------------------------------------------------- helpers ---
def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def cyl(r, x, y, z0, z1):
    return Part.makeCylinder(r, z1 - z0, V(x, y, z0))


def cyl_x(r, y, z, x0, x1):
    return Part.makeCylinder(r, x1 - x0, V(x0, y, z), V(1, 0, 0))


def prism_xz(pts, y0, y1):
    """Polygon given in the XZ plane, extruded from y0 to y1."""
    w = Part.makePolygon([V(x, y0, z) for x, z in pts] + [V(pts[0][0], y0, pts[0][1])])
    return Part.Face(w).extrude(V(0, y1 - y0, 0))


def prism_yz(pts, x0, x1):
    """Polygon given in the YZ plane, extruded from x0 to x1."""
    w = Part.makePolygon([V(x0, y, z) for y, z in pts] + [V(x0, pts[0][0], pts[0][1])])
    return Part.Face(w).extrude(V(x1 - x0, 0, 0))


def prism_xy(pts, z0, z1):
    """Polygon given in the XY plane, extruded from z0 to z1."""
    w = Part.makePolygon([V(x, y, z0) for x, y in pts] + [V(pts[0][0], pts[0][1], z0)])
    return Part.Face(w).extrude(V(0, 0, z1 - z0))


def fuse(shapes):
    s = shapes[0]
    for t in shapes[1:]:
        s = s.fuse(t)
    return s.removeSplitter()


def on_shaft(local, turn_deg=0.0):
    """Place a pinion-frame shape on the servo shaft. turn_deg rotates it about
    the shaft (+X axis, right-handed); +turn moves the pinion's bottom to +Y."""
    s = local.copy()
    s.rotate(V(0, 0, 0), V(0, 1, 0), -90)        # local Z -> world -X, local X -> world +Z
    s.translate(V(PINION_X1, SERVO_SHAFT_Y, SHAFT_Z))
    if turn_deg:
        s.rotate(V(0, SERVO_SHAFT_Y, SHAFT_Z), V(1, 0, 0), turn_deg)
    return s


# ------------------------------------------------------------- gear maths ---
def _inv(a):
    return math.tan(a) - a


def pinion_profile(n_flank=12):
    """Closed XY outline of an involute spur gear centred on the origin.
    One tooth is centred on angle 0; with an even tooth count another tooth
    points at 180 deg (local -X = world -Z, towards the rack)."""
    m, z, pa = MODULE, PINION_Z, math.radians(PRESSURE_ANGLE)
    rp = m * z / 2
    rb = rp * math.cos(pa)
    ra = rp + m
    rf = rp - 1.25 * m
    s = math.pi * m / 2 - BACKLASH
    psi = s / (2 * rp) + _inv(pa)          # half-angle constant

    def half_angle(r):
        r = max(r, rb)
        a = math.acos(rb / r)
        return psi - _inv(a)

    radii = [max(rf, rb) + (ra - max(rf, rb)) * i / n_flank for i in range(n_flank + 1)]
    pts = []
    pitch_ang = 2 * math.pi / z
    for k in range(z):
        c = k * pitch_ang
        th = half_angle(rb)
        pts.append((rf * math.cos(c - th), rf * math.sin(c - th)))
        for r in radii:                       # right flank, root -> tip
            th = half_angle(r)
            pts.append((r * math.cos(c - th), r * math.sin(c - th)))
        for r in reversed(radii):             # left flank, tip -> root
            th = half_angle(r)
            pts.append((r * math.cos(c + th), r * math.sin(c + th)))
        th = half_angle(rb)
        pts.append((rf * math.cos(c + th), rf * math.sin(c + th)))
        a0, a1 = c + th, c + pitch_ang - th
        for i in range(1, 4):
            a = a0 + (a1 - a0) * i / 4
            pts.append((rf * math.cos(a), rf * math.sin(a)))
    return pts


# ------------------------------------------------------------------- base ---
def make_base():
    tx0, tx1, ty0, ty1 = TOGGLE_CUT
    plate = box(BASE_X0, BASE_X1, -BASE_Y, BASE_Y, PLATE_Z, BASE_TOP)
    plate = plate.cut(box(tx0, tx1, ty0, ty1, PLATE_Z - 1, BASE_TOP + 1))
    for sy in (-PLATE_SCREW_DY, PLATE_SCREW_DY):
        plate = plate.cut(cyl(PLATE_SCREW_HOLE_D / 2, TOGGLE_X, sy, PLATE_Z - 1, BASE_TOP + 1))
    parts = [plate]

    # toggle-side guide wall, outside the toggle opening. Also the bottom of the
    # enclosure wall: the pegs pass over it, the cover sits on it beyond the pegs.
    for ly0, ly1 in ((LIP_Y0, INNER_Y), (-INNER_Y, -LIP_Y0)):
        parts.append(box(COVER_X0, SLIDER_X0 - CLR, ly0, ly1, BASE_TOP - 0.01, LIP_TOP))

    # servo-side guide wall with a 45 deg hold-down lip over the slider chamfer
    k = SLIDER_X1 + SLIDER_ZT - SLIDER_CHAMFER + CLR * math.sqrt(2)
    lt = SLIDER_ZT
    guide = [(GUIDE_X0, BASE_TOP - 0.01), (GUIDE_X1, BASE_TOP - 0.01), (GUIDE_X1, lt),
             (k - lt, lt), (GUIDE_X0, k - GUIDE_X0)]
    parts.append(prism_xz(guide, -RAIL_Y, RAIL_Y))

    # end stops at both ends (the slider drops in from above, hooked under the lip)
    for y0, y1 in ((STOP_Y, RAIL_Y), (-RAIL_Y, -STOP_Y)):
        parts.append(box(SLIDER_X0 - CLR - 0.01, GUIDE_X0 + 0.01, y0, y1, BASE_TOP - 0.01, SLIDER_ZT))

    # servo posts: the tabs screw onto their servo-side faces (screws along -X)
    px0, px1 = SERVO_TAB_X0 - 0.2 - SERVO_POST_T, SERVO_TAB_X0 - 0.2
    for hy in SERVO_HOLES_Y:
        side = 1 if hy > SERVO_YC else -1
        inner = (SERVO_Y1 + 0.3) if side > 0 else (SERVO_Y0 - 0.3)
        y0, y1 = sorted((inner, hy + side * 2.5))
        parts.append(box(px0, px1, y0, y1, BASE_TOP - 0.01, SERVO_Z1))
    # rest under the servo's far end
    parts.append(box(SERVO_TAB_X1 + 4.0, SERVO_X1 - 1.0, SERVO_Y0 + 2.0, SERVO_Y1 - 2.0,
                     BASE_TOP - 0.01, SERVO_Z0))

    # cover bosses
    for bx, by in COVER_BOSSES:
        parts.append(cyl(COVER_BOSS_R, bx, by, BASE_TOP - 0.01, COVER_INNER_TOP))

    base = fuse(parts)

    # plate screw heads
    for sy in (-PLATE_SCREW_DY, PLATE_SCREW_DY):
        base = base.cut(cyl(3.9, TOGGLE_X, sy, BASE_TOP - 0.01, BASE_TOP + 2.5))
    # servo tab screws (pilot holes along X)
    for hy in SERVO_HOLES_Y:
        base = base.cut(cyl_x(SERVO_SCREW_PILOT_D / 2, hy, SHAFT_Z, px0 - 1, px1 + 0.5))
    for bx, by in COVER_BOSSES:
        base = base.cut(cyl(SERVO_SCREW_PILOT_D / 2, bx, by, COVER_INNER_TOP - 8, COVER_INNER_TOP + 1))
    # XIAO recess
    ex0, ex1, ey0, ey1 = XIAO_POCKET
    base = base.cut(box(ex0, ex1, ey0, ey1, BASE_TOP - XIAO_RECESS, BASE_TOP + 1))
    # mains cable entry (drill the wall plate to match)
    mx0, mx1, my0, my1 = MAINS_ENTRY
    base = base.cut(box(mx0, mx1, my0, my1, PLATE_Z - 1, BASE_TOP + 1))
    return base


# ----------------------------------------------------------------- slider ---
def make_slider():
    L0, L1 = -SLIDER_HALF_LEN, SLIDER_HALF_LEN
    zb, zt, c = SLIDER_ZB, SLIDER_ZT, SLIDER_CHAMFER
    bar = [(SLIDER_X0, zb), (SLIDER_X1, zb), (SLIDER_X1, zt - c), (SLIDER_X1 - c, zt), (SLIDER_X0, zt)]
    parts = [prism_xz(bar, L0, L1)]

    # pegs: upright finger + tip reaching over the bat, 45 deg chamfer under the tip
    tz = PEG_Z_TOP
    tip = [(SLIDER_X0 + 0.01, tz), (PEG_X0, tz), (PEG_X0, tz - PEG_TIP_H),
           (SLIDER_X0 + 0.01, tz - PEG_TIP_H - (SLIDER_X0 - PEG_X0))]
    for y0, y1 in ((PEG_Y0, PEG_Y1), (-PEG_Y1, -PEG_Y0)):
        parts.append(box(SLIDER_X0, PEG_COL_X1, y0, y1, zt - 0.01, tz))
        parts.append(prism_xz(tip, y0, y1))

    # rack teeth on the top face; a tooth SPACE is centred on y=0 so it meshes
    # the pinion tooth that points down
    p = math.pi * MODULE
    t = math.tan(math.radians(PRESSURE_ANGLE))
    s = p / 2 - BACKLASH
    zr, zp, zk = zt - 0.01, PITCH_LINE_Z, RACK_TIP_Z
    hr = s / 2 + (zp - zr) * t
    ht = s / 2 - (zk - zp) * t
    for kk in range(int(L0 / p) - 1, int(L1 / p) + 2):
        yc = (kk + 0.5) * p
        if yc - hr < L0 + 0.5 or yc + hr > L1 - 0.5:
            continue
        tooth = [(yc - hr, zr), (yc - ht, zk), (yc + ht, zk), (yc + hr, zr)]
        parts.append(prism_yz(tooth, RACK_X0, RACK_X1))
    return fuse(parts)


# ----------------------------------------------------------------- pinion ---
def make_pinion():
    """Pinion frame: shaft = Z, z = 0 servo-side face, z = PINION_FACE horn face."""
    g = prism_xy(pinion_profile(), 0, PINION_FACE)
    g = g.cut(cyl(HORN_HUB_D / 2 + 0.25, 0, 0, -1, PINION_FACE + 1))
    # pocket for the trimmed double-arm horn, on the face away from the servo
    floor = PINION_X1 - HORN_PLATE_X
    aw = HORN_ARM_W + 0.3
    al = HORN_ARM_SPAN + 0.4
    g = g.cut(box(-al / 2, al / 2, -aw / 2, aw / 2, floor, PINION_FACE + 1))
    g = g.cut(cyl(aw / 2 + 0.3, 0, 0, floor, PINION_FACE + 1))
    return g


def make_horn():
    """Trimmed double-arm horn in the pinion frame."""
    floor = PINION_X1 - HORN_PLATE_X
    bump = -0.6                                   # top of the servo's gear housing
    hub = cyl(HORN_HUB_D / 2, 0, 0, bump + 0.2, floor + HORN_ARM_T)
    arm = box(-HORN_ARM_SPAN / 2, HORN_ARM_SPAN / 2, -HORN_ARM_W / 2, HORN_ARM_W / 2,
              floor, floor + HORN_ARM_T)
    return hub.fuse(arm).removeSplitter()


# ------------------------------------------------------------------ cover ---
def make_cover():
    """Encloses the servo / electronics side only."""
    x0, x1, y0, y1 = COVER_X0, COVER_X1, -BASE_Y, BASE_Y
    t = COVER_WALL
    shell = box(x0, x1, y0, y1, COVER_Z0, COVER_Z1)
    shell = shell.cut(box(x0 + t, x1 - t, y0 + t, y1 - t, COVER_Z0 - 1, COVER_INNER_TOP))
    # toggle-side wall: above the bat where the pegs move, on the guide wall beyond
    shell = shell.cut(box(x0 - 1, x0 + t + 0.01, -PEG_ZONE_Y, PEG_ZONE_Y, COVER_Z0 - 1, COVER_SIDE_Z0))
    for a, b in ((PEG_ZONE_Y - 0.01, INNER_Y), (-INNER_Y, -PEG_ZONE_Y + 0.01)):
        shell = shell.cut(box(x0 - 1, x0 + t + 0.01, a, b, COVER_Z0 - 1, LIP_TOP))

    for bx, by in COVER_BOSSES:
        shell = shell.cut(cyl(COVER_SCREW_D / 2, bx, by, COVER_INNER_TOP - 1, COVER_Z1 + 1))
        shell = shell.cut(cyl(COVER_SCREW_HEAD_D / 2, bx, by, COVER_Z1 - 0.8, COVER_Z1 + 1))
    return shell


# ------------------------------------------------------- reference parts ---
def make_wall_plate():
    p = box(-58, 58, -57.5, 57.5, 0, PLATE_Z)
    for tx in (-TOGGLE_X, TOGGLE_X):
        p = p.cut(box(tx - 5, tx + 5, -12, 12, -1, PLATE_Z + 1))
    return p


def make_toggle(x, angle_deg):
    """Bat as a square bar from the pivot (x, 0, PLATE_Z); +angle tips the end to +Y."""
    w = TOGGLE_W / 2
    b = box(x - w, x + w, -w, w, PLATE_Z - 3, PLATE_Z + TOGGLE_LEN)
    b.rotate(V(x, 0, PLATE_Z), V(1, 0, 0), -angle_deg)
    return b


def make_servo():
    """SG90 lying on its side: case along X from the gear face to the bottom."""
    parts = [box(SERVO_X0, SERVO_X1, SERVO_Y0, SERVO_Y1, SERVO_Z0, SERVO_Z1)]
    parts.append(box(SERVO_TAB_X0, SERVO_TAB_X1, SERVO_YC - SERVO_TAB_LEN / 2,
                     SERVO_YC + SERVO_TAB_LEN / 2, SERVO_Z0, SERVO_Z1))
    parts.append(cyl_x(SERVO_W / 2, SERVO_SHAFT_Y, SHAFT_Z, SERVO_X0 - BUMP_H, SERVO_X0 + 0.01))
    parts.append(cyl_x(2.4, SERVO_SHAFT_Y, SHAFT_Z, SERVO_X1 - SERVO_SPLINE_TOP, SERVO_X0 - BUMP_H + 0.01))
    s = fuse(parts)
    for hy in SERVO_HOLES_Y:
        s = s.cut(cyl_x(1.1, hy, SHAFT_Z, SERVO_TAB_X0 - 1, SERVO_TAB_X1 + 1))
    return s


def make_xiao():
    """XIAO nRF52840: PCB, shield can, USB-C at the -Y end (inside the box)."""
    ex0, ex1, ey0, ey1 = XIAO_POCKET
    z0 = BASE_TOP - XIAO_RECESS
    x0, y0 = ex0 + 0.15, ey0 + 0.15
    pcb = box(x0, x0 + XIAO_W, y0, y0 + XIAO_L, z0, z0 + 1.0)
    can = box(x0 + 2.5, x0 + XIAO_W - 2.5, y0 + 8.0, y0 + XIAO_L - 1.5, z0 + 1.0, z0 + 2.6)
    xc = x0 + XIAO_W / 2
    usb = box(xc - 4.5, xc + 4.5, y0 - 0.6, y0 + 7.3, z0 + 1.0, z0 + 4.2)
    return fuse([pcb, can, usb])


def make_cap():
    r = CAP_D / 2
    return Part.makeCylinder(r, CAP_L, V(CAP_X0, CAP_YC, BASE_TOP + r), V(1, 0, 0))


def make_hlk():
    """HLK-PM01, flat, pins up: AC pins at -Y end, DC pins at +Y end (approx. pin positions)."""
    x0, y0, z0 = HLK_X0, HLK_Y0, BASE_TOP
    body = box(x0, x0 + HLK_W, y0, y0 + HLK_L, z0, z0 + HLK_H)
    xc, z1 = x0 + HLK_W / 2, z0 + HLK_H
    pins = [cyl(0.5, xc + dx, y0 + 3.0, z1 - 0.01, z1 + 6.0) for dx in (-5.0, 5.0)]          # AC L, N
    pins += [cyl(0.5, xc + dx, y0 + HLK_L - 3.0, z1 - 0.01, z1 + 6.0) for dx in (-7.5, 7.5)]  # -Vo, +Vo
    return fuse([body] + pins)


def make_plate_screws():
    s = []
    for sy in (-PLATE_SCREW_DY, PLATE_SCREW_DY):
        s.append(cyl(1.7, TOGGLE_X, sy, -6.7, BASE_TOP))
        s.append(cyl(3.5, TOGGLE_X, sy, BASE_TOP, BASE_TOP + 2.0))
    return fuse(s)
