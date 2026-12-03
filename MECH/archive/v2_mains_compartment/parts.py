"""
Solid models for the right-toggle servo actuator (FreeCAD Part API).
Printed parts: base (with the mains compartment walls), slider, top rail, pinion, cover.
Reference parts (not printed): wall plate, toggles, servo, horn, XIAO nRF52840,
HLK-PM01, capacitor, screws.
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
    for ex, ey in TOP_RAIL_SCREWS:
        r = r.cut(cyl(SERVO_SCREW_PILOT_D / 2, ex, ey, zt0 - 1, TOP_RAIL_Z1 + 1))
    return r


# ------------------------------------------------------------------- base ---
def mains_walls():
    """Toggle-side wall + partition of the mains compartment, with the tongue
    that keys into the cover groove."""
    zt = COVER_INNER_TOP
    xw0, xw1 = MAINS_WALL_X0, MAINS_X0
    yp0, yp1 = MAINS_Y1, MAINS_PARTITION_Y1
    walls = [box(xw0, xw1, -INNER_Y, yp1, BASE_TOP - 0.01, zt),
             box(xw0, COVER_X1 - COVER_WALL, yp0, yp1, BASE_TOP - 0.01, zt)]
    tw = TONGUE_W / 2
    xc, yc = (xw0 + xw1) / 2, (yp0 + yp1) / 2
    walls.append(box(xc - tw, xc + tw, -INNER_Y + 0.4, yc + tw, zt - 0.01, zt + TONGUE_H))
    walls.append(box(xc - tw, COVER_X1 - COVER_WALL - 0.4, yc - tw, yc + tw, zt - 0.01, zt + TONGUE_H))
    return walls


def make_base():
    tx0, tx1, ty0, ty1 = TOGGLE_CUT
    plate = box(BASE_X0, BASE_X1, -BASE_Y, BASE_Y, PLATE_Z, BASE_TOP)
    plate = plate.cut(box(tx0, tx1, ty0, ty1, PLATE_Z - 1, BASE_TOP + 1))
    for sy in (-PLATE_SCREW_DY, PLATE_SCREW_DY):
        plate = plate.cut(cyl(PLATE_SCREW_HOLE_D / 2, TOGGLE_X, sy, PLATE_Z - 1, BASE_TOP + 1))

    # base rail: closed at -Y = bottom end stop, open at +Y for inserting the slider
    y0 = -(STOP_Y + STOP_WALL)
    y1 = y0 + RAIL_LEN
    block = rail_block(y0, y1, -STOP_Y, y1 + 1)

    parts = [plate, block]

    # lip under the cover's toggle-side wall, outside the toggle opening
    for ly0, ly1 in ((LIP_Y0, INNER_Y), (-INNER_Y, -LIP_Y0)):
        parts.append(box(COVER_X0, RAIL_BX0 + 0.01, ly0, ly1, BASE_TOP - 0.01, LIP_TOP))

    # servo bosses (M2 pilot holes)
    zt = SERVO_BOTTOM + SERVO_TAB_Z
    for hy in SERVO_HOLES_Y:
        parts.append(cyl(SERVO_BOSS_R, SERVO_SHAFT_X, hy, BASE_TOP - 0.01, zt))

    # cover bosses
    for bx, by in COVER_BOSSES:
        parts.append(cyl(COVER_BOSS_R, bx, by, BASE_TOP - 0.01, COVER_INNER_TOP))

    # mains compartment walls + end stop rib for the HLK-PM01 (beside the cable slot)
    parts += mains_walls()
    parts.append(box(MAINS_ENTRY[1] + 2.0, MAINS_X1 - 1.0, HLK_STOP_Y, HLK_STOP_Y + 0.8,
                     BASE_TOP - 0.01, BASE_TOP + 4.0))

    base = fuse(parts)

    # holes
    for hy in SERVO_HOLES_Y:
        base = base.cut(cyl(SERVO_SCREW_PILOT_D / 2, SERVO_SHAFT_X, hy, zt - 8, zt + 1))
    for bx, by in COVER_BOSSES:
        base = base.cut(cyl(SERVO_SCREW_PILOT_D / 2, bx, by, COVER_INNER_TOP - 8, COVER_INNER_TOP + 1))
    # clear the plate screw heads where the lip passes them
    for sy in (-PLATE_SCREW_DY, PLATE_SCREW_DY):
        base = base.cut(cyl(4.0, TOGGLE_X, sy, BASE_TOP - 0.01, LIP_TOP + 1))
    # XIAO recess
    ex0, ex1, ey0, ey1 = XIAO_POCKET
    base = base.cut(box(ex0, ex1, ey0, ey1, BASE_TOP - XIAO_RECESS, BASE_TOP + 1))
    # mains cable entry (drill the wall plate to match) and 5 V lead exit
    mx0, mx1, my0, my1 = MAINS_ENTRY
    base = base.cut(box(mx0, mx1, my0, my1, PLATE_Z - 1, BASE_TOP + 1))
    dx, dz, dd = DC_EXIT
    base = base.cut(Part.makeCylinder(dd / 2, MAINS_WALL + 2, V(dx, MAINS_Y1 - 1, dz), V(0, 1, 0)))
    return base


# ----------------------------------------------------------------- slider ---
def make_slider():
    xc = SLIDER_XC
    L0, L1 = -SLIDER_HALF_LEN, SLIDER_HALF_LEN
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
    return g


# ------------------------------------------------------------------ cover ---
def make_cover():
    """Encloses the servo / electronics side only. Toggle-side wall stops above
    the bat; the ceiling has grooves for the mains compartment wall tongues."""
    x0, x1, y0, y1 = COVER_X0, COVER_X1, -BASE_Y, BASE_Y
    t = COVER_WALL
    shell = box(x0, x1, y0, y1, COVER_Z0, COVER_Z1)
    shell = shell.cut(box(x0 + t, x1 - t, y0 + t, y1 - t, COVER_Z0 - 1, COVER_INNER_TOP))
    # open the toggle-side wall below the bat top (pegs, bat and lip live there)
    shell = shell.cut(box(x0 - 1, x0 + t + 0.01, -INNER_Y, INNER_Y, COVER_Z0 - 1, COVER_SIDE_Z0))

    # grooves over the compartment wall tongues
    g = GROOVE_W / 2
    xc = (MAINS_WALL_X0 + MAINS_X0) / 2
    yc = (MAINS_Y1 + MAINS_PARTITION_Y1) / 2
    zg = COVER_INNER_TOP + GROOVE_D
    shell = shell.cut(box(xc - g, xc + g, -INNER_Y - 0.01, yc + g, COVER_INNER_TOP - 1, zg))
    shell = shell.cut(box(xc - g, x1 - t + 0.01, yc - g, yc + g, COVER_INNER_TOP - 1, zg))

    # screw holes + head recesses (posts on the base, tabs on the top rail)
    for bx, by in COVER_BOSSES + TOP_RAIL_SCREWS:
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
