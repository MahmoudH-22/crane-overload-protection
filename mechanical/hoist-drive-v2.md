# Hoist drive v2: steel shaft on bearings, belt from the motor

Proposal, 22-12-2026. Replaces the printed drum on the motor shaft (`stl/README.md`, parts 06 / 07 / 08) with store
parts from Most Electronics (mostelectronic.com). Nothing here is bought or in CAD yet: check the "measure on arrival"
list before the CAD is finalised. The v1 parts are already printed, so start with the options below: v1 first, v2 only
if the bench test needs it.

See the options in 3D: `design/hoist-drive-options.html` (open it in a browser, works offline).

## Options and cost (v1 parts already printed)

The v1 parts (01-08) are already printed, so the cheapest route is to build v1 and buy only when a bench test shows a
problem. v1 checked at the 1.9 kg proof load:

| Point | Check | Result |
|---|---|---|
| Motor torque | Safety factor 1.67 | Enough; less margin than v2 |
| Printed drum's D-bore on the motor shaft | ≈ 4 MPa on the flat (≈ 75 N over 2.8 × 6.9 mm) | Well under what PETG takes. A jam stops the motor within ≈ 0.8 s, so it does not stay at stall torque |
| Plain journal in support 08 | ≈ 10 N at ≈ 0.05 m/s, PV ≈ 0.01 MPa·m/s | Fine for a plastic plain bearing; grease it |
| Side load on the motor shaft | ≈ 10 N | Normal for these motors (less than they carry driving robot wheels) |

The store's bearings do not fit the v1 prints: no 7 mm bore bearing for the Ø7 drum journal, no 4 mm coupler for the
motor shaft. Using them means reprinting.

| Option | Buy | Reprint | EGP |
|---|---|---|---|
| **A. v1 as printed (recommended)** | Nothing | Nothing | **0** |
| B. A + ball bearing in the arm-tip pulley | 1 × 624ZZ (4 × 13 × 5) | Wheel 02 with a Ø13 × 5 seat + 2 spacers (see "Tip pulley") | **20** |
| C. A + ball bearing in the drum support | 1 × 688ZZ (8 × 16 × 5) | Drum 07 with a Ø8 journal, support 08 with a Ø16 pocket | **20** (40 with B) |
| D. Full v2 (this note) | 8 store parts | New hoist base; drops 06, 07, 08, 03 | ≈ 526 (≈ 474 with 608ZZ) |

- **A:** test with 1.5 kg, then 1.9 kg. Firmware unchanged (`PULSES_PER_MM` 15).
- **B:** the tip pulley carries the most load in the rope path (≈ 30 N, rope turning 90°). Its plain Ø7 sleeve costs
  ≈ 5-10 % of the motor torque in friction; a ball bearing gets most of it back. The old spacers 04 cannot be reused:
  their bore fits the Ø7 sleeve and would rub the bearing shield, so print new ones that touch only the inner ring.
- **C (chosen by the team 22-12-2026, print files ready, `stl/README-option-C.md`):** a **688ZZ** in support 08 instead of the plain Ø7 / Ø7.4 journal.
  Drum 07: journal Ø7 → Ø8 plus a small raised ring that touches only the bearing's inner ring, a D-hole 6.9 deep (the shaft tip sets the 0.6 mm gap) and a
  pocket for the rope knot. Both parts are 5 mm longer than 07 / 08, for a cord up to 1 mm (SF 1.61, `PULSES_PER_MM` ≈ 14.3). Support 08: Ø16 pocket with
  a thin lip on the outside; the bearing is as thick as today's wall (5 mm). Motor, 06 and bolts unchanged.
  The store writes it as "688ZZ 5X16X8MM" (20 EGP, listed in stock 22-12-2026). Buy and measure it first, then print a
  test ring for the pocket. A bearing forgives less misalignment than the loose hole: tighten the mast bolts last, while
  turning the drum by hand. The D-bore at the motor end stays plastic. Not chosen: 608ZZ (15 EGP, needs a bigger wall),
  KP08 (centre typically 15 mm high, the motor axis is at 22).
- **D:** only if v1 shows a real problem on the bench: the D-bore wears round, the journal squeaks or sticks, or the
  motor is too weak for 1.5 kg.
- **Metal 25 mm motor bracket on its own: no.** The printed motor wall is part of 06; the bracket would mean cutting
  the wall off or reprinting 06, and its (unlisted) axis height would move the motor shaft off the 27 mm line that
  support 08's hole is aligned to. The wall only reacts the motor torque (≈ 0.1 N·m at the proof load) and the motor's
  weight; the rope load goes through the drum to the motor shaft and support 08. If the wall flexes or cracks, reprint
  06 with a 6 mm wall instead (filament only, every other part still lines up): keep M3 × 6 face screws (at most 3 mm
  into the gearbox) and counterbore the heads 2 mm. Buy the bracket only with a new base designed around its measured
  sizes, as in v2.

### Drum clearances in v1 (measured from the STLs, 22-12-2026)

| Between | Gap |
|---|---|
| Drum and motor wall 06 | 0.6 mm |
| Drum and support 08 | 0.6 mm |
| Journal Ø7.0 in the Ø7.4 hole | 0.2 mm all round |
| Motor shaft Ø4 in the Ø7.6 wall hole (the motor's Ø7 brass boss sits in it) | 1.8 mm all round, never touches |

The 0.6 mm at the motor wall is **not set by the parts**: pushed fully onto the shaft, the drum just reaches the wall and rubs.
Fit it with a 0.6 mm spacer (2-3 layers of thin card), tighten the grub screw, pull the spacer out. The 2 countersunk
motor screws sit behind the drum flange, so their heads must not stand proud of the wall.

## Why v2 (if v1 needs it)

| Now (v1) | Problem |
|---|---|
| Printed PETG drum pushed on the motor's Ø4 D-shaft, 6.9 mm engaged | All the torque goes through a plastic D-bore. Working torque is fine, but the motor stalls at ≈ 6 kg·cm (store figure) and that can round the D over time. |
| Drum's Ø7 printed journal in a Ø7.4 printed hole | Plastic on plastic with grease. It works, but it wears and its friction is unknown. |
| Motor shaft carries half the rope load (≈ 10 N) | The gearbox's bronze bushing is the only support at that end. |
| Motor held only by 2 × M3 × 6 in a 4 mm PETG wall | Fine for torque, not stiff. |
| Motor torque safety factor ≈ 1.67 at the 1.9 kg proof load | Low, so a slight overload or friction slows the hoist a lot. |

## The new drive

```
              rope up to the arm
                     ↑
   KP08 ║  ─collar─[ rope on Ø8 steel ]─collar─  ║ KP08 ┊ 20T pulley        ← drum shaft (Ø8 stainless, ≈ 90 long)
        ║                                         ║      ┊   │ GT2 belt 160 mm (6 mm wide)
                                                         ┊   │ centres 62 mm
             [encoder][ motor can ][gearbox]│bracket ┊ 16T pulley        ← 25GA370 in the metal 25 mm bracket
   ───────────────── printed hoist base (on the motor plate, existing holes) ─────────────────
```

- **Drum = the steel shaft itself.** An Ø8 stainless rod in two **KP08** pillow-block bearings (self-aligning, set-screw
  lock). The rope winds straight onto the Ø8 shaft between two **T8 lock rings** (8 mm shaft collars), which act as
  the drum flanges.
- **Belt drive.** **GT2 16T pulley, 4 mm bore** on the motor's D-shaft (metal set screws on the flat), **GT2 20T pulley,
  8 mm bore** on the drum shaft, **160 mm closed GT2 belt** → 62 mm between the shafts, ratio 1.25 : 1.
  The store has no 4 mm coupler, so a coaxial direct drive would need a printed coupling again; the 16T 4 mm pulley is
  the only metal part that fits the motor shaft.
- **Motor** in the store's **metal 25 mm gear-motor bracket**, bolted through two slots in the printed base: slide it
  away from the drum to tension the belt, then tighten.
- **One printed hoist base** (replaces 06 and 08) holds both KP08s and the motor bracket, so the 62 mm belt centre
  distance and the shaft alignment come from one part. It sits on the motor plate on the same existing holes as part 06
  (2 mast bolts M4 × 90 + 2 × M3 on the old motor-bracket holes): **no new holes in the MDF**. Captive nuts underneath for
  the KP08 bolts; a sliding-nut channel under each motor slot.
- **Layout on the plate** (corrected 22-12-2026: the plate is 200 wide across the mast and only **90 tall**): drum shaft
  across the plate, rope zone on the plate centre line (in line with the arm pulley, as now); belt at one side; motor
  62 mm below the drum shaft, its body pointing back under the drum. With the drum at its v1 height the motor would hit
  the crane base, so the **drum shaft moves up 28 mm** (level with the upper mast bolt, 80 mm above the crane base). The
  motor then clears the base by ≈ 5 mm, and the hoist base is ≈ 108 tall: it overhangs the plate by ≈ 10 mm at the
  top and ≈ 8 mm at the bottom. Counterbore the mast bolt heads into it: the upper one sits right under the drum shaft.

### Tip pulley (small change)

Same as option B. Keep the U-bracket (05). Reprint the Ø24 wheel (02) with a Ø13 seat for a **624ZZ** ball bearing
(4 × 13 × 5) instead of turning on the fixed sleeve 03; the bearing runs on the plain shank of the M4 axle. Reprint
the 2 spacers (04) with a Ø4.3 bore and at most Ø6 outside, so they touch only the bearing's inner ring (the old ones fit
the Ø7 sleeve and would rub the shield). Wall under the groove = 2 mm, so print the wheel 100 % infill.

## Numbers

Rope tension: 17.2 N at the 1.5 kg rated load, 21.1 N at the 1.9 kg proof load (hook and basket ≈ 0.25 kg included).

| | v1 (Ø10 printed drum, direct) | v2 (Ø8 steel shaft, belt 1.25 : 1) |
|---|---|---|
| Rope radius (core + half the rope) | 5.3 mm | 4.3 mm |
| Motor torque at rated / proof load | 0.93 / 1.14 kg·cm | 0.63 / 0.78 kg·cm (belt η 0.95) |
| Safety factor vs ≈ 1.9 kg·cm rated | 2.0 / **1.67** | 3.0 / **2.44** |
| Lift speed, no load | 72 mm/s | **47 mm/s** (slower = more accurate stops) |
| Rope per drum turn | 33 mm | 27 mm |
| Encoder (495 pulses per motor-output turn) | 15 pulses/mm | **22.9 pulses/mm** |
| Torque path | PETG D-bore, 6.9 mm long | Metal set screws, metal pulleys, steel shaft |
| Bearings | Printed plain journal | 2 × KP08 ball bearings |

- **Rope on the drum:** 346 mm travel = 12.8 turns + 5 dead turns = 10.7 mm of one layer → 16 mm between the collars.
  Rope-to-drum ratio D/d ≈ 14 (v1: 17), fine for braided PE.
- **Rope anchor:** with 5 dead turns the anchor feels only ≈ 0.9 N at the proof load (capstan effect, μ 0.1, PE on
  steel), so a clove hitch round the shaft held by one collar's set screw is enough. No hole in the shaft.
- **Belt:** pull at the proof load 14 N, far below what a 6 mm GT2 belt carries in 3D printers.
- **Shaft:** sag between the bearings 0.001 mm; bending stress with the overhung 20T pulley ≈ 5 MPa. Not an issue.
- **Fleet angle:** rope zone ± 8 mm, first sheave ≥ 300 mm away → under 1.5°.
- The rope leaves the drum closer to the plate and ≈ 28 mm higher than in v1: negligible over the run to the arm pulley.

### Effect on the jam check (be aware)

The encoder is on the motor, before the belt. A timing belt does not slip in normal use, so height stays exact. At a
full stall the motor can push ≈ 116 N into the belt and the belt may **skip teeth**: the motor keeps turning, the encoder
keeps counting and the Uno's "driven but not counting" jam rule does not fire.

- Snag at the hook or basket: rope tension rises, the **load cell trips OVERLOAD** at 1.5 kg (belt pull ≈ 10 N), long
  before the belt could skip. Covered.
- Rope tangled on the drum itself: not covered by the firmware; the hold-to-run release stops it. After any skip, re-zero
  the height (hook on the table, power-cycle).
- Upside: the belt is a torque limiter. Without it, a stall could pull up to ≈ 170 N on the rope and structure.

## Shopping list (Most Electronics, prices 22-12-2026; stock not shown on the site)

| Item | Qty | EGP each | EGP |
|---|---|---|---|
| KP08 self-aligning flange bearing (vertical, 8 mm) | 2 | 65.00 | 130.00 |
| Linear shaft stainless steel rod 8 mm × 1 m (cut ≈ 90 mm, hacksaw + file) | 1 | 160.00 | 160.00 |
| GT2 16T pulley, 6 mm belt, bore 4 mm | 1 | 40.00 | 40.00 |
| GT2 20T pulley, 6 mm belt, bore 8 mm | 1 | 40.00 | 40.00 |
| GT2 closed timing belt 160 mm × 6 mm | 1 | 40.00 | 40.00 |
| Lead screw T8 lock ring block (8 mm collar) | 2 | 24.00 | 48.00 |
| DC geared motor mounting 25 mm (metal bracket) | 1 | 48.29 | 48.29 |
| 624ZZ ball bearing 4 × 13 × 5 (tip pulley) | 1 | 20.00 | 20.00 |
| | | **Total** | **≈ 526** |

Optional: a GT2 closed belt 200 mm (40 EGP, 82 mm centres) in case the motor has to sit further away; a spare 624ZZ.
Already owned: the 25GA370 130 RPM encoder motor (store: 522.50).
Screws: 4 × M5 (or M6, to fit the KP08 holes) + nuts + washers; 2 × M3 × 10 + nuts (bracket to base); bracket to motor
face M3, **never more than 3 mm into the gearbox** (bracket ≈ 2 mm → M3 × 5).

Cheaper bearing option: 2 × 608ZZ (15 EGP each) pressed into printed cheeks on the hoist base instead of the KP08s,
plus 2 more lock rings (24 EGP each) to locate the shaft: 78 instead of 130, saves ≈ 52 EGP (total ≈ 474). Not
self-aligning, so the print has to be accurate.

## Printed parts

| v1 part | v2 |
|---|---|
| 06 motor bracket base | **New "06 hoist base"**: KP08 seats with captive nuts, 2 slots for the motor bracket, same 4 mounting holes |
| 07 rope drum | Removed (rope on the steel shaft) |
| 08 drum outboard support | Removed (KP08 bearings) |
| 02 pulley wheel | Reprinted with a Ø13 × 5 bearing seat |
| 03 pulley sleeve | Removed (bearing on the M4 shank) |
| 04 spacers | Reprinted, Ø4.3 bore, ≤ Ø6 outside (touch only the bearing's inner ring) |
| 05 U-bracket, 01 Z-parts | Unchanged |

## Firmware

Only one constant changes, in `firmware/uno/crane_uno_m2/config.h`: `PULSES_PER_MM` 15.0 → **22.9** (calculated). Measure
it once built: lift 300 mm on a ruler and divide the count by 300. Check `ENC_SIGN` again (a belt keeps the turning
direction, but the rope may be wound the other way). Speeds are lower, so `GOTO_PWM_PER_MM` may need retuning.
Do not change the firmware until the new drive is fitted.

## Measure on arrival (before the CAD is final)

1. Motor shaft: free length past the bracket and the D-flat depth. The 16T pulley hub needs ≈ 7 mm on the shaft, hub
   towards the motor.
2. KP08: centre height, overall length, bolt spacing and hole size (typical: centre height 15, length 55, bolts 42 apart).
3. Metal 25 mm bracket: thickness, face hole pattern, base hole size and spacing, axis height.
4. Lock ring: outside diameter and width (it is the drum flange; the rope must not climb over it).
5. Pulleys: overall length and which side the set screws are on, so both teeth line up in one plane.

## Fallback (smallest change)

See "Options and cost" at the top: option A (v1 as printed, 0 EGP) or B (+ 624ZZ in the tip pulley, 20 EGP).
