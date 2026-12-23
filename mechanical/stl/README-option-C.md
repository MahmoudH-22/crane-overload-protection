# Option C: ball bearing at the drum end (688ZZ)

Replaces parts 07 and 08. Motor, bracket 06, bolts and pulley stay. **Cord: braided, 0.5 to 1.0 mm, 30 kg or more, 3 m** (not
single-strand nylon, it stretches). The drum and support are 5 mm longer than 07 / 08 so a 1 mm cord fits in one layer.
See it in 3D: `../design/hoist-drive-options.html`, option C. PETG, no supports, every file already the right way up.

| Order | File | Print | Settings |
|---|---|---|---|
| 1 | `09C_fit_test_PRINT_FIRST.stl` | 1 | 5 walls, 100 % infill |
| 2 | `07C_rope_drum_688zz.stl` | 1 | 100 % infill, 0.16 mm layers, standing on the D-hole end |
| 3 | `08C_drum_support_688zz.stl` | 1 | 5 walls, 60 % infill, foot flat on the bed |

Turn on about 0.2 mm elephant-foot compensation. Buy 1 × **688ZZ** first (8 × 16 × 5, Most Electronics, 20 EGP) and measure it.

## 1. Fit test
Pieces are marked with 1, 2 or 3 dots. **2 dots is the size used in 07C and 08C.**

| Try | 1 dot | 2 dots | 3 dots | Good fit |
|---|---|---|---|---|
| Bearing in the pocket | Ø16.05 | **Ø16.15** | Ø16.25 | Pushes in by thumb, does not fall out |
| Pin in the bearing | Ø7.85 | **Ø7.95** | Ø8.05 | Slides in by hand, does not wobble |
| Pin's D-hole on the motor shaft | Ø4.05 / 3.5 | **Ø4.15 / 3.6** | Ø4.25 / 3.7 | Pushes on by hand, no play when you twist it |

If another size fits better, change `POCKET_D`, `JOURNAL_D` or `BORE_D` / `BORE_FLAT` at the top of `source/make_option_c.py` and run it
again. Do not print 07C and 08C before this.

## 2. Motor shaft (GA25-370 datasheet)
Shaft Ø4, 3.5 across the flat, flat 8 long, tip 11.5 from the motor face; Ø7 × 2.5 collar; 2 × M3 holes 17 apart. The D-hole
is 6.9 deep, so the shaft tip stops the drum 0.6 mm from the motor wall. **Measure 11.5 on your motor**: a shorter shaft
makes that gap smaller by the same amount.

## 3. Assembly
1. Motor into bracket 06 with 2 × M3 × 6 countersunk (never longer than M3 × 7). Heads flush with the wall or below it.
2. **Rope:** push the end into the small hole in the yellow rope area; it comes out in the big pocket in the rim. Tie a
   figure-eight knot (hole Ø2, pocket Ø5; with a cord thinner than 1 mm make the knot bigger so it cannot pull through), pull it back into the pocket, trim it so nothing sticks out.
3. Push the drum onto the shaft, flat to flat, until it stops. Check the gap to the wall: about 0.6 mm. The M3 × 3 grub
   screw is optional; it must sit below the surface, because rope can wind over it near the top of travel.
4. Push the bearing into 08C from the drum side, up to the lip.
5. Slide 08C with its bearing over the drum's end pin and fit the 2 × M4 × 90 mast bolts loosely. No grease needed.
6. Turn the drum by hand while tightening the bolts. It must stay free, with no rubbing on either wall.
7. Wind **5 turns** by hand with the hook on the table, side by side, from the cone toward the motor. These turns carry the
   load, not the knot. When lifting, the drum must keep winding the same way; if not, swap the motor direction in the firmware.

## Numbers with the cord
| | 0.6 mm cord | 1.0 mm cord |
|---|---|---|
| Cord per drum turn | 33.3 mm | 34.6 mm |
| Motor margin at 1.9 kg | 1.67 | 1.61 |
| `PULSES_PER_MM` (`config.h`) | 14.9 (15 is fine) | **14.3** |

With 1 mm cord and the old value 15, the app shows the height about 5 % too low (330 instead of 346 mm at the top; the IR
sensor still stops it). Change the value only when this drum is fitted, then lift 300 mm on a ruler and divide the pulses by 300.
One layer of 1 mm cord needs 15.8 mm (15 turns with the 5 dead turns); the drum has room for 16.8 mm. Do not go thicker.

## Clearances checked in CAD (full turn, every 45°)
Drum to motor wall 0.60, to the support 0.60, to the bearing's outer ring 0.60; raised ring to the inner ring 0.2 end play. No
overlaps with the motor, bracket, support or bearing. The bearing's inner ring edge (≈ Ø9.9) is a typical value.
