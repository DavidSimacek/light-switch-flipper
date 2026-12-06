# MECH – servo actuator for the right toggle

Parametric FreeCAD (Python, headless) model of the rack-and-pinion actuator that
drives the right toggle of a two-gang US switch. The base **is the wall plate**:
a printed plate replaces the original one, covers both switches and carries the
actuator. The slider runs in a **T-rail at both ends**: one on the plate and one
above the pinion. Each rail also has a hard end stop.

It is driven by a Seeed XIAO nRF52840 and an SG90 servo. Power comes from an
HLK-PM01 (100–240 VAC → 5 V) **inside the electrical box**; only 5 V and GND come
through the plate into the actuator, so there is no mains voltage in the printed
box. The cover encloses only the servo / electronics side. The toggle and the pegs
stay open, so the switch can still be used by hand.

```
build.cmd          regenerate everything (FreeCAD 1.0 freecadcmd)
params.py          ALL dimensions – edit here, then rebuild
parts.py           part geometry
build.py           assembly, interference/function checks, export
render.py          verification images
out/stl/           print-ready STLs, already in print orientation
out/3mf/           the same parts as 3MF (mm), one object per file
out/step/          per-part STEP + assembly.step
out/assembly.FCStd open in FreeCAD to inspect
out/img/           section_y0.png, plan_sections.png, iso_*.png
viewer.cmd         regenerate out/viewer.html (viewer.py + viewer_template.html)
out/viewer.html    interactive 3D assembly (three.js): open it in a browser
```

**3D viewer:** `out/viewer.html` is one self-contained file: the parts are tessellated from
the FreeCAD model and embedded, and only three.js comes from a CDN (needs internet). It shows
the result of the build checks, animates a flip (the slider drives the pinion, the bat follows the
pegs and snaps over centre), and has cover opacity, explode, a Y section cut and per-part
visibility. Click a bat to flip it by hand. A URL hash sets the start state, e.g.
`viewer.html#view=iso2&cover=0.3&explode=0.6&s=12&on=1`. It is not rebuilt by `build.cmd`:
run `viewer.cmd` after changing the model.

## Mechanism

* SG90 servo, shaft out of the wall. An 18 T module-1 pinion (r = 9 mm) drives
  the rack on the slider. ±12 mm stroke = 153° of the servo's 180°.
* The slider has a **T-foot at both ends**. Each runs in a 45° dovetail-T channel, which
  prints without supports. The slider is taller than the pinion, so the **top rail** (a separate part)
  sits above the pinion and the rack sits between the two rails. This holds the
  slider against the rack's separating force and against tilting.
* **End stops** are at ±13 mm, 1 mm past the ±12 mm stroke. The base rail is closed at
  the bottom (−Y) and the top rail at the top (+Y). Each rail is open at its other end
  so the slider can be slid in.
* Two pegs straddle the bat near its tip, 13.2–17.2 mm from the wall (the measured tip is
  18.0 mm from the wall). With the slider centred they sit 1 mm beyond the tip's outermost
  position. At full stroke a peg pushes the bat's centre 1.5 mm past the middle.
  The real switch needed more for DOWN: a sleeve test (`test_sleeves.py`) showed +3.0 mm.
  The pegs stay as they are (hand operation stays free); the slider travels further down
  instead: 15 mm expected (`DOWN_EXTRA`), and the parts leave room for up to 17 mm
  (`DOWN_RESERVE`): the slider is 5 mm shorter at the bottom and the cover's peg slot is
  5 mm longer at the bottom. The real end point is set in firmware. UP stays at 12 mm.
  After each switch the servo returns to centre.
* The bat model is fitted to the measurements (tip height 18.0, tip travel 26.08 outer to
  outer). The throw angle was not measured: 25° is assumed, and the design was checked to
  still catch the bat and leave hand clearance anywhere from 20° to 30°.

`build.cmd` checks these on every rebuild. It finds no collisions at −12, 0 and +12 mm,
leaves the toggle free in both positions with the slider centred,
and confirms that a peg engages the bat at each stroke end. It also checks that the slider
moves freely up to ±12.95 mm and is blocked by ±13.5 mm (both end stops).

## Enclosure and power

* **Toggle side:** the bat stays outside the box. The box's toggle-side wall stands
  0.3 mm beside the bat (lower part on the plate, upper part on the cover), so the bat
  can be flipped by hand. The pegs reach the bat through one slot, 61 × 5.4 mm, closed at
  both ends (`SLOT_Y`, `LIP_TOP`, `SLOT_TOP`). Behind it are only the slider, the rack
  and the pinion, all at 5 V. See `out/img/slot_wall.png`.
* **Printed plate:** 5.2 mm deep like the original (5.17): 1.7 mm face, 3.2 mm rim to the wall, hollow back 3.5 mm deep over the switch straps (they stand 3.0 off the wall), a middle rib and screw pads; solid to the wall outside |x| 47. 123.6 × 115 mm.
  It has toggle openings (10.6 × 24.4, measured) for both switches, four round countersunk holes (Ø4.2, head Ø7.0) for the
  plate screws (Ø3.4, head Ø6.6) at the NEMA spacing 60.33 (2-3/8"); the measured 59.2 did not fit the test plate,
  and an angled Ø5 hole for the 5 V cable (`WIRE_HOLE`) under the actuator cover. That hole
  must land inside the electrical box.
* **HLK-PM01 in the electrical box (not modelled):**
  * The box needs a **neutral**. Take L from the *line* side of the switch, not the load side.
  * Put a **fuse** in L (e.g. TR5 or a pigtail fuse, 0.5–1 A slow-blow). A 7D471K
    varistor across L–N is recommended.
  * The module is potted, but its pins and joints are not: heatshrink every joint and
    put the module in a sleeve or small case so it cannot touch the switch terminals.
  * Check the box has room next to the switch. It is not a code-approved installation.
* The XIAO has no USB opening: flash it before assembly, or use BLE DFU.
* **Power budget:** the HLK-PM01 delivers 3 W (600 mA). An SG90 can draw about 650 mA at stall,
  more than the supply gives. There is no buffer capacitor, so never let it stall: stay inside
  ±12 mm (don't drive into the end stops) and stop sending pulses after each move.

## Measure before printing

Everything marked `# MEASURE` in `params.py`, most importantly:

| what | param | default |
|---|---|---|
| printed plate thickness | `PLATE_Z` | 5.2 (measured original 5.17) |
| bat tip from the wall, tip travel outer to outer | `TOGGLE_TIP_Z`, `TOGGLE_SPAN` | 18.0, 26.08 (measured) |
| bat width / thickness (the box wall stands 0.3 mm beside it) | `TOGGLE_W`, `TOGGLE_T` | 7.06 / 7.0 (measured) |
| throw angle each way | `TOGGLE_ANGLE` | 25° (**assumed**; 20–30° checked) |
| toggle opening (w × h), plate screw spacing | `TOGGLE_OPENING`, `PLATE_SCREW_DY` | 10.6 × 24.4, 60.33 (round Ø4.2 holes) |
| 5 V cable hole (inside the box!) | `WIRE_HOLE` | entry (wall side) 18 mm right of, 25 mm below the right toggle centre (measured); Ø5, angled 37° so it exits on top beside the rail (`WIRE_EXIT_X`) |
| SG90 body, gear housing top, spline top | `SERVO_W/L/H`, `SERVO_BUMP_TOP`, `SERVO_SPLINE_TOP` | 11.8 × 22.2 × 22.7, 26.7, 29.7 |
| servo tab underside height | `SERVO_TAB_Z` | 15.9 |
| servo hole spacing, shaft offset | `SERVO_HOLE_SPACING`, `SERVO_SHAFT_FROM_END` | 27.8 / 5.9 |
| horn hub Ø, arm width/thickness, arm-plate height with horn pushed on | `HORN_*` | 7.0 / 5.6 / 1.8 / 30.1 |
| XIAO nRF52840 outline | `XIAO_W`, `XIAO_L` | 17.8 × 21 |

The pinion's height is set by the horn: the horn's arm plate rests on the pocket floor. If
`HORN_PLATE_BOTTOM` is wrong, the pinion sits higher or lower. The rack is 1.2 mm taller
than the pinion to absorb this.

## Print

| part | orientation (as exported) | notes |
|---|---|---|
| base.stl | wall side (rim) down | **supports on, "on build plate only"** for the two hollows in the back; the plate + rail + posts, with gusset ribs at the foot of every post (`COLUMN_RIBS`); 0.2 mm layers, 3 walls, 15–20 % infill |
| slider.stl | upright, on the bottom T-foot | rack teeth form in-plane; the two pegs are nearly flat underneath: **support under the pegs only** (support blocker elsewhere) |
| top_rail.stl | roof down | channel opens upward like the base rail; end tabs carry cover screws; the T-channel runs through the −Y tab so the slider can slide in (fixed 2026-12-02, the v7 print had it blocked) |
| pinion.stl | flat, pocket up | 0.12–0.16 mm layers, 100 % infill |
| cover.stl | face down | open on the toggle side; has 0.6 mm pockets in the face for the cover art (below) |
| cover_4color.3mf | face down | **4-colour cover (AMS):** cover + 3 inlays, already in place. Load as *one object with multiple parts*, then assign filaments in object order (the 3MF carries no names): 1 cover ice blue, 2 white, 3 black, 4 orange. The same parts are in `stl/cover_inlay_*.stl`, placed to match `cover.stl` |
| test_plate.stl | wall side (rim) down | the plate alone (no actuator) to test the fit; same supports as the base |

PETG or ASA. Test the slider in the slot first: it should slide freely
without rocking. If it binds, raise `CLR` by 0.05 mm.

**Cover art:** a light switch (ON) wired to a snowman, inlaid flush in the cover face
(`make_cover_art`, sizes under *Cover art* in `params.py`; preview in `out/img/cover_art.png`).
The inlay is the first 3 layers of the face-down print, so the colour changes stay in those layers.
Lines ≥ 1.2 mm and dots Ø 1.6 mm, for a 0.4 nozzle. `build` checks that the inlays exactly fill the
pockets, don't overlap each other, and keep clear of the screw heads and the face edges.

## BOM

* SG90 servo (plastic gear) + its double-arm horn and horn screw
* Gel superglue (CA) to bond the horn into the pinion
* Seeed XIAO nRF52840 (Nordic nRF52840 SoC)
* HLK-PM01 (100–240 VAC → 5 V, 3 W), installed in the electrical box
* Fuse 0.5–1 A slow-blow (TR5 or pigtail) in L; optional 7D471K varistor across L–N
* Mains-rated wire, heatshrink; 2-core cable for 5 V / GND
* 4× original plate screws (oval head, Ø3.4, head Ø6.6)
* 2× M2×8 self-tapping (servo tabs), 2× M2×6 (cover → posts), 2× M2×8 (cover → top rail tabs)

## Assembly

Do steps 2–3 with the **breaker off**.

1. Slide the slider's bottom T into the plate's rail from the top end (+Y), then centre it.
2. **Breaker off.** Remove the original wall plate. Install the HLK-PM01 in the box:
   fuse in L (line side of the switch), L and N to the AC pins, heatshrink every joint.
   Run a 2-core 5 V / GND cable from its DC pins out of the box.
3. Pass the 5 V cable through the plate's cable hole. Fit the printed plate over both
   toggles so the right bat comes up between the pegs, then fit the four plate screws.
4. Wire 5 V / GND to the servo and the XIAO 5V pin.
5. Screw the servo to the bosses (2× M2×8), shaft out.
6. Trim the horn arms to 11.6 mm tip-to-tip. Push the horn into the pinion from the
   pinion's **top** (recess side): the hub goes down through the bore, the arms sit in
   the recess. The pinion cannot go on after the horn, because the arms block it.
   Glue the horn into the recess with a few small drops of gel superglue (CA) on the
   recess floor near the arm ends. Keep glue out of the centre hole and off the hub,
   so it cannot reach the servo's spline.
7. Send 1500 µs to the servo and centre the slider (13 mm from each end stop); see
   "Controlling the servo" in `SW/README.md` for the serial commands used for zeroing
   and finding the end points.
   Press the pinion + horn together onto the spline so the gear meshes the rack, then
   fit the horn screw from the top.
8. Put the flashed XIAO in its recess and connect the servo signal to a GPIO.
9. Slide the top rail onto the slider's top T from the bottom end (−Y).
   Push it up until its closed end lines up with the base rail's ends.
10. Fit the cover. Screw it to the 2 posts
    (M2×6) and the 2 top rail tabs (M2×8). Switch the breaker on, then test on, off and
    by hand. The servo endpoints must stay inside ±12 mm; the hard stops are only a backup.
