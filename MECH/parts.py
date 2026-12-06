"""
Solid models for the right-toggle servo actuator (FreeCAD Part API).
Printed parts: base (= the wall plate), slider, top rail, pinion, cover (+ its 3 inlay colours).
Reference parts (not printed): toggles, servo, horn, XIAO nRF52840, screws.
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


def prism_xz(pts, y0, y1):
    """Polygon given in the XZ plane, extruded from y0 to y1."""
    w = Part.makePolygon([V(x, y0, z) for x, z in pts] + [V(pts[0][0], y0, pts[0][1])])
    return Part.Face(w).extrude(V(0, y1 - y0, 0))


def prism_xy(pts, z0, z1):
    """Polygon given in the XY plane, extruded from z0 to z1."""
    w = Part.makePolygon([V(x, y, z0) for x, y in pts] + [V(pts[0][0], pts[0][1], z0)])
    return Part.Face(w).extrude(V(0, 0, z1 - z0))


def fuse(shapes):
    s = shapes[0]
    for t in shapes[1:]:
        s = s.fuse(t)
    return s.removeSplitter()


# ------------------------------------------------------------- gear maths ---
def _inv(a):
    return math.tan(a) - a


def pinion_profile(n_flank=12):
    """Closed XY outline of an involute spur gear centred on the origin.
    One tooth is centred on angle 0; with an even tooth count another tooth
    points at 180 deg (towards the rack)."""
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
        # root point (radial line from rf to rb when rf < rb)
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
        # root arc to the next tooth
        a0, a1 = c + th, c + pitch_ang - th
        for i in range(1, 4):
            a = a0 + (a1 - a0) * i / 4
            pts.append((rf * math.cos(a), rf * math.sin(a)))
    return pts


# ------------------------------------------------------------------ rails ---
def rail_block(y0, y1, chan_y0, chan_y1):
    """Base-side T-slot block (floor = base plate top) with the channel cut
    from chan_y0 to chan_y1; the uncut end is the hard end stop."""
    xc = SLIDER_XC
    block = box(RAIL_BX0, RAIL_BX1, y0, y1, BASE_TOP, SLOT_BLOCK_TOP)
    w2, n2 = SLOT_W / 2, SLOT_NECK_W / 2
    z_wide = BASE_TOP + SLOT_WIDE_H
    z_neck = z_wide + (w2 - n2)                 # 45 deg taper
    chan = [(xc - w2, BASE_TOP - 0.01), (xc + w2, BASE_TOP - 0.01), (xc + w2, z_wide),
            (xc + n2, z_neck), (xc + n2, SLOT_BLOCK_TOP + 1), (xc - n2, SLOT_BLOCK_TOP + 1),
            (xc - n2, z_neck), (xc - w2, z_wide)]
    return block.cut(prism_xz(chan, chan_y0, chan_y1))


def gusset(cx, cy, r, ztop, deg):
    """Triangular rib at the foot of a column, pointing in direction deg."""
    h = min((ztop - BASE_TOP) * RIB_H_FRAC, RIB_H_MAX)
    pts = [(-0.5, BASE_TOP - 0.01), (r + RIB_L, BASE_TOP - 0.01), (r + RIB_L, BASE_TOP + 0.6),
           (r - 0.3, BASE_TOP + h), (-0.5, BASE_TOP + h)]
    rib = prism_xz(pts, -RIB_T / 2, RIB_T / 2)
    rib.rotate(V(0, 0, 0), V(0, 0, 1), deg)
    rib.translate(V(cx, cy, 0))
    return rib


def mirror_z(shape):
    """Mirror a base-side feature to the top side (about z = MIRROR_Z)."""
    return shape.mirror(V(0, 0, MIRROR_Z), V(0, 0, 1))


def make_top_rail():
    """Top T-slot rail above the pinion. Closed at +Y = top end stop.
    Slides onto the slider's top T from -Y. A tab at each end carries a cover
    screw; these hold the cover's open (toggle) side."""
    y0, y1 = TOP_RAIL_Y0, TOP_RAIL_Y1
    rail = mirror_z(rail_block(y0, y1, y0 - 1, STOP_Y))
    parts = [rail, box(RAIL_BX0, RAIL_BX1, y0, y1, TOP_RAIL_CHAN_TOP - 0.01, TOP_RAIL_Z1)]
    tw = TOP_RAIL_TAB_W / 2
    zt0 = TOP_RAIL_Z1 - 6.0
    parts.append(box(SLIDER_XC - tw, SLIDER_XC + tw, y1 - 0.01, INNER_Y - 0.3, zt0, TOP_RAIL_Z1))
    parts.append(box(SLIDER_XC - tw, SLIDER_XC + tw, -INNER_Y + 0.3, y0 + 0.01, zt0, TOP_RAIL_Z1))
    r = fuse(parts)
    # the -Y tab sits in front of the open channel end: continue the channel
    # through it so the slider can be slid in (only the roof bridges over it)
    open_end = rail_block(-INNER_Y - 1, y0 + 1, -INNER_Y - 2, y0 + 2)
    block = box(RAIL_BX0, RAIL_BX1, -INNER_Y - 1, y0 + 1, BASE_TOP, SLOT_BLOCK_TOP)
    r = r.cut(mirror_z(block.cut(open_end)))
    for ex, ey in TOP_RAIL_SCREWS:
        r = r.cut(cyl(SERVO_SCREW_PILOT_D / 2, ex, ey, zt0 - 1, TOP_RAIL_Z1 + 1))
    return r


# ------------------------------------------------------------------- base ---
def make_base():
    plate = make_plate()

    # base rail: closed at -Y = bottom end stop, open at +Y for inserting the slider
    y0 = -(STOP_Y + STOP_WALL)
    y1 = y0 + RAIL_LEN
    block = rail_block(y0, y1, -STOP_Y, y1 + 1)

    parts = [plate, block]

    # lower part of the toggle-side wall, full length, up to the peg slot
    parts.append(box(COVER_X0, RAIL_BX0 + 0.01, -INNER_Y, INNER_Y, BASE_TOP - 0.01, LIP_TOP))

    # servo bosses (M2 pilot holes)
    zt = SERVO_BOTTOM + SERVO_TAB_Z
    for hy in SERVO_HOLES_Y:
        parts.append(cyl(SERVO_BOSS_R, SERVO_SHAFT_X, hy, BASE_TOP - 0.01, zt))

    # cover bosses
    for bx, by in COVER_BOSSES:
        parts.append(cyl(COVER_BOSS_R, bx, by, BASE_TOP - 0.01, COVER_INNER_TOP))

    # gusset ribs at the foot of every column
    for (cx, cy), r, ztop, dirs in COLUMN_RIBS:
        for d in dirs:
            parts.append(gusset(cx, cy, r, ztop, d))

    base = fuse(parts)

    # holes
    for hy in SERVO_HOLES_Y:
        base = base.cut(cyl(SERVO_SCREW_PILOT_D / 2, SERVO_SHAFT_X, hy, zt - 8, zt + 1))
    for bx, by in COVER_BOSSES:
        base = base.cut(cyl(SERVO_SCREW_PILOT_D / 2, bx, by, COVER_INNER_TOP - 8, COVER_INNER_TOP + 1))
    # XIAO recess
    ex0, ex1, ey0, ey1 = XIAO_POCKET
    base = base.cut(box(ex0, ex1, ey0, ey1, BASE_TOP - XIAO_RECESS, BASE_TOP + 1))
    # 5 V / GND cable from the HLK-PM01 in the electrical box
    wx, wy, wd = WIRE_HOLE
    # angled: enters at (wx, wy) on the wall side, exits at WIRE_EXIT_X on the top
    k = (WIRE_EXIT_X - wx) / BASE_TOP
    a, b = V(wx - 3 * k, wy, -3), V(WIRE_EXIT_X + 3 * k, wy, BASE_TOP + 3)
    base = base.cut(Part.makeCylinder(wd / 2, (b - a).Length, a, b - a))
    return base


# ----------------------------------------------------------------- slider ---
def make_slider():
    xc = SLIDER_XC
    L0, L1 = SLIDER_Y0, SLIDER_HALF_LEN          # shortened at the bottom for the longer DOWN travel
    w2 = SLOT_W / 2 - CLR
    n2 = SLOT_NECK_W / 2 - CLR
    zb = SLIDER_FOOT_BOTTOM
    z_wide = BASE_TOP + SLOT_WIDE_H - CLR * 0.4142 * 2   # keeps a 0.3 normal gap on the taper
    z_neck = z_wide + (w2 - n2)
    foot = [(xc - w2, zb), (xc + w2, zb), (xc + w2, z_wide), (xc + n2, z_neck),
            (xc + n2, SLIDER_BODY_BOTTOM + 0.01), (xc - n2, SLIDER_BODY_BOTTOM + 0.01),
            (xc - n2, z_neck), (xc - w2, z_wide)]
    bottom_t = prism_xz(foot, L0, L1)
    parts = [bottom_t, mirror_z(bottom_t),          # T-foot at both ends
             box(SLIDER_X0, SLIDER_X1, L0, L1, SLIDER_BODY_BOTTOM, SLIDER_TOP)]

    # pegs: vertical tip, 45 deg chamfer underneath (prints upright without support)
    zt = PEG_Z_TOP
    z_tip_bot = zt - PEG_TIP_H
    run = SLIDER_X0 - PEG_X0
    peg = [(SLIDER_X0 + 0.01, zt), (PEG_X0, zt), (PEG_X0, z_tip_bot),
           (SLIDER_X0 + 0.01, max(z_tip_bot - run, SLIDER_BODY_BOTTOM))]
    for y0, y1 in ((PEG_Y0, PEG_Y1), (-PEG_Y1, -PEG_Y0)):
        parts.append(prism_xz(peg, y0, y1))

    # rack teeth (module 1), a tooth SPACE is centred on y=0 so it meshes the
    # pinion tooth that points at -X
    p = math.pi * MODULE
    t = math.tan(math.radians(PRESSURE_ANGLE))
    s = p / 2 - BACKLASH
    xr, xp, xt = RACK_ROOT_X - 0.01, PITCH_LINE_X, RACK_TIP_X
    k0 = int(L0 / p) - 1
    k1 = int(L1 / p) + 1
    for k in range(k0, k1 + 1):
        yc = (k + 0.5) * p
        hr = s / 2 + (xp - xr) * t
        ht = s / 2 - (xt - xp) * t
        if yc - hr < L0 + 0.5 or yc + hr > L1 - 0.5:
            continue
        tooth = [(xr, yc - hr), (xt, yc - ht), (xt, yc + ht), (xr, yc + hr)]
        parts.append(prism_xy(tooth, RACK_Z0, RACK_Z1))
    return fuse(parts)


# ----------------------------------------------------------------- pinion ---
def make_pinion():
    """Built at the origin (shaft axis = Z), Z from PINION_Z0 to PINION_Z1."""
    g = prism_xy(pinion_profile(), PINION_Z0, PINION_Z1)
    g = g.cut(cyl(HORN_HUB_D / 2 + 0.25, 0, 0, PINION_Z0 - 1, PINION_Z1 + 1))
    # pocket for the trimmed double-arm horn (arms along X)
    aw = HORN_ARM_W + 0.3
    al = HORN_ARM_SPAN + 0.4
    g = g.cut(box(-al / 2, al / 2, -aw / 2, aw / 2, POCKET_FLOOR_Z, PINION_Z1 + 1))
    g = g.cut(cyl(aw / 2 + 0.3, 0, 0, POCKET_FLOOR_Z, PINION_Z1 + 1))
    # pilots for two screws through the horn's innermost arm holes
    for hx in ((-HORN_HOLE_R, HORN_HOLE_R) if HORN_SCREWS else ()):
        g = g.cut(cyl(HORN_SCREW_PILOT_D / 2, hx, 0, PINION_Z0 - 1, PINION_Z1 + 1))
    return g


# ------------------------------------------------------------------ cover ---
def make_cover(art=True):
    """Encloses the servo / electronics side only. The toggle-side wall sits on
    the plate's lower wall; the pegs pass through one slot, closed at both ends.
    With art, the pockets for the cover-art inlay (make_cover_art) are cut into the face."""
    x0, x1, y0, y1 = COVER_X0, COVER_X1, -BASE_Y, BASE_Y
    t = COVER_WALL
    shell = box(x0, x1, y0, y1, COVER_Z0, COVER_Z1)
    shell = shell.cut(box(RAIL_BX0, x1 - t, y0 + t, y1 - t, COVER_Z0 - 1, COVER_INNER_TOP))
    # toggle-side wall stands on the plate's lower wall (which reaches LIP_TOP)
    shell = shell.cut(box(x0 - 1, RAIL_BX0 + 0.01, -INNER_Y, INNER_Y, COVER_Z0 - 1, LIP_TOP))
    # peg slot, closed at both ends
    shell = shell.cut(box(x0 - 1, RAIL_BX0 + 0.01, -SLOT_Y_DOWN, SLOT_Y, LIP_TOP - 1, SLOT_TOP))

    # screw holes + head recesses (posts on the base, tabs on the top rail)
    for bx, by in COVER_BOSSES + TOP_RAIL_SCREWS:
        shell = shell.cut(cyl(COVER_SCREW_D / 2, bx, by, COVER_INNER_TOP - 1, COVER_Z1 + 1))
        shell = shell.cut(cyl(COVER_SCREW_HEAD_D / 2, bx, by, COVER_Z1 - 0.8, COVER_Z1 + 1))
    if art:
        for s in make_cover_art().values():
            shell = shell.cut(s)
    return shell


def _stick(p0, p1, z0, z1, w=INLAY_LINE):
    """Bar of width w from p0 to p1 with round ends."""
    (x0, y0), (x1, y1) = p0, p1
    L = math.hypot(x1 - x0, y1 - y0)
    nx, ny = -(y1 - y0) / L * w / 2, (x1 - x0) / L * w / 2
    bar = prism_xy([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], z0, z1)
    return fuse([bar, cyl(w / 2, x0, y0, z0, z1), cyl(w / 2, x1, y1, z0, z1)])


def make_cover_art():
    """Flush inlay in the cover's outer face, one solid per filament colour:
    a light switch (bat up = ON) with a cable up to a snowman. Higher colours win
    where shapes overlap: orange > black > white, so the solids never overlap."""
    z0, z1 = COVER_Z1 - INLAY_D, COVER_Z1
    cx = ART_X
    (yb, ym, yh), (rb, rm, rh) = SNOW_C, SNOW_R
    dot = INLAY_DOT_D / 2

    white = [cyl(r, cx, y, z0, z1) for y, r in zip(SNOW_C, SNOW_R)]
    black, orange = [], []

    # hat
    brim_y = yh + rh - SNOW_OVERLAP
    black.append(box(cx - HAT_BRIM[0] / 2, cx + HAT_BRIM[0] / 2, brim_y, brim_y + HAT_BRIM[1], z0, z1))
    crown_y = brim_y + HAT_BRIM[1]
    black.append(box(cx - HAT_CROWN[0] / 2, cx + HAT_CROWN[0] / 2, crown_y, crown_y + HAT_CROWN[1], z0, z1))
    # face, buttons
    black += [cyl(dot, cx + s * 1.6, yh + 1.0, z0, z1) for s in (-1, 1)]
    black += [cyl(dot, cx, y, z0, z1) for y in (ym + 2.1, ym - 2.3, yb + 2.0)]
    orange.append(prism_xy([(cx - 0.2, yh - 0.2), (cx - 0.2, yh - 2.0), (cx + 4.0, yh - 1.3)], z0, z1))
    # stick arms with a twig each
    for s in (-1, 1):
        a0 = (cx + s * (rm - 1.0), ym + 1.5)
        a1 = (cx + s * (rm + ARM_REACH[0]), ym + 1.5 + ARM_REACH[1])
        black.append(_stick(a0, a1, z0, z1))
        black.append(_stick((a1[0] - s * 2.2, a1[1] - 1.3), (a1[0] - s * 1.0, a1[1] + 2.2), z0, z1))

    # switch icon: black frame around a white plate, black slot and screws, orange bat
    pw, ph = SW_PLATE
    t = INLAY_LINE
    sy = SW_YC
    black.append(box(cx - pw / 2, cx + pw / 2, sy - ph / 2, sy + ph / 2, z0, z1)
                 .cut(box(cx - pw / 2 + t, cx + pw / 2 - t, sy - ph / 2 + t, sy + ph / 2 - t, z0 - 1, z1 + 1)))
    white.append(box(cx - pw / 2 + t, cx + pw / 2 - t, sy - ph / 2 + t, sy + ph / 2 - t, z0, z1))
    black.append(box(cx - SW_SLOT[0] / 2, cx + SW_SLOT[0] / 2, sy - SW_SLOT[1] / 2, sy + SW_SLOT[1] / 2, z0, z1))
    black += [cyl(dot, cx, sy + e * (ph / 2 - 2.0), z0, z1) for e in (-1, 1)]
    bw0, bw1, bl = SW_BAT
    orange.append(prism_xy([(cx - bw0 / 2, sy), (cx + bw0 / 2, sy), (cx + bw1 / 2, sy + bl), (cx - bw1 / 2, sy + bl)],
                           z0, z1))

    # cable: half a sine from the plate top into the bottom ball
    ya, yz = sy + ph / 2 - t / 2, SNOW_Y0 + 1.0
    n = 12
    pts = [(cx - CABLE_WIGGLE * math.sin(math.pi * k / n), ya + (yz - ya) * k / n) for k in range(n + 1)]
    black += [_stick(p, q, z0, z1) for p, q in zip(pts, pts[1:])]

    o = fuse(orange)
    b = fuse(black).cut(o)
    w = fuse(white).cut(o).cut(b)
    return {"inlay_white": w.removeSplitter(), "inlay_black": b.removeSplitter(), "inlay_orange": o}


# ------------------------------------------------------- reference parts ---
def make_plate():
    """Printed two-gang wall plate: front face, perimeter skirt to the wall,
    bosses on the switch straps, toggle openings and countersunk screw holes."""
    f0 = PLATE_Z - PLATE_FACE_T
    p = box(-PLATE_X, PLATE_X, -PLATE_Y, PLATE_Y, 0, PLATE_Z)
    t = PLATE_SKIRT_T
    hx = min(PLATE_HOLLOW_X, PLATE_X - t)
    rw = PLATE_RIB_W / 2
    for x0, x1 in ((-hx, -rw), (rw, hx)):          # two hollows, one per gang
        p = p.cut(box(x0, x1, -PLATE_Y + t, PLATE_Y - t, -1, f0))
    screws = [(sx, sy) for sx in (-TOGGLE_X, TOGGLE_X) for sy in (-PLATE_SCREW_DY, PLATE_SCREW_DY)]
    p = fuse([p] + [cyl(PLATE_BOSS_R, sx, sy, PLATE_PAD_Z, f0 + 0.01) for sx, sy in screws])
    w, h = TOGGLE_OPENING
    for tx in (-TOGGLE_X, TOGGLE_X):
        p = p.cut(box(tx - w / 2, tx + w / 2, -h / 2, h / 2, -1, PLATE_Z + 1))
    r0, r1, sl = PLATE_SCREW_HOLE_D / 2, CSK_D / 2, PLATE_SCREW_SLOT
    zc = PLATE_Z - (r1 - r0)
    for sx, sy in screws:
        # countersunk slot, +/- sl in Y
        for yy in ((sy - sl, sy + sl) if sl > 0 else (sy,)):
            p = p.cut(cyl(r0, sx, yy, -1, PLATE_Z + 1))
            p = p.cut(Part.makeCone(r0, r1 + 1, r1 - r0 + 1, V(sx, yy, zc)))   # 90 deg, past the face
        if sl <= 0:
            continue
        p = p.cut(box(sx - r0, sx + r0, sy - sl, sy + sl, -1, PLATE_Z + 1))
        vee = [(sx - r0, zc), (sx + r0, zc), (sx + r1, PLATE_Z), (sx + r1, PLATE_Z + 1),
               (sx - r1, PLATE_Z + 1), (sx - r1, PLATE_Z)]
        p = p.cut(prism_xz(vee, sy - sl, sy + sl))
    return p


def make_test_plate():
    """Fit-test copy of the printed plate alone (no actuator): same outline, hollow
    back, rim, pads, toggle openings, screw holes; the 5 V hole straight at its entry."""
    wx, wy, wd = WIRE_HOLE
    return make_plate().cut(cyl(wd / 2, wx, wy, -1, PLATE_Z + 1))


def make_toggle(x, angle_deg):
    """Bat as a bar from the pivot (x, 0, TOGGLE_PIVOT_Z), fitted to the measured
    tip height and tip travel; +angle tips the end to +Y."""
    w, h = TOGGLE_W / 2, TOGGLE_T / 2
    b = box(x - w, x + w, -h, h, TOGGLE_PIVOT_Z, TOGGLE_PIVOT_Z + TOGGLE_LEN)
    b.rotate(V(x, 0, TOGGLE_PIVOT_Z), V(1, 0, 0), -angle_deg)
    return b


def make_servo():
    z0 = SERVO_BOTTOM
    parts = [box(SERVO_X0, SERVO_X1, SERVO_Y0, SERVO_Y1, z0, z0 + SERVO_H)]
    tz = z0 + SERVO_TAB_Z
    parts.append(box(SERVO_X0, SERVO_X1, SERVO_YC - SERVO_TAB_LEN / 2, SERVO_YC + SERVO_TAB_LEN / 2,
                     tz, tz + SERVO_TAB_T))
    parts.append(cyl(SERVO_W / 2, SERVO_SHAFT_X, SERVO_SHAFT_Y, z0 + SERVO_H - 0.01, z0 + SERVO_BUMP_TOP))
    parts.append(cyl(2.4, SERVO_SHAFT_X, SERVO_SHAFT_Y, z0 + SERVO_BUMP_TOP - 0.01, z0 + SERVO_SPLINE_TOP))
    s = fuse(parts)
    for hy in SERVO_HOLES_Y:
        s = s.cut(cyl(1.1, SERVO_SHAFT_X, hy, tz - 1, tz + SERVO_TAB_T + 1))
    return s


def make_horn():
    """Trimmed double-arm horn, at the origin like the pinion."""
    zp = POCKET_FLOOR_Z
    hub = cyl(HORN_HUB_D / 2, 0, 0, SERVO_BOTTOM + SERVO_BUMP_TOP + 0.2, zp + HORN_ARM_T)
    arm = box(-HORN_ARM_SPAN / 2, HORN_ARM_SPAN / 2, -HORN_ARM_W / 2, HORN_ARM_W / 2, zp, zp + HORN_ARM_T)
    return hub.fuse(arm).removeSplitter()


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


def make_plate_screws():
    """#6-32 oval heads, seated in the countersinks (all four)."""
    s = []
    r0, r1 = 1.7, CSK_D / 2 - 0.2
    for sx in (-TOGGLE_X, TOGGLE_X):
        for sy in (-PLATE_SCREW_DY, PLATE_SCREW_DY):
            s.append(cyl(1.6, sx, sy, -12.7, PLATE_Z - (r1 - r0)))
            s.append(Part.makeCone(r0, r1, r1 - r0, V(sx, sy, PLATE_Z - (r1 - r0) - 0.01)))
            s.append(cyl(r1, sx, sy, PLATE_Z - 0.02, PLATE_Z + 0.6))   # oval dome, approx.
    return fuse(s)
