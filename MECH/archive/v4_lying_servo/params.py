"""
Design parameters for the right-toggle servo actuator (all mm).

Coordinate system (same as the concept viewer):
  X  across the wall, +X = away from the left switch (toggle at X=TOGGLE_X)
  Y  along the wall, vertical; the toggle bat throws in +/-Y
  Z  out of the wall; Z=0 is the wall, Z=PLATE_Z is the front of the wall plate

Layout (v4): the SG90 lies on its side with its shaft pointing at the slider
(-X). The pinion sits above the slider and drives a rack on the slider's TOP
face, so the gear's separating force pushes the slider down onto the base.
The slider is a low flat bar in a simple guide; there is no top rail.

Values marked  # MEASURE  depend on your hardware - check them with calipers
before printing; everything else is derived from them.
"""
import math

# --- Existing switch / wall plate (US two-gang toggle plate) -----------------
PLATE_Z = 6.0             # front face of wall plate                   # MEASURE
TOGGLE_X = 23.0           # right toggle centre from plate centre      # MEASURE
PLATE_SCREW_DY = 60.3 / 2 # plate screws at TOGGLE_X, +/- this in Y  (US std)
PLATE_SCREW_HOLE_D = 3.8  # clearance for #6-32
TOGGLE_LEN = 22.0         # bat length from pivot (pivot assumed at PLATE_Z)  # MEASURE
TOGGLE_W = 7.0            # bat thickness (square approx.)             # MEASURE
TOGGLE_ANGLE = 20.0       # throw each side of centre, degrees          # MEASURE

# --- Base plate ---------------------------------------------------------------
BASE_T = 2.5
BASE_X0, BASE_X1 = 1.0, 67.7          # +X end: lying servo + cover wall
BASE_Y = 55.0                          # base spans -BASE_Y..+BASE_Y
TOGGLE_CUT = (16.0, 28.0, -16.0, 16.0) # x0, x1, y0, y1 opening around the toggle
BASE_TOP = PLATE_Z + BASE_T            # 8.5

# --- Rack & pinion (module 1, 18 teeth, 20 deg) --------------------------------
MODULE = 1.0
PINION_Z = 18
PRESSURE_ANGLE = 20.0
PITCH_R = MODULE * PINION_Z / 2        # 9.0  -> 76.4 deg per 12 mm stroke
BACKLASH = 0.10                        # removed from each tooth thickness
CENTER_GAP = 0.10                      # extra pitch-line gap for printing
PINION_FACE = 6.0

# --- Slider: flat bar, rack on top, pegs as upright fingers --------------------
STROKE = 12.0             # +/- travel from centre
SLIDER_HALF_LEN = 32.0
SLIDER_X0 = 28.3          # toggle-side face (bat edge is at 26.5)
SLIDER_T = 4.0            # bar thickness below the rack teeth
SLIDER_CHAMFER = 1.5      # 45 deg chamfer on the servo-side top edge, runs under the guide lip
CLR = 0.3                 # general sliding clearance
PEG_COL_W = 3.5           # finger thickness in X
PEG_X0 = 24.0             # peg tip (overlaps the bat edge by ~2.5 mm)
PEG_Y0, PEG_Y1 = 13.5, 17.5   # peg inner/outer faces (both sides, mirrored)
PEG_Z_TOP = 27.0
PEG_TIP_H = 4.0           # vertical flat at the peg tip, then 45 deg chamfer down
STOP_OVERTRAVEL = 1.0     # hard end stop this far beyond full stroke
STOP_WALL = 2.0           # thickness of the end stop blocks
GUIDE_W = 2.2             # servo-side guide wall (carries the hold-down lip)

# --- Servo (SG90, plastic gears), lying on its side, shaft towards -X ----------
SERVO_SHAFT_Y = 0.0
SERVO_W = 11.8            # body width (lies along Z)                   # MEASURE
SERVO_L = 22.2            # body length (Y)                             # MEASURE
SERVO_H = 22.7            # bottom to top of case (lies along X)        # MEASURE
SERVO_SHAFT_FROM_END = 5.9  # shaft centre to the near body end (-Y)    # MEASURE
SERVO_HOLE_SPACING = 27.8   # tab screw holes centre-to-centre          # MEASURE
SERVO_TAB_Z = 15.9        # body bottom -> underside of tabs            # MEASURE
SERVO_TAB_T = 2.5
SERVO_TAB_LEN = 32.2      # tip to tip
SERVO_BUMP_TOP = 26.7     # body bottom -> top of output-gear housing   # MEASURE
SERVO_SPLINE_TOP = 29.7   # body bottom -> top of spline                # MEASURE
SERVO_POST_T = 2.8        # posts the tabs screw onto (screws go in along -X)
SERVO_SCREW_PILOT_D = 1.6 # M2 self-tapping into PLA/PETG

# --- Servo horn (stock double-arm horn, arms trimmed) -------------------------
HORN_HUB_D = 7.0          # hub OD that goes through the pinion bore    # MEASURE
HORN_ARM_W = 5.6          # arm width at the hub                        # MEASURE
HORN_ARM_T = 1.8          # arm plate thickness                         # MEASURE
HORN_ARM_SPAN = 11.6      # trim arms to this tip-to-tip length
HORN_PLATE_BOTTOM = 30.1  # servo bottom -> servo-side face of horn arm plate # MEASURE (horn pushed fully on)

# --- Electronics --------------------------------------------------------------
# Seeed XIAO nRF52840. No USB opening: flash it before fitting the cover (or BLE DFU).
XIAO_W, XIAO_L = 17.8, 21.0  # board outline x, y                       # MEASURE
XIAO_X0, XIAO_Y0 = 44.0, 23.0
XIAO_RECESS = 1.0
CAP_D, CAP_L = 8.0, 12.0     # 470 uF / 10 V electrolytic, lying along X  # MEASURE
CAP_X0, CAP_YC = 44.0, 48.6

# HLK-PM01 230 V -> 5 V module at -Y, beside the guide. Lies flat, pins up,
# AC pins at the -Y end (far from the servo and XIAO), DC pins at the +Y end.
HLK_L, HLK_W, HLK_H = 34.0, 20.0, 15.0                                   # MEASURE
# Mains cable entry through base AND wall plate. It MUST land inside the
# electrical box, beside the switch body - check with the plate off.  # MEASURE
MAINS_ENTRY = (44.0, 50.0, -18.4, -13.9)       # x0, x1, y0, y1 slot

# --- Cover --------------------------------------------------------------------
# The cover only encloses the servo / electronics side. The toggle, the plate
# screws and the pegs stay open. On the toggle side the cover wall stops above
# the bat where the pegs move, and sits on the base's toggle-side guide wall
# beyond the peg travel.
COVER_WALL = 1.8
COVER_TOP_T = 2.0
COVER_SCREW_D = 2.4        # M2 clearance
COVER_SCREW_HEAD_D = 4.4
COVER_BOSS_R = 2.5
COVER_TOP_CLEAR = 0.8      # pinion tip -> cover ceiling
BAT_CLEAR = 0.5            # cover wall bottom above the bat's highest point
LIP_CLEAR = 0.5            # toggle-side guide wall top below the peg chamfer
LIP_Y0 = 16.5              # toggle-side guide wall only outside the toggle opening


# ============================ derived =========================================
def deg(a):
    return math.radians(a)

# slider / rack (rack root = slider top)
SLIDER_ZB = BASE_TOP
SLIDER_ZT = BASE_TOP + SLIDER_T
PEG_COL_X1 = SLIDER_X0 + PEG_COL_W
PINION_X0 = PEG_COL_X1 + CLR               # toggle-side (horn) face of the pinion
PINION_X1 = PINION_X0 + PINION_FACE        # servo-side face
RACK_X0, RACK_X1 = PEG_COL_X1, PINION_X1
SLIDER_X1 = RACK_X1 + SLIDER_CHAMFER
SLIDER_XC = (SLIDER_X0 + SLIDER_X1) / 2
PITCH_LINE_Z = SLIDER_ZT + 1.25 * MODULE
RACK_TIP_Z = PITCH_LINE_Z + MODULE
SHAFT_Z = PITCH_LINE_Z + CENTER_GAP + PITCH_R
PINION_TOP = SHAFT_Z + PITCH_R + MODULE

# servo, lying: case from the gear face (SERVO_X0) to its bottom (SERVO_X1)
BUMP_H = SERVO_BUMP_TOP - SERVO_H
SERVO_X0 = PINION_X1 + 0.6 + BUMP_H
SERVO_X1 = SERVO_X0 + SERVO_H
SERVO_Z0, SERVO_Z1 = SHAFT_Z - SERVO_W / 2, SHAFT_Z + SERVO_W / 2
SERVO_Y0 = SERVO_SHAFT_Y - SERVO_SHAFT_FROM_END
SERVO_Y1 = SERVO_Y0 + SERVO_L
SERVO_YC = (SERVO_Y0 + SERVO_Y1) / 2
SERVO_HOLES_Y = (SERVO_YC - SERVO_HOLE_SPACING / 2, SERVO_YC + SERVO_HOLE_SPACING / 2)
SERVO_TAB_X0 = SERVO_X1 - SERVO_TAB_Z - SERVO_TAB_T   # gear-side face of the tabs
SERVO_TAB_X1 = SERVO_X1 - SERVO_TAB_Z
HORN_PLATE_X = SERVO_X1 - HORN_PLATE_BOTTOM           # servo-side face of the horn arm plate
POCKET_DEPTH = HORN_PLATE_X - PINION_X0
assert POCKET_DEPTH >= HORN_ARM_T + 0.5, "horn arm plate does not fit the pinion pocket"

# end stops and guides
STOP_Y = SLIDER_HALF_LEN + STROKE + STOP_OVERTRAVEL  # slider end hits stop here
RAIL_Y = STOP_Y + STOP_WALL
GUIDE_X0 = SLIDER_X1 + CLR
GUIDE_X1 = GUIDE_X0 + GUIDE_W

# cover
COVER_INNER_TOP = PINION_TOP + COVER_TOP_CLEAR
COVER_X0, COVER_X1 = SLIDER_X0 - CLR - 2.4, BASE_X1   # toggle-side guide wall is 2.4 thick
COVER_Z0 = BASE_TOP
COVER_Z1 = COVER_INNER_TOP + COVER_TOP_T
INNER_Y = BASE_Y - COVER_WALL
assert SERVO_X1 + 0.4 <= COVER_X1 - COVER_WALL, "servo does not fit: widen BASE_X1"

BAT_TOP = PLATE_Z + TOGGLE_LEN                       # highest point over the whole throw
COVER_SIDE_Z0 = BAT_TOP + BAT_CLEAR
LIP_TOP = PEG_Z_TOP - PEG_TIP_H - (SLIDER_X0 - CLR - PEG_X0) - LIP_CLEAR
PEG_ZONE_Y = PEG_Y1 + STROKE + 1.0                   # pegs never pass beyond this |y|

_bx = COVER_X1 - COVER_WALL - COVER_BOSS_R - 0.1
COVER_BOSSES = [(SLIDER_XC - 2.4, INNER_Y - 2.6), (SLIDER_XC - 2.4, -(INNER_Y - 2.6)),
                (_bx, INNER_Y - 2.6), (_bx, -13.5)]

XIAO_POCKET = (XIAO_X0, XIAO_X0 + XIAO_W + 0.3, XIAO_Y0, XIAO_Y0 + XIAO_L + 0.3)

HLK_X0 = GUIDE_X1 + 0.3
HLK_Y0 = -INNER_Y + 0.2
assert HLK_X0 + HLK_W + 0.3 <= COVER_X1 - COVER_WALL, "HLK-PM01 does not fit: widen BASE_X1"
assert MAINS_ENTRY[2] >= HLK_Y0 + HLK_L, "cable slot under the HLK-PM01"

ROTATION_NEEDED = math.degrees(2 * STROKE / PITCH_R)
