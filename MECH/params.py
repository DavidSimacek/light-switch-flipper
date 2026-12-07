"""
Design parameters for the right-toggle servo actuator (all mm).

Coordinate system (same as the concept viewer):
  X  across the wall, +X = away from the left switch (toggle at X=TOGGLE_X)
  Y  along the wall, vertical; the toggle bat throws in +/-Y
  Z  out of the wall; Z=0 is the wall, Z=PLATE_Z is the front of the wall plate

The printed wall plate IS the base: it replaces the original two-gang plate,
covers both switches and carries the actuator. The HLK-PM01 lives inside the
electrical box; only 5 V and GND come through the plate into the actuator.

Values marked  # MEASURE  depend on your hardware - check them with calipers
before printing; everything else is derived from them.
"""
import math

# --- Existing switch / wall plate (US two-gang toggle plate) -----------------
# Measured 2026-12-02 on the real Leviton switches, original plate on:
#   original plate 5.17 thick, bat tip 12.85 past its face -> tip 18.0 from the wall,
#   tip outer edge (ON) to tip outer edge (OFF) 26.08, bat 7.06 wide,
#   6.82 thick near the tip / 7.34 further down, upper screws 46.15 apart.
PLATE_Z = 5.2             # printed plate thickness = its front face (original: 5.17)
TOGGLE_X = 46.15 / 2      # right toggle centre from plate centre (measured)
PLATE_SCREW_DY = 60.33 / 2 # plate screws at TOGGLE_X, +/- this in Y: NEMA 2-3/8" (the 59.2 reading did not fit)
PLATE_SCREW_SLOT = 0.0    # round holes (user's choice 2026-12-02); > 0 makes slots +/- this in Y
PLATE_SCREW_HOLE_D = 4.2  # screw d 3.4: +/-0.4 mm play for switches that are not perfectly aligned
TOGGLE_TIP_Z = 5.17 + 12.85   # furthest point of the bat tip from the wall (measured)
TOGGLE_SPAN = 26.08       # tip outer edge ON -> tip outer edge OFF, along the wall (measured)
TOGGLE_W = 7.06           # bat width, across (X) (measured)
TOGGLE_T = 7.0            # bat thickness, up-down (Y): 6.82 at the tip, 7.34 lower (measured)
TOGGLE_ANGLE = 25.0       # throw each side of centre: NOT measured, assumed  # MEASURE

# --- Base plate ---------------------------------------------------------------
# --- Printed wall plate (= base of the actuator) -------------------------------
BASE_X0, BASE_X1 = 1.0, 61.8     # actuator footprint in X (cover outer faces)
BASE_Y = 55.0                    # cover spans -BASE_Y..+BASE_Y
PLATE_X = BASE_X1                # plate spans -PLATE_X..+PLATE_X (symmetric, covers both switches)
PLATE_Y = 57.5                   # plate spans -PLATE_Y..+PLATE_Y (standard 4.5" height)
# Hollow back like the original Leviton plate (measured 2026-12-02: recess 3.7, rim 3.2,
# switch straps stand 3.0 off the wall). Front face stays PLATE_Z from the wall.
STRAP_Z = 3.0                    # switch straps / ears, distance from the wall (measured gap A)
PLATE_FACE_T = 1.7               # face thickness; the recess is PLATE_Z - PLATE_FACE_T = 3.5 deep
PLATE_SKIRT_T = 3.2              # perimeter rim down to the wall (measured on the original)
PLATE_BOSS_R = 4.5               # pads around the screws, resting on the switch straps
PLATE_PAD_Z = STRAP_Z + 0.1      # pad underside (just shy of the straps: the rim seats first)
PLATE_RIB_W = 1.6                # back ribs: one between the gangs, full depth (like the original)
PLATE_HOLLOW_X = 47.0            # hollow back spans |x| < this; solid to the wall outside
                                 # (the right strip also carries the cover posts and the XIAO)
TOGGLE_OPENING = (10.6, 24.4)    # toggle opening, w x h, measured on the original plate 2026-12-02
CSK_D = 7.0                      # countersink for the oval heads, measured d 6.6
# 5 V / GND cable from the box. Entry on the wall side measured 2026-12-02: 18 mm right of
# and 25 mm below the right toggle centre. That point is under the base rail, so the hole
# is drilled at an angle and comes out on the top just beside the rail (WIRE_EXIT_X).
WIRE_HOLE = (TOGGLE_X + 18.0, -25.0, 5.0)   # x, y (wall side), diameter
WIRE_EXIT_X = 45.0                           # hole centre on the top face
BASE_TOP = PLATE_Z               # actuator parts stand on the plate face

# --- Rack & pinion (module 1, 18 teeth, 20 deg) --------------------------------
MODULE = 1.0
PINION_Z = 18
PRESSURE_ANGLE = 20.0
PITCH_R = MODULE * PINION_Z / 2        # 9.0  -> 76.4 deg per 12 mm stroke
BACKLASH = 0.10                        # removed from each tooth thickness
CENTER_GAP = 0.10                      # extra pitch-line gap for printing

# --- Servo (SG90, plastic gears) ---------------------------------------------
SERVO_SHAFT_X, SERVO_SHAFT_Y = 48.5, 0.0
SERVO_W = 11.8            # body width (X)                              # MEASURE
SERVO_L = 22.2            # body length (Y)                             # MEASURE
SERVO_H = 22.7            # bottom to top of case                       # MEASURE
SERVO_SHAFT_FROM_END = 5.9  # shaft centre to the near body end (-Y)    # MEASURE
SERVO_HOLE_SPACING = 27.8   # tab screw holes centre-to-centre          # MEASURE
SERVO_TAB_Z = 15.9        # body bottom -> underside of tabs            # MEASURE
SERVO_TAB_T = 2.5
SERVO_TAB_LEN = 32.2      # tip to tip
SERVO_BUMP_TOP = 26.7     # body bottom -> top of output-gear housing   # MEASURE
SERVO_SPLINE_TOP = 29.7   # body bottom -> top of spline                # MEASURE
SERVO_BOSS_R = 2.4       # holes sit only ~2.6 mm from the body
SERVO_SCREW_PILOT_D = 1.6 # M2 self-tapping into PLA/PETG

# --- Servo horn (stock double-arm horn, arms trimmed) -------------------------
HORN_HUB_D = 7.0          # hub OD that goes through the pinion bore    # MEASURE
HORN_ARM_W = 5.6          # arm width at the hub                        # MEASURE
HORN_ARM_T = 1.8          # arm plate thickness                         # MEASURE
HORN_ARM_SPAN = 11.6      # trim arms to this tip-to-tip length
HORN_PLATE_BOTTOM = 30.1  # servo bottom -> underside of horn arm plate (design value, see below)
# Measured 2026-12-02 on the real servo on the printed plate: arm top 31.7, arm 1.8 thick
# (underside 29.9), gear housing top 26.5. The parts are printed to the design values above;
# the real horn sits HORN_MEASURED_SHIFT lower, which build.py checks.
HORN_MEASURED_SHIFT = 29.9 - HORN_PLATE_BOTTOM
HORN_HOLE_R = 4.6         # hub centre -> innermost arm hole (measured; hole about 0.8)
HORN_SCREW_PILOT_D = 1.0  # pilot in the pinion for M1.2 self-tapping screws (drill the horn holes to 1.3)
HORN_SCREWS = False       # False: horn is glued into the recess (chosen); True: adds the two screw pilots
                          # (they leave only ~0.35 mm to the centre hole, so glue was preferred)
assert HORN_HOLE_R + 0.4 < HORN_ARM_SPAN / 2, "horn hole is cut off"

# --- Slider -------------------------------------------------------------------
STROKE = 12.0             # +/- travel: peg face 2 mm before centre -> bat 1.5 mm past centre
# DOWN needs more: sleeve test 2026-12-03, the upper peg needed +3.0 mm with the slider at 13 mm.
# Instead of a thicker peg (blocks hand use) the slider travels further down. Room is built in for
# DOWN_RESERVE extra (slider shortened at the bottom, cover slot longer at the bottom), so the real
# end point is set in firmware and can grow later without reprinting the cover.
DOWN_EXTRA = 3.0          # expected extra travel down (from the sleeve test)
DOWN_RESERVE = 5.0        # extra travel down the parts allow (slider cut + cover slot)
SLIDER_HALF_LEN = 32.0
SLIDER_X0 = 31.0          # toggle-side face of the slider body
CLR = 0.3                 # general sliding clearance
PEG_X0 = 24.0             # peg tip (overlaps the bat edge by ~2.5 mm)
PEG_HAND_CLEAR = 1.0      # slider centred: peg inner face this far beyond the bat tip's outer edge
PEG_W = 4.0               # peg thickness along Y
PEG_TOP_BELOW_TIP = 0.8   # peg top this far below the bat tip
PEG_TIP_H = 4.0           # height of the vertical contact face at the peg tip

# T-slot foot (printable 45 deg dovetail-T)
SLOT_W = 10.0             # wide channel width
SLOT_WIDE_H = 2.5         # height of the straight part of the wide channel
SLOT_NECK_W = 4.8         # opening width at the top of the slot block
SLOT_BLOCK_TOP = BASE_TOP + 7.0   # top of the slot block
SLOT_WALL = 1.6
RAIL_LEN = 93.0           # length of each rail block
STOP_OVERTRAVEL = 1.0     # hard end stop this far beyond full stroke
STOP_WALL = 2.0           # thickness of the closed rail end

# Top rail: mirror of the base T-slot, above the pinion. Separate printed part,
# slid onto the slider's top T from below (-Y), screwed to the cover ceiling.
TOP_RAIL_GAP = 1.0        # pinion top -> underside of the top rail
TOP_RAIL_ROOF = 2.0       # solid roof above the channel
TOP_RAIL_TAB_W = 8.0      # end tabs (x width) carrying the cover screws, one at each rail end

# --- Electronics --------------------------------------------------------------
# Seeed XIAO nRF52840, low-voltage side (+Y of the servo). No USB opening: the
# enclosure is sealed, flash it before fitting the cover (or over BLE DFU).
XIAO_W, XIAO_L = 17.8, 21.0  # board outline x, y                       # MEASURE
XIAO_X0, XIAO_Y0 = 41.6, 23.0
XIAO_RECESS = 1.0

# --- Cover --------------------------------------------------------------------
# The cover only encloses the servo / electronics side. The toggle, the plate
# screws and the pegs stay open. On the toggle side the cover wall stops above
# the bat; a lip on the base closes the band below it outside the toggle area.
COVER_WALL = 1.8
COVER_TOP_T = 2.0
COVER_SCREW_D = 2.4        # M2 clearance
COVER_SCREW_HEAD_D = 4.4
COVER_BOSS_R = 2.5
BAT_SIDE_CLEAR = 0.3       # bat side -> toggle-side wall (the wall never meets the bat)
LIP_CLEAR = 0.5            # slot bottom below the peg chamfer
SLOT_CLEAR = 0.5           # slot top above the pegs, slot ends beyond the peg travel
# base posts only on the +X side: the slider is fed in at +Y and the top rail at
# -Y, both along x 24..41; the toggle side of the cover is held by the top rail tabs
COVER_BOSSES = [(57.4, 50.6), (57.4, -9.5)]   # -9.5: clears the pinion tips

# --- Cover art: 4-colour flush inlay (AMS) -------------------------------------
# A light switch (ON) wired to a snowman, inlaid INLAY_D into the cover's outer face.
# Printed face-down, so the inlay is the first layers. Colours: cover ice blue,
# snowman + switch plate white, outlines/hat/cable black, carrot nose + toggle bat orange.
# All sizes in mm on the face; +Y is up on the wall. Lines >= INLAY_LINE, dots INLAY_DOT_D.
INLAY_D = 0.6              # 3 layers of 0.2
INLAY_LINE = 1.2           # 3 lines of 0.4
INLAY_DOT_D = 1.6
INLAY_SCREW_CLEAR = 1.5    # art -> cover screw-head recess, minimum
INLAY_EDGE_CLEAR = 2.5     # art -> outer edge of the face, minimum
SNOW_R = (9.0, 6.5, 4.5)   # bottom, middle, head ball radii
SNOW_OVERLAP = 1.0         # how far each ball sinks into the one below
HAT_BRIM = (12.0, 1.6)     # w, h
HAT_CROWN = (7.0, 7.0)     # w, h
ARM_REACH = (7.5, 5.0)     # arm tip beyond the middle ball (x), rise (y)
SW_PLATE = (13.0, 22.0)    # switch icon: plate w, h (frame INLAY_LINE wide)
SW_SLOT = (4.4, 9.0)       # toggle slot w, h
SW_BAT = (2.8, 3.6, 6.0)   # toggle bat: root w, tip w, length (points up = ON)
CABLE_GAP = 14.0           # switch top -> bottom of the snowman
CABLE_WIGGLE = 4.5         # sideways swing of the cable (half a sine)
# Gusset ribs at the foot of each column: (x, y, column r, top z of the column, directions)
# directions in degrees (0 = +X, 90 = +Y); only where nothing else is in the way.
RIB_T = 1.6        # rib thickness (4 lines of 0.4)
RIB_L = 4.0        # rib reach beyond the column surface
RIB_H_FRAC = 0.5   # rib height as a fraction of the column height, max RIB_H_MAX
RIB_H_MAX = 12.0


# ============================ derived =========================================
def deg(a):
    return math.radians(a)

# bat as a bar pivoting about X: fit length and pivot depth to the measured tip
_th = math.radians(TOGGLE_ANGLE)
_h = TOGGLE_T / 2
TOGGLE_LEN = (TOGGLE_SPAN / 2 - _h * math.cos(_th)) / math.sin(_th)   # pivot -> tip end face
TOGGLE_PIVOT_Z = TOGGLE_TIP_Z - TOGGLE_LEN * math.cos(_th) - _h * math.sin(_th)
TOGGLE_OUTER_Y = TOGGLE_SPAN / 2                     # tip's outer edge in an end position
BAT_TOP = TOGGLE_PIVOT_Z + TOGGLE_LEN                # tip height while it passes centre

PEG_Y0 = TOGGLE_OUTER_Y + PEG_HAND_CLEAR
PEG_Y1 = PEG_Y0 + PEG_W
PEG_Z_TOP = TOGGLE_TIP_Z - PEG_TOP_BELOW_TIP
assert STROKE - PEG_Y0 + TOGGLE_T / 2 > 0.5, "stroke too short to push the bat past centre"

PITCH_LINE_X = SERVO_SHAFT_X - PITCH_R - CENTER_GAP   # rack pitch line
RACK_ROOT_X = PITCH_LINE_X - 1.25 * MODULE
RACK_TIP_X = PITCH_LINE_X + 1.0 * MODULE
SLIDER_X1 = RACK_ROOT_X                              # back face of slider body
SLIDER_XC = (SLIDER_X0 + SLIDER_X1) / 2

SERVO_BOTTOM = BASE_TOP
SERVO_Y0 = SERVO_SHAFT_Y - SERVO_SHAFT_FROM_END
SERVO_Y1 = SERVO_Y0 + SERVO_L
SERVO_YC = (SERVO_Y0 + SERVO_Y1) / 2
SERVO_HOLES_Y = (SERVO_YC - SERVO_HOLE_SPACING / 2, SERVO_YC + SERVO_HOLE_SPACING / 2)
SERVO_X0 = SERVO_SHAFT_X - SERVO_W / 2
SERVO_X1 = SERVO_SHAFT_X + SERVO_W / 2

# Pinion stack: horn arm plate sits on the pocket floor
POCKET_FLOOR_Z = SERVO_BOTTOM + HORN_PLATE_BOTTOM
PINION_FACE = 6.0
PINION_Z0 = max(SERVO_BOTTOM + SERVO_BUMP_TOP + 0.6, POCKET_FLOOR_Z - 3.0)
PINION_Z1 = PINION_Z0 + PINION_FACE
POCKET_DEPTH = PINION_Z1 - POCKET_FLOOR_Z

RACK_Z0 = PINION_Z0 - 0.8
RACK_Z1 = PINION_Z1 + 0.4

SLIDER_FOOT_BOTTOM = BASE_TOP + CLR
SLIDER_BODY_BOTTOM = SLOT_BLOCK_TOP + CLR

# top rail = base slot block mirrored about z = MIRROR_Z
TOP_RAIL_Z0 = PINION_Z1 + TOP_RAIL_GAP              # underside of top rail
MIRROR_Z = (SLOT_BLOCK_TOP + TOP_RAIL_Z0) / 2
TOP_RAIL_CHAN_TOP = 2 * MIRROR_Z - BASE_TOP          # channel ceiling
TOP_RAIL_Z1 = TOP_RAIL_CHAN_TOP + TOP_RAIL_ROOF
SLIDER_TOP = TOP_RAIL_Z0 - CLR                       # top of slider body
assert SLIDER_TOP >= RACK_Z1

# rails: base rail closed at -Y (bottom stop), top rail closed at +Y (top stop)
STOP_Y = SLIDER_HALF_LEN + STROKE + STOP_OVERTRAVEL  # slider end hits stop here
STROKE_DOWN = STROKE + DOWN_EXTRA                    # expected down travel
STROKE_DOWN_MAX = STROKE + DOWN_RESERVE              # most the parts allow (the stop is 1 mm further)
SLIDER_Y0 = -(SLIDER_HALF_LEN - DOWN_RESERVE)        # slider bottom end (top end stays +SLIDER_HALF_LEN)
assert STOP_Y - (-SLIDER_Y0 + STROKE_DOWN_MAX) >= STOP_OVERTRAVEL - 1e-9

COVER_INNER_TOP = TOP_RAIL_Z1                        # ceiling rests on the top rail
_tab_z = SERVO_BOTTOM + SERVO_TAB_Z
COLUMN_RIBS = [   # ((x, y), column r, column top z, rib directions) -- away from servo, XIAO, cover walls
    ((SERVO_SHAFT_X, SERVO_HOLES_Y[0]), SERVO_BOSS_R, _tab_z, (0, 180, 270)),
    ((SERVO_SHAFT_X, SERVO_HOLES_Y[1]), SERVO_BOSS_R, _tab_z, (0, 180)),
    (COVER_BOSSES[1], COVER_BOSS_R, COVER_INNER_TOP, (90, 180, 270)),
    (COVER_BOSSES[0], COVER_BOSS_R, COVER_INNER_TOP, (270,)),
]
RAIL_BX0 = SLIDER_XC - SLOT_W / 2 - SLOT_WALL        # rail blocks, toggle side
RAIL_BX1 = SLIDER_XC + SLOT_W / 2 + SLOT_WALL        # rail blocks, servo side
# toggle-side wall: from just beside the bat to the rails (lower part on the plate,
# upper part on the cover); the pegs pass through one slot in it
COVER_X0 = TOGGLE_X + TOGGLE_W / 2 + BAT_SIDE_CLEAR
COVER_X1 = BASE_X1
assert RAIL_BX0 - COVER_X0 >= 1.0, "toggle-side wall too thin"
COVER_Z0 = BASE_TOP
COVER_Z1 = COVER_INNER_TOP + COVER_TOP_T
INNER_Y = BASE_Y - COVER_WALL                        # inside of the cover end walls

# cover art layout, centred on the face: switch at the bottom, snowman above it
_snow_h = 2 * sum(SNOW_R) - 2 * SNOW_OVERLAP + (HAT_BRIM[1] - SNOW_OVERLAP) + HAT_CROWN[1]
ART_H = SW_PLATE[1] + CABLE_GAP + _snow_h
ART_X = (COVER_X0 + COVER_X1) / 2
ART_Y0 = -ART_H / 2                                  # bottom of the switch icon
SW_YC = ART_Y0 + SW_PLATE[1] / 2
SNOW_Y0 = ART_Y0 + SW_PLATE[1] + CABLE_GAP           # bottom of the bottom ball
SNOW_C = []                                          # ball centres (y)
_y = SNOW_Y0
for _r in SNOW_R:
    SNOW_C.append(_y + _r)
    _y += 2 * _r - SNOW_OVERLAP
assert ART_H <= 2 * (BASE_Y - INLAY_EDGE_CLEAR), "cover art too tall for the face"
assert 2 * (SNOW_R[1] + ARM_REACH[0]) + INLAY_LINE <= COVER_X1 - COVER_X0 - 2 * INLAY_EDGE_CLEAR, \
    "snowman arms too wide for the face"
assert INLAY_D <= COVER_TOP_T - 1.0, "inlay too deep for the cover top"

# highest point of the bat over its whole throw (it passes 0 deg by hand)
# peg underside runs from the tip-face bottom down to the slider body (45 deg, or flat
# where the body bottom stops it); the slot bottom sits below it at the rail face
_run = SLIDER_X0 - PEG_X0
PEG_BODY_Z = max(PEG_Z_TOP - PEG_TIP_H - _run, SLIDER_BODY_BOTTOM)
def peg_underside(x):
    z0 = PEG_Z_TOP - PEG_TIP_H
    return z0 + (x - PEG_X0) / _run * (PEG_BODY_Z - z0)
LIP_TOP = peg_underside(RAIL_BX0) - LIP_CLEAR                       # slot bottom (plate part below)
SLOT_TOP = PEG_Z_TOP + SLOT_CLEAR                                   # slot top (cover part above)
SLOT_Y = PEG_Y1 + STROKE + SLOT_CLEAR                               # slot spans -SLOT_Y_DOWN..SLOT_Y
SLOT_Y_DOWN = PEG_Y1 + STROKE_DOWN_MAX + SLOT_CLEAR                  # lower end, room for DOWN_RESERVE

TOP_RAIL_Y0 = STOP_Y + STOP_WALL - RAIL_LEN
TOP_RAIL_Y1 = STOP_Y + STOP_WALL
TOP_RAIL_SCREWS = [(SLIDER_XC, INNER_Y - 3.0), (SLIDER_XC, -(INNER_Y - 3.0))]

XIAO_POCKET = (XIAO_X0, XIAO_X0 + XIAO_W + 0.3, XIAO_Y0, XIAO_Y0 + XIAO_L + 0.3)

assert XIAO_POCKET[1] <= COVER_X1 - COVER_WALL, "XIAO does not fit: widen BASE_X1"
assert XIAO_X0 >= RAIL_BX1 + 0.3

ROTATION_NEEDED = math.degrees(2 * STROKE / PITCH_R)
