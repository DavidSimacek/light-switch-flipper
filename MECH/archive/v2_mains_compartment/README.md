# MECH – servo actuator for the right toggle

Parametric FreeCAD (Python, headless) model of the rack-and-pinion actuator that
clips onto the right toggle of a two-gang US switch plate. It follows the
concept assembly, revised so the slider runs in a **T-rail at both ends**:
one in the base and one above the pinion. Each rail also has a hard end stop.

It is powered from mains behind the switch (HLK-PM01, 100–240 VAC → 5 V) and
driven by a Seeed XIAO nRF52840 and an SG90 servo. The cover encloses only the
servo / electronics side. The original toggle, its plate screws and the pegs stay
open, so the switch can still be used by hand. The HLK-PM01 sits in its own
closed **mains compartment**.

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

* SG90 servo, shaft out of the wall. An 18 T module-1 pinion (r = 9 mm) drives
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

## Enclosure and mains safety

* **Open side (toggle):** the cover's toggle-side wall stops 0.5 mm above the bat's
  highest point, so the bat can be flipped by hand. Below that wall, a lip on the base
  narrows the band the pegs move in to about 10 mm (outside the toggle area). The only
  thing behind that band is the slider, the rack and the pinion, all at 5 V.
* **Mains compartment** (−Y, beside the servo): this is the toggle-side wall plus a partition
  on the base, and the cover's outer walls and ceiling. The wall tops have a tongue that
  keys into a groove in the cover, so the joint is a labyrinth and not a butt seam.
  `build.cmd` checks that the compartment is closed. Its only openings are the mains
  cable slot in the floor and a Ø3 hole in the partition for the 5 V leads.
* The HLK-PM01 lies flat with its pins up. Its AC pins are at the far (−Y) end, about 34 mm
  from anything at low voltage. Its DC pins face the partition. The mains leads come in
  through the floor slot next to the partition and run over the module to the AC pins.
* **Electrical requirements, not modelled:**
  * The box needs a **neutral**. Take L from the *line* side of the switch, not the load side.
  * Put a **fuse** in L at the AC pins (e.g. TR5 or a pigtail fuse, 0.5–1 A slow-blow).
    Fitting a 7D471K varistor across L–N is recommended.
  * Inside the compartment, use mains-rated insulated wire and heatshrink every joint.
  * Print the base and cover in PETG or ASA, not PLA, because the module gets warm.
  * Only open the cover with the breaker off. The XIAO has no USB opening: flash it before
    assembly, or use BLE DFU.
* **Drill the wall plate** under the cable slot (`MAINS_ENTRY`). The hole must land
  inside the electrical box, next to the switch body. Check this with the plate off and
  move `MAINS_ENTRY` if needed.
* **Power budget:** the HLK-PM01 delivers 3 W (600 mA). An SG90 can draw about 650 mA at stall,
  so keep the 470 µF capacitor (1000 µF is better), stay inside ±12 mm, and stop sending
  pulses after each move.

## Measure before printing

Everything marked `# MEASURE` in `params.py`, most importantly:

| what | param | default |
|---|---|---|
| wall plate thickness/front | `PLATE_Z` | 6.0 |
| toggle bat length / width / throw | `TOGGLE_LEN`, `TOGGLE_W`, `TOGGLE_ANGLE` | 22 / 7 / 20° |
| SG90 body, gear housing top, spline top | `SERVO_W/L/H`, `SERVO_BUMP_TOP`, `SERVO_SPLINE_TOP` | 11.8 × 22.2 × 22.7, 26.7, 29.7 |
| servo tab underside height | `SERVO_TAB_Z` | 15.9 |
| servo hole spacing, shaft offset | `SERVO_HOLE_SPACING`, `SERVO_SHAFT_FROM_END` | 27.8 / 5.9 |
| horn hub Ø, arm width/thickness, arm-plate height with horn pushed on | `HORN_*` | 7.0 / 5.6 / 1.8 / 30.1 |
| XIAO nRF52840 outline | `XIAO_W`, `XIAO_L` | 17.8 × 21 |
| HLK-PM01 body | `HLK_L/W/H` | 34 × 20 × 15 |
| mains cable entry (inside the box!) | `MAINS_ENTRY` | x 44–50, y −18.4…−13.9 |

The pinion's height is set by the horn: the horn's arm plate rests on the pocket floor. If
`HORN_PLATE_BOTTOM` is wrong, the pinion sits higher or lower. The rack is 1.2 mm taller
than the pinion to absorb this.

## Print

| part | orientation (as exported) | notes |
|---|---|---|
| base.stl | wall side down | 0.2 mm layers, 3 walls; mains walls print upright |
| slider.stl | upright, on the bottom T-foot | rack teeth form in-plane; pegs and the top T have 45° chamfers, no supports |
| top_rail.stl | roof down | channel opens upward like the base rail; end tabs carry cover screws |
| pinion.stl | flat, pocket up | 0.12–0.16 mm layers, 100 % infill |
| cover.stl | face down | open on the toggle side; tongue grooves face up |

PETG or ASA (mains nearby). Test the slider in the slot first: it should slide freely
without rocking. If it binds, raise `CLR` by 0.05 mm.

## BOM

* SG90 servo (plastic gear) + its double-arm horn and horn screw
* Seeed XIAO nRF52840
* HLK-PM01 (100–240 VAC → 5 V, 3 W)
* Fuse 0.5–1 A slow-blow (TR5 or pigtail) in L; optional 7D471K varistor across L–N
* 470 µF (or 1000 µF) / 10 V electrolytic across the servo supply
* Mains-rated wire, heatshrink
* 2× #6-32 × 1/2" screws (replace the right switch's plate screws)
* 2× M2×8 self-tapping (servo tabs), 2× M2×6 (cover → posts), 2× M2×8 (cover → top rail tabs)

## Assembly

Do all of this with the **breaker off**.

1. Slide the slider's bottom T into the base rail from the top end (+Y), then centre it.
2. Drill the wall plate under the base's mains slot. Run L (line side of the switch) and N
   through the plate and the slot.
3. Remove the right switch's two plate screws. Lower the base over the toggle
   so that the bat comes up between the pegs, then fit the #6-32 × 1/2" screws.
4. Mains compartment: put the fuse in L, then solder L and N to the HLK-PM01 AC pins and
   heatshrink them. Lay the module in the compartment, pins up, AC end at −Y, against
   the rib. Pass the 5 V leads through the partition hole.
5. Screw the servo to the bosses (2× M2×8), shaft out.
6. Trim the horn arms to 11.6 mm tip-to-tip. Send 1500 µs to the servo, then press the
   horn onto the spline with its arms along X (towards the slider).
7. Centre the slider (pegs equidistant from the bat), drop the pinion over the
   horn so it meshes the rack, and fit the horn screw.
8. Put the flashed XIAO in its recess. Wire 5 V/GND from the HLK to the XIAO 5V pin and
   the servo, add the capacitor, and connect the servo signal to a GPIO.
9. Slide the top rail onto the slider's top T from the bottom end (−Y).
   Push it up until its closed end lines up with the base rail's ends.
10. Fit the cover so the compartment tongues sit in its grooves. Screw it to the 2 posts
    (M2×6) and the 2 top rail tabs (M2×8). Switch the breaker on, then test on, off and
    by hand. The servo endpoints must stay inside ±12 mm; the hard stops are only a backup.
