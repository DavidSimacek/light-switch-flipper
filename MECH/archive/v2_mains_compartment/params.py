"""
Design parameters for the right-toggle servo actuator (all mm).

Coordinate system (same as the concept viewer):
  X  across the wall, +X = away from the left switch (toggle at X=TOGGLE_X)
  Y  along the wall, vertical; the toggle bat throws in +/-Y
  Z  out of the wall; Z=0 is the wall, Z=PLATE_Z is the front of the wall plate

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
BASE_X0, BASE_X1 = 1.0, 66.0     # +X widened so the HLK-PM01 fits beside the slider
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
STROKE = 12.0             # +/- travel from centre
SLIDER_HALF_LEN = 32.0
SLIDER_X0 = 31.0          # toggle-side face of the slider body
CLR = 0.3                 # general sliding clearance
PEG_X0 = 24.0             # peg tip (overlaps the bat edge by ~2.5 mm)
PEG_Y0, PEG_Y1 = 13.5, 17.5   # peg inner/outer faces (both sides, mirrored)
PEG_Z_TOP = 27.0
PEG_TIP_H = 4.0           # vertical flat at the peg tip, then 45 deg chamfer down

# T-slot foot (printable 45 deg dovetail-T)
SLOT_W = 10.0             # wide channel width
SLOT_WIDE_H = 2.5         # height of the straight part of the wide channel
SLOT_NECK_W = 4.8         # opening width at the top of the slot block
SLOT_BLOCK_TOP = 15.5     # top of the slot block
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
XIAO_X0, XIAO_Y0 = 44.0, 23.0
XIAO_RECESS = 1.0
CAP_D, CAP_L = 8.0, 12.0     # 470 uF / 10 V electrolytic, lying along X  # MEASURE
CAP_X0, CAP_YC = 45.0, 48.6

# HLK-PM01 230 V -> 5 V module, in its own closed MAINS COMPARTMENT at -Y.
# Lies flat, pins up. AC pins at the -Y end, DC pins at the +Y end (towards the
# partition, so the 5 V leads leave straight through it).
HLK_L, HLK_W, HLK_H = 34.0, 20.0, 15.0                                   # MEASURE
MAINS_WALL = 2.0            # compartment walls (partition and toggle-side wall)
MAINS_WALL_X0 = 41.5        # toggle-side wall of the compartment, clear of the rails
MAINS_PARTITION_Y1 = -11.4  # servo side face of the partition (servo boss ends at -11.1)
# Mains cable entry through base AND wall plate. It MUST land inside the
# electrical box, beside the switch body - check with the plate off.  # MEASURE
MAINS_ENTRY = (44.0, 50.0, -18.4, -13.9)       # x0, x1, y0, y1 slot
DC_EXIT = (60.0, 20.0, 3.0)                    # x, z, diameter of the 5 V lead hole in the partition
TONGUE_W, TONGUE_H = 1.0, 1.0                  # compartment wall tops key into cover grooves
GROOVE_W, GROOVE_D = 1.6, 1.3

# --- Cover --------------------------------------------------------------------
# The cover only encloses the servo / electronics side. The toggle, the plate
# screws and the pegs stay open. On the toggle side the cover wall stops above
# the bat; a lip on the base closes the band below it outside the toggle area.
COVER_WALL = 1.8
COVER_TOP_T = 2.4
COVER_SCREW_D = 2.4        # M2 clearance
COVER_SCREW_HEAD_D = 4.4
COVER_BOSS_R = 2.5
BAT_CLEAR = 0.5            # cover wall bottom above the bat's highest point
LIP_CLEAR = 0.5            # lip top below the peg chamfer
LIP_Y0 = 16.5              # lip only outside the toggle opening (|y| >= this)
# base posts only on the +X side: the slider is fed in at +Y and the top rail at
# -Y, both along x 24..41; the toggle side of the cover is held by the top rail tabs
COVER_BOSSES = [(61.6, 50.6), (61.6, -8.0)]


# ============================ derived =========================================
def deg(a):
    return math.radians(a)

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
COVER_X0, COVER_X1 = RAIL_BX0 - COVER_WALL, BASE_X1  # toggle-side wall sits against the rails
COVER_Z0 = BASE_TOP
COVER_Z1 = COVER_INNER_TOP + COVER_TOP_T
INNER_Y = BASE_Y - COVER_WALL                        # inside of the cover end walls

# highest point of the bat over its whole throw (it passes 0 deg by hand)
BAT_TOP = PLATE_Z + TOGGLE_LEN
COVER_SIDE_Z0 = BAT_TOP + BAT_CLEAR                  # bottom of the cover's toggle-side wall
# peg chamfer runs 45 deg from (PEG_X0, PEG_Z_TOP-PEG_TIP_H) down towards the slider
LIP_TOP = PEG_Z_TOP - PEG_TIP_H - (RAIL_BX0 - PEG_X0) - LIP_CLEAR

TOP_RAIL_Y0 = STOP_Y + STOP_WALL - RAIL_LEN
TOP_RAIL_Y1 = STOP_Y + STOP_WALL
TOP_RAIL_SCREWS = [(SLIDER_XC, INNER_Y - 3.0), (SLIDER_XC, -(INNER_Y - 3.0))]

XIAO_POCKET = (XIAO_X0, XIAO_X0 + XIAO_W + 0.3, XIAO_Y0, XIAO_Y0 + XIAO_L + 0.3)

MAINS_X0, MAINS_X1 = MAINS_WALL_X0 + MAINS_WALL, COVER_X1 - COVER_WALL   # compartment inside
MAINS_Y0, MAINS_Y1 = -INNER_Y, MAINS_PARTITION_Y1 - MAINS_WALL
HLK_X0 = MAINS_X0 + 0.3
HLK_Y0 = MAINS_Y0 + 0.2
HLK_STOP_Y = HLK_Y0 + HLK_L + 0.4                    # rib at the +Y end of the module
assert HLK_X0 + HLK_W + 0.3 <= MAINS_X1, "HLK-PM01 does not fit: widen BASE_X1"
assert MAINS_ENTRY[2] >= HLK_Y0 + HLK_L and MAINS_ENTRY[3] <= MAINS_Y1 - 0.3
assert MAINS_ENTRY[0] >= MAINS_X0 + 0.3
assert COVER_TOP_T > GROOVE_D + 0.8

ROTATION_NEEDED = math.degrees(2 * STROKE / PITCH_R)
