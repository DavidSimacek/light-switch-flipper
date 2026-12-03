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
PLATE_SCREW_DY = 60.3 / 2 # plate screws at TOGGLE_X, +/- this in Y  (US std; measured 59.2)
PLATE_SCREW_SLOT = 1.0    # screw holes are slots +/- this in Y, to fit 59.2..60.3
PLATE_SCREW_HOLE_D = 3.8  # clearance for #6-32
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
PLATE_FACE_T = PLATE_Z           # solid plate, flat back: prints on its back with no supports
                                 # (a value < PLATE_Z gives a hollow back, which needs supports)
PLATE_SKIRT_T = 2.0              # perimeter wall down to the wall surface
PLATE_BOSS_R = 4.5               # bosses around the screws, resting on the switch straps
TOGGLE_OPENING = (10.4, 24.6)    # standard toggle opening, w x h, around each toggle  # MEASURE
CSK_D = 7.4                      # countersink for #6-32 oval-head plate screws
WIRE_HOLE = (44.0, -18.0, 5.0)   # x, y, diameter: 5 V / GND cable from the box  # MEASURE (inside the box)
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
HORN_PLATE_BOTTOM = 30.1  # servo bottom -> underside of horn arm plate # MEASURE (horn pushed fully on)

# --- Slider -------------------------------------------------------------------
STROKE = 12.0             # +/- travel: peg face 2 mm before centre -> bat 1.5 mm past centre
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
CAP_D, CAP_L = 8.0, 12.0     # 470 uF / 10 V electrolytic, lying along X  # MEASURE
CAP_X0, CAP_YC = 42.0, 48.6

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

COVER_INNER_TOP = TOP_RAIL_Z1                        # ceiling rests on the top rail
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
SLOT_Y = PEG_Y1 + STROKE + SLOT_CLEAR                               # slot spans -SLOT_Y..SLOT_Y

TOP_RAIL_Y0 = STOP_Y + STOP_WALL - RAIL_LEN
TOP_RAIL_Y1 = STOP_Y + STOP_WALL
TOP_RAIL_SCREWS = [(SLIDER_XC, INNER_Y - 3.0), (SLIDER_XC, -(INNER_Y - 3.0))]

XIAO_POCKET = (XIAO_X0, XIAO_X0 + XIAO_W + 0.3, XIAO_Y0, XIAO_Y0 + XIAO_L + 0.3)

assert XIAO_POCKET[1] <= COVER_X1 - COVER_WALL, "XIAO does not fit: widen BASE_X1"
assert XIAO_X0 >= RAIL_BX1 + 0.3

ROTATION_NEEDED = math.degrees(2 * STROKE / PITCH_R)
