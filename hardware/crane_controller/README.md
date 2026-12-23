# Crane controller board (KiCad)

2-layer 120 × 90 mm carrier for the Arduino Nano. Placement and fit in the base: `docs/exp/09-pcb-layout-nano.md`.

| File | What it is |
|---|---|
| `crane_controller.kicad_pro` / `.kicad_sch` | the KiCad project and schematic (KiCad 8 or newer) |
| `crane_controller.kicad_pcb` | the board: placement and tracks; GND is tracks too, no copper fill |
| `board-top.png`, `board-bottom.png` | the board as KiCad renders it |
| `crane.kicad_sym`, `sym-lib-table` | the symbols it uses |
| `pcb_schematic.pdf` / `.png` / `.svg` | the schematic as a picture (drawn by `check_schematic.py`, not by KiCad) |
| `crane.pretty/`, `fp-lib-table` | our own footprints: `LM2596_module` (from its datasheet) |
| `bom.csv` | parts list with footprints |
| `crane_controller-gerbers.zip` | **the file for the manufacturer** (the 8 files of `gerber/`: 2 copper, 2 mask, print, outline, 2 drill) |
| `print-1to1.pdf` | the board at real size with part names, for measuring and assembly |
| `board-drawing.pdf` | **parts, traces and dimensions** to read or print (A3, 2:1): 1 everything with dimensions, 2 top traces, 3 bottom traces, 4 positions and holes. Not for the manufacturer |
| `tracks-1to1.pdf` | the copper in black at real size (A4), page 1 top, page 2 bottom seen from the bottom: for a workshop that asks for a track PDF |
| `source/make_tracks.py` | makes `tracks-1to1.pdf` (KiCad's Python) |
| `source/make_drawing.py` | makes `board-drawing.pdf`; every size is measured from the board (KiCad's Python) |
| `source/make_gerbers.py` | makes the zip and `print-1to1.pdf` and checks holes, pads and outline against the board (KiCad's Python) |
| `source/make_schematic.py` | generates the schematic, symbols and parts list |
| `source/check_schematic.py` | reads the schematic back, compares every net with the wiring docs, redraws the pictures |
| `source/make_board.py`, `source/router.py`, `source/router_search.cpp` | build and route the board from the schematic (KiCad's own Python + g++, about 2 minutes) |
| `old_gnd_copper/` | the same board with GND copper on both sides (before 22-12-2026 evening). **Do not send this one** |

## One-sided version (`one_side/`)

**This is the board the team has (23-12-2026), and it was etched MIRRORED. Build it only from `one_side/mirrored-board.pdf`**
(from `source/make_one_side_mirrored.py`), not from `parts-and-jumpers.pdf`: Nano upside down, U1 and U2 soldered on the copper
side, LM2596 joined by 4 wires, HC-05 turned round, + and - swapped at J1 and J34.

For a workshop that etches one copper side and has no plated holes. Same schematic, size, screw holes, edge terminals, Nano,
LM2596 and L298N places; the small parts and inner connectors sit elsewhere.

| File | What it is |
|---|---|
| `one_side/copper-side.pdf` | **for the workshop**: black copper at real size, seen from the copper side |
| `one_side/parts-and-jumpers.pdf` | for soldering: parts, pin names, 23 numbered wire jumpers, positions and holes |
| `one_side/crane_controller_1side.kicad_pcb` | the board (jumpers are drawn as straight tracks on the parts side) |
| `source/make_board_1side.py` | builds it from `one_side_places.txt` + `one_side_routes.txt`; `--route` searches routes again (`router_1side.cpp`) |
| `source/make_one_side_pdfs.py` | makes the two PDFs |

GND is made of tracks: motor GND straight to battery - (W12), LM2596 to battery -, load cell amplifier on its own track to the
Nano. Tracks 0.7 mm (signals), 1.0 (5 V, GND), 1.2 (VIN), 2.5 (12 V, motor GND); smallest gap 0.35 mm. DRC 0 errors, 0 unrouted, 0
differences from the schematic (checked in a copy with the schematic beside it). W4, W8, W12, W20 carry the motor current: 0.8 mm wire.

The team chose the 2-layer board (22-12-2026); this version is kept as a spare.

Connector references: J1 = 12V IN, J7 = LOAD CELL ...; pin order of each in `docs/exp/09-pcb-layout-nano.md`.

**Once you edit the board in KiCad, don't run `make_board.py` again. Once you edit the schematic in KiCad, don't run `make_schematic.py` again: it overwrites it.** `check_schematic.py`
only reads it, but assumes unrotated symbols, as generated.

Status (22-12-2026): checked in **KiCad 10.0.9**. Schematic (ERC): 0 errors, 0 warnings. Board (DRC): 0 errors, 0 unrouted,
0 differences from the schematic; the 12 warnings are terminal / USB outlines that pass the board edge on purpose.

Rules: signal tracks 0.4 mm, battery / motor 12 V 2.0 mm, 5 V 0.8 mm, VIN 1.0 mm, clearance 0.3 mm, vias 1.0 / 0.5 mm, 1 oz.

Not on the PCB: L298N (screwed over holes H5-H8, wired by cables), U5 (HW-061), SW1-SW4, R7-R9 and D2-D4 (panel lid, on J25).

**Measure before ordering:** L298N hole spacing (37 x 37 mm came from a photo) and board size (43 mm; it ends right beside J3
and J34), LM2596 pin positions, the fuse clips (footprint: Littelfuse 100 series) and the screw terminals (5.08 mm pitch).
`print-1to1.pdf` is the board at real size for this: print at 100 % (no "fit to page"), check that the board outline is 120 mm
wide on paper, then lay the parts on it.

Order: upload `crane_controller-gerbers.zip`. 2 layers, 120 x 90 mm, 1.6 mm, 1 oz copper, any colour, green is the cheapest.
The board needs **plated holes** (PTH): 23 vias, and many part pins join top tracks that can't be soldered
from above. GND tracks: motor -> battery - 2.0 mm, LM2596 -> battery - 1.5 mm, load cell amplifier on its own track to the Nano,
the rest 0.8 mm (`SPLIT` in `make_board.py`).
After any board change run `make_gerbers.py`, `make_drawing.py` and `make_tracks.py` again, so the zip and the drawing match the board.
