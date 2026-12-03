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
BASE_X0, BASE_X1 = 1.0, 61.8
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

# --- Servo (MG90S) -----------------------------------------------------------
SERVO_SHAFT_X, SERVO_SHAFT_Y = 48.5, 0.0
SERVO_W = 12.2            # body width (X)                              # MEASURE
SERVO_L = 22.8            # body length (Y)                             # MEASURE
SERVO_H = 22.5            # bottom to top of case                       # MEASURE
SERVO_SHAFT_FROM_END = 5.6  # shaft centre to the near body end (-Y)    # MEASURE
SERVO_HOLE_SPACING = 28.0   # tab screw holes centre-to-centre          # MEASURE
SERVO_TAB_Z = 15.9        # body bottom -> underside of tabs            # MEASURE
SERVO_TAB_T = 2.5
SERVO_TAB_LEN = 32.2      # tip to tip
SERVO_BUMP_TOP = 25.6     # body bottom -> top of output-gear housing   # MEASURE
SERVO_SPLINE_TOP = 28.6   # body bottom -> top of spline                # MEASURE
SERVO_BOSS_R = 2.4       # holes sit only ~2.6 mm from the body
SERVO_SCREW_PILOT_D = 1.6 # M2 self-tapping into PLA/PETG

# --- Servo horn (stock double-arm horn, arms trimmed) -------------------------
HORN_HUB_D = 7.0          # hub OD that goes through the pinion bore    # MEASURE
HORN_ARM_W = 5.6          # arm width at the hub                        # MEASURE
HORN_ARM_T = 1.8          # arm plate thickness                         # MEASURE
HORN_ARM_SPAN = 11.6      # trim arms to this tip-to-tip length
HORN_PLATE_BOTTOM = 29.0  # servo bottom -> underside of horn arm plate # MEASURE (horn pushed fully on)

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
TOP_RAIL_EARS = [(43.6, 31.0), (43.6, -31.0)]   # M2 screw ears (x, y), servo side
TOP_RAIL_EAR = (4.8, 6.0)                        # ear size x, y

# --- Electronics --------------------------------------------------------------
ESP_W, ESP_L = 18.0, 22.52   # ESP32-C3 SuperMini                       # MEASURE
ESP_RECESS = 1.0
USB_PLUG_W, USB_PLUG_H = 12.5, 7.0   # USB-C plug over-mould clearance

# --- Cover --------------------------------------------------------------------
COVER_WALL = 1.8
COVER_TOP_T = 2.0
WINDOW = (13.0, 28.0, -24.0, 24.0)   # finger window over the toggle
COVER_SCREW_D = 2.4        # M2 clearance
COVER_SCREW_HEAD_D = 4.4
COVER_BOSS_R = 2.5
# (24.5,-50.5) instead of x=36: keeps the top rail's slide-in path free
COVER_BOSSES = [(5.5, 50.5), (5.5, -50.5), (57.3, 50.5), (24.5, -50.5)]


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
COVER_X0, COVER_X1 = BASE_X0, BASE_X1
COVER_Z0 = BASE_TOP
COVER_Z1 = COVER_INNER_TOP + COVER_TOP_T

ESP_X0 = SLIDER_XC + SLOT_W / 2 + SLOT_WALL + 0.4
ESP_Y0 = -BASE_Y + COVER_WALL + 0.5          # USB end, close to the cover wall
ESP_POCKET = (ESP_X0, ESP_X0 + ESP_W + 0.3, ESP_Y0, ESP_Y0 + ESP_L + 0.3)

ROTATION_NEEDED = math.degrees(2 * STROKE / PITCH_R)
