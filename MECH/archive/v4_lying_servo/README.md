# MECH – servo actuator for the right toggle

Parametric FreeCAD (Python, headless) model of the rack-and-pinion actuator that
clips onto the right toggle of a two-gang US switch plate. The SG90 lies on its
side with its shaft pointing at the slider. The pinion drives a rack on the
**top face** of a low, flat slider, so the box is only about 30 mm deep.

It is powered from mains behind the switch (HLK-PM01, 100–240 VAC → 5 V) and
driven by a Seeed XIAO nRF52840 and an SG90 servo. The cover encloses only the
servo / electronics side. The original toggle, its plate screws and the pegs stay
open, so the switch can still be used by hand. The HLK-PM01 sits inside the
same cover, beside the slider guide.

```
build.cmd          regenerate everything (FreeCAD 1.0 freecadcmd)
params.py          ALL dimensions – edit here, then rebuild
parts.py           part geometry
build.py           assembly, interference/function checks, export
render.py          verification images
out/stl/           print-ready STLs, already in print orientation
out/step/          per-part STEP + assembly.step
out/assembly.FCStd open in FreeCAD to inspect
out/img/           section_y0.png, section_gear.png, plan_sections.png, iso_*.png
```

## Mechanism

* SG90 servo lying on its side, shaft along −X (towards the slider). An 18 T module-1
  pinion (r = 9 mm) sits above the slider and drives the rack on its top face.
  ±12 mm stroke = 153° of the servo's 180°.
* Because the rack is on top, the gear's separating force pushes the slider **down onto
  the base**: the base takes it, not a rail. The slider is a 4 mm thick bar (11.3 mm wide)
  with the rack teeth on top. It runs between a plain wall on the toggle side and a wall
  with a 45° hold-down lip on the servo side; the lip sits over a chamfer on the slider.
  There is one guide and no top rail, so there are no two rails to line up.
* **End stops** in the base at ±13 mm, 1 mm past the ±12 mm stroke, at both ends.
  The slider is not slid in from an end: hook its chamfered edge under the lip and lower
  the other side in.
* Two upright fingers (pegs) straddle the bat. At centre they clear it by about 2.5 mm,
  so the switch still works by hand. At full stroke the peg face is 1.5 mm past centre,
  which flips the bat. After each switch the servo returns to centre.
* The servo's tabs screw onto two posts on the base. The screws go in along −X from the
  servo's far side, so you can reach them with the cover off.

`build.cmd` checks these on every rebuild. It finds no collisions at −12, 0 and +12 mm,
confirms that the teeth engage and that the lip holds the slider down, leaves the toggle
free at −20°, 0° and +20° with the slider centred, and confirms that a peg engages the bat
at each stroke end and that both end stops block at ±13.5 mm.

## Enclosure and mains safety

* **Open side (toggle):** the cover's toggle-side wall stops 0.5 mm above the bat's
  highest point, so the bat can be flipped by hand. Below that wall, a lip on the base
  narrows the band the pegs move in to about 10 mm (outside the toggle area). The only
  thing behind that band is the slider, the rack and the pinion, all at 5 V.
* **HLK-PM01** (−Y, beside the slider guide) shares the cover with the servo and XIAO. There is
  no separate compartment, so insulate everything at mains voltage: heatshrink over each
  AC pin joint and over the fuse, or a silicone boot over the AC end of the module.
* The HLK-PM01 lies flat with its pins up. Its AC pins are at the far (−Y) end, about 34 mm
  from anything at low voltage. Its DC pins face the servo. The mains leads come in
  through the floor slot at the module's +Y end and run over the module to the AC pins.
* **Electrical requirements, not modelled:**
  * The box needs a **neutral**. Take L from the *line* side of the switch, not the load side.
  * Put a **fuse** in L at the AC pins (e.g. TR5 or a pigtail fuse, 0.5–1 A slow-blow).
    Fitting a 7D471K varistor across L–N is recommended.
  * Use mains-rated insulated wire and heatshrink every mains joint.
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
| SG90 body, gear housing top, spline top (servo lies on its side) | `SERVO_W/L/H`, `SERVO_BUMP_TOP`, `SERVO_SPLINE_TOP` | 11.8 × 22.2 × 22.7, 26.7, 29.7 |
| servo tab underside height | `SERVO_TAB_Z` | 15.9 |
| servo hole spacing, shaft offset | `SERVO_HOLE_SPACING`, `SERVO_SHAFT_FROM_END` | 27.8 / 5.9 |
| horn hub Ø, arm width/thickness, arm-plate height with horn pushed on | `HORN_*` | 7.0 / 5.6 / 1.8 / 30.1 |
| XIAO nRF52840 outline | `XIAO_W`, `XIAO_L` | 17.8 × 21 |
| HLK-PM01 body | `HLK_L/W/H` | 34 × 20 × 15 |
| mains cable entry (inside the box!) | `MAINS_ENTRY` | x 44–50, y −18.4…−13.9 |

The pinion's position along the shaft is set by the horn: the horn's arm plate rests on
the pocket floor. If `HORN_PLATE_BOTTOM` is wrong, the pinion sits nearer to or further
from the servo. The rack is 0.3 mm wider than the pinion and the pinion has 0.3 mm to the
pegs, so check this before printing.

## Print

| part | orientation (as exported) | notes |
|---|---|---|
| base.stl | wall side down | 0.2 mm layers, 3 walls; the guide lip is a 45° overhang, no supports |
| slider.stl | flat, as installed | 0.12 mm layers: the rack teeth are built from layers; peg tips have 45° chamfers |
| pinion.stl | flat, pocket up | 0.12–0.16 mm layers, 100 % infill |
| cover.stl | face down | open on the toggle side |

PETG or ASA (mains nearby). Test the slider in the guide first: it should slide freely
without rocking. If it binds, raise `CLR` by 0.05 mm.

## BOM

* SG90 servo (plastic gear) + its double-arm horn and horn screw
* Seeed XIAO nRF52840
* HLK-PM01 (100–240 VAC → 5 V, 3 W)
* Fuse 0.5–1 A slow-blow (TR5 or pigtail) in L; optional 7D471K varistor across L–N
* 470 µF (or 1000 µF) / 10 V electrolytic across the servo supply
* Mains-rated wire, heatshrink
* 2× #6-32 × 1/2" screws (replace the right switch's plate screws)
* 2× M2×8 self-tapping (servo tabs → posts), 4× M2×6 (cover → posts)

## Assembly

Do all of this with the **breaker off**.

1. Hook the slider's chamfered edge under the guide lip, lower the toggle side in, and centre it.
2. Drill the wall plate under the base's mains slot. Run L (line side of the switch) and N
   through the plate and the slot.
3. Remove the right switch's two plate screws. Lower the base over the toggle
   so that the bat comes up between the pegs, then fit the #6-32 × 1/2" screws.
4. Put the fuse in L, then solder L and N to the HLK-PM01 AC pins and heatshrink them.
   Stick the module down (double-sided tape) at −Y beside the slider guide, pins up, AC end at −Y.
5. Trim the horn arms to 11.6 mm tip-to-tip. Send 1500 µs to the servo, then press the
   horn onto the spline. Put the pinion over the horn so the arms sit in its pocket, and
   fit the horn screw.
6. With the slider centred (pegs equidistant from the bat), lower the servo in on its side
   so the pinion meshes the rack. Screw the tabs to the two posts (2× M2×8, from the
   servo's far side).
7. Put the flashed XIAO in its recess. Wire 5 V/GND from the HLK to the XIAO 5V pin and
   the servo, add the capacitor, and connect the servo signal to a GPIO.
8. Fit the cover and screw it to the 4 posts (M2×6). Switch the breaker on, then test on, off and
   by hand. The servo endpoints must stay inside ±12 mm; the hard stops are only a backup.
