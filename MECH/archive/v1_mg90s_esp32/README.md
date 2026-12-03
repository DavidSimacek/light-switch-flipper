# MECH – servo actuator for the right toggle

Parametric FreeCAD (Python, headless) model of the rack-and-pinion actuator that
clips onto the right toggle of a two-gang US switch plate. It follows the
concept assembly, revised so the slider runs in a **T-rail at both ends**:
one in the base and one above the pinion. Each rail also has a hard end stop.

```
build.cmd          regenerate everything (FreeCAD 1.0 freecadcmd)
params.py          ALL dimensions – edit here, then rebuild
parts.py           part geometry
build.py           assembly, interference/function checks, export
render.py          verification images
out/stl/           print-ready STLs, already in print orientation
out/step/          per-part STEP + assembly.step
out/assembly.FCStd open in FreeCAD to inspect
out/img/           section_y0.png, plan_sections.png, iso_*.png
```

## Mechanism

* Servo shaft points out of the wall. An 18 T module-1 pinion (r = 9 mm) drives
  the rack on the slider. ±12 mm stroke = 153° of the servo's 180°.
* The slider has a **T-foot at both ends**. Each runs in a 45° dovetail-T channel, which
  prints without supports. The slider is taller than the pinion, so the **top rail** (a separate part)
  sits above the pinion and the rack sits between the two rails. This holds the
  slider against the rack's separating force and against tilting.
* **End stops** are at ±13 mm, 1 mm past the ±12 mm stroke. The base rail is closed at
  the bottom (−Y) and the top rail at the top (+Y). Each rail is open at its other end
  so the slider can be slid in.
* Two pegs straddle the bat. At centre they clear it by about 2.5 mm, so the switch still works
  by hand. At full stroke the peg face is 1.5 mm past centre, which flips the bat.
  After each switch the servo returns to centre.

`build.cmd` checks these on every rebuild. It finds no collisions at −12, 0 and +12 mm,
leaves the toggle free in both positions with the slider centred,
and confirms that a peg engages the bat at each stroke end. It also checks that the slider
moves freely up to ±12.95 mm and is blocked by ±13.5 mm (both end stops).

## Measure before printing

Everything marked `# MEASURE` in `params.py`, most importantly:

| what | param | default |
|---|---|---|
| wall plate thickness/front | `PLATE_Z` | 6.0 |
| toggle bat length / width / throw | `TOGGLE_LEN`, `TOGGLE_W`, `TOGGLE_ANGLE` | 22 / 7 / 20° |
| servo tab underside height | `SERVO_TAB_Z` | 15.9 |
| servo hole spacing, shaft offset | `SERVO_HOLE_SPACING`, `SERVO_SHAFT_FROM_END` | 28.0 / 5.6 |
| horn hub Ø, arm width/thickness, arm-plate height with horn pushed on | `HORN_*` | 7.0 / 5.6 / 1.8 / 29.0 |
| ESP32-C3 SuperMini outline | `ESP_W`, `ESP_L` | 18 × 22.52 |

The pinion's height is set by the horn: the horn's arm plate rests on the pocket floor. If
`HORN_PLATE_BOTTOM` is wrong, the pinion sits higher or lower. The rack is 1.2 mm taller
than the pinion to absorb this.

## Print

| part | orientation (as exported) | notes |
|---|---|---|
| base.stl | wall side down | 0.2 mm layers, 3 walls |
| slider.stl | upright, on the bottom T-foot | rack teeth form in-plane; pegs and the top T have 45° chamfers, no supports |
| top_rail.stl | roof down | channel opens upward like the base rail |
| pinion.stl | flat, pocket up | 0.12–0.16 mm layers, 100 % infill |
| cover.stl | face down | top guide stands up from the bed, no supports |

PETG or PLA. Test the slider in the slot first: it should slide freely
without rocking. If it binds, raise `CLR` by 0.05 mm.

## BOM

* MG90S servo (metal gear) + its double-arm horn and horn screw
* ESP32-C3 SuperMini
* 470 µF / 10 V electrolytic across the servo supply
* 2× #6-32 × 1/2" screws (replace the right switch's plate screws)
* 2× M2×8 self-tapping (servo tabs), 4× M2×6 (cover → posts), 2× M2×8 (cover → top rail ears)
* USB-C cable + 5 V supply

## Assembly

1. Slide the slider's bottom T into the base rail from the top end (+Y), then centre it.
2. Remove the right switch's two plate screws. Lower the base over the toggle
   so that the bat comes up between the pegs, then fit the #6-32 × 1/2" screws.
3. Screw the servo to the bosses (2× M2×8), shaft out.
4. Trim the horn arms to 11.6 mm tip-to-tip. Send 1500 µs to the servo, then press the
   horn onto the spline with its arms along X (towards the slider).
5. Centre the slider (pegs equidistant from the bat), drop the pinion over the
   horn so it meshes the rack, and fit the horn screw.
6. Put the ESP32 in its recess with USB-C facing the bottom edge. Wire the servo signal
   to a GPIO, 5 V and GND, and add the 470 µF capacitor.
7. Slide the top rail onto the slider's top T from the bottom end (−Y), with its ears on the
   servo side. Push it up until its closed end lines up with the base rail's ends.
8. Fit the cover. Screw it to the 4 posts (M2×6) and to the top rail ears (2× M2×8).
   Test on, off and by hand. The servo endpoints must stay inside ±12 mm; the hard stops
   are only a backup.
