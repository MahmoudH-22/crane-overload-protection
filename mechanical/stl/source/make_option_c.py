"""Hoist option C: rope drum 07C and outboard support 08C for a 688ZZ ball bearing (8 x 16 x 5), plus a fit test.

Needs CadQuery (`pip install cadquery`). Run: python make_option_c.py
Writes print-ready STLs to ../ and editable STEPs (assembly frame) to ../STEP/, then checks every clearance.
Assembly frame (mm), same as the original STEPs: X out of the motor plate, Z along the motor shaft, motor face at Z = 0,
shaft axis at X = 22, Y = 0. The drum is modelled about its own axis, its motor end at Z = 0 (4.6 in the assembly).
"""
import math
import struct
from pathlib import Path

import cadquery as cq

OUT = Path(__file__).resolve().parent.parent
AXIS_X = 22.0
DRUM_Z = 4.6                    # motor wall is 4.0 thick: leaves 0.6

# GA25-370 datasheet: shaft 4, 3.5 across the flat, tip 11.5 from the motor face, flat 8 long, collar 7 x 2.5
SHAFT_D, SHAFT_FLAT, SHAFT_TIP, FLAT_LEN, COLLAR_D, COLLAR_L = 4.0, 3.5, 11.5, 8.0, 7.0, 2.5
BORE_D, BORE_FLAT = 4.15, 3.6   # same fit as the printed drum 07
BORE_DEPTH = SHAFT_TIP - DRUM_Z   # the shaft tip stops the drum at the right gap

CORD_D, TRAVEL, DEAD_TURNS, PITCH = 1.0, 346.0, 5, 1.05   # thickest cord, one layer; PITCH = 5 % slack between turns
STRETCH = 5.0                   # drum and support are this much longer than parts 07 / 08, so a 1 mm cord fits
FLAT_END = 15.0 + STRETCH       # rope area: 2 ... FLAT_END on the drum
HOLE_EXIT = FLAT_END - 0.7      # where the cord comes out of the drum

BRG_ID, BRG_OD, BRG_W, BRG_Z = 8.0, 16.0, 5.0, 27.2 + STRETCH   # 688ZZ, inner face flush with the inside of the support wall
JOURNAL_D, POCKET_D = 7.95, 16.15
RING_D, RING_Z = 9.4, BRG_Z - 0.2      # raised ring: touches only the inner ring of the bearing, 0.2 end play
JOURNAL_END = BRG_Z + 5.8
LIP_BORE, LIP_T, POCKET_DEPTH = 14.0, 1.2, 5.1


def d_bore(d, flat, depth):
    """D-shaped bore cutter from Z = 0 upward, flat on the +Y side."""
    r = d / 2
    return cq.Workplane("XY").circle(r).extrude(depth).cut(
        cq.Workplane("XY").box(2 * d, d, 3 * depth).translate((0, flat - r + d / 2, 0)))


def tube(p0, p1, d):
    """Cylinder of diameter d from point p0 to point p1."""
    v = cq.Vector(*p1) - cq.Vector(*p0)
    return cq.Workplane(obj=cq.Solid.makeCylinder(d / 2, v.Length, cq.Vector(*p0), v))


def drum():
    """Rope drum 07C in its own frame: flange, 18 mm rope area, cone, flange, raised ring, 8 mm journal."""
    ring, end, e = RING_Z - DRUM_Z, JOURNAL_END - DRUM_Z, FLAT_END
    j, c = JOURNAL_D / 2, 0.6
    prof = [(0, 0), (10, 0), (10, 2), (5, 2), (5, e), (10, e + 5), (10, e + 7), (RING_D / 2, e + 7), (RING_D / 2, ring), (j, ring),
            (j, end - c), (j - c, end), (0, end)]
    s = cq.Workplane("XZ").polyline(prof).close().revolve(360, (0, 0, 0), (0, 1, 0))
    s = s.cut(d_bore(BORE_D, BORE_FLAT, BORE_DEPTH))
    s = s.cut(tube((0, 1, 4.5), (0, 6, 4.5), 2.5))                       # optional M3 x 3 grub screw, on the shaft's flat
    s = s.cut(tube((1.5, 0, e + 3.7), (11, 0, e + 3.7), 5.0))               # knot pocket, open at the rim
    s = s.cut(tube((6.6, 0, HOLE_EXIT - 2.32), (2.4, 0, HOLE_EXIT + 3.78), 2.0))               # rope hole from the rope area into the pocket
    return s


def support():
    """Outboard support 08C: the original part 08, foot lengthened by STRETCH, with a bearing pocket and an outer lip."""
    old = cq.importers.importStep(str(OUT / "STEP" / "drum_outboard_support.step"))
    below = cq.Workplane("XY").box(200, 200, 100, centered=(True, True, False)).translate((0, 0, -78))        # Z < 22: bolt end
    s = old.intersect(below).union(old.cut(below).translate((0, 0, STRETCH)))
    s = s.union(cq.Workplane("XY").box(4, 64, STRETCH, centered=False).translate((0, -30, 22)))
    z_out = BRG_Z + POCKET_DEPTH + LIP_T
    at = lambda z: cq.Workplane("XY", origin=(AXIS_X, 0, z))
    s = s.union(at(BRG_Z).circle(11.5).extrude(z_out - BRG_Z))
    s = s.cut(at(BRG_Z - 1).circle(POCKET_D / 2).extrude(POCKET_DEPTH + 1))
    s = s.cut(at(BRG_Z).circle(LIP_BORE / 2).extrude(20))
    return s.cut(at(BRG_Z).circle(POCKET_D / 2 + 0.4).workplane(offset=0.4).circle(POCKET_D / 2).loft())   # lead-in


def fit_test():
    """Three upright pockets on one foot and three pins with D-bores, each printed the same way up as the real part.
    1, 2 or 3 dots; two dots = the sizes used in 07C and 08C."""
    wall, h = POCKET_DEPTH + LIP_T, 13.0
    s = cq.Workplane("XY").box(64, 14, 2, centered=(True, False, False)).translate((0, -14, 0))
    pins = []
    for i, k in enumerate((-0.1, 0.0, 0.1)):
        x = (i - 1) * 21.0
        at = lambda y: cq.Workplane("XZ", origin=(x, y, h))              # extrudes toward -Y
        s = s.union(at(0).circle(10.5).extrude(wall)).union(
            cq.Workplane("XY").box(21, wall, h, centered=(True, False, False)).translate((x, -wall, 0)))
        s = s.cut(at(0).circle((POCKET_D + k) / 2).extrude(POCKET_DEPTH)).cut(at(1).circle(LIP_BORE / 2).extrude(9))
        q = cq.Workplane("XY").circle(8).extrude(2).union(cq.Workplane("XY").circle((JOURNAL_D + k) / 2).extrude(8.5))
        q = q.cut(d_bore(BORE_D + k, BORE_FLAT + k, BORE_DEPTH)).translate((x, 12, 0))
        for n in range(i + 1):
            dx = (n - i / 2) * 2.6
            s = s.cut(cq.Workplane("XY", origin=(x + dx, -10.5, 1.0)).circle(0.8).extrude(3))
            q = q.cut(cq.Workplane("XY", origin=(x + dx, 18.0, 1.2)).circle(0.7).extrude(0.9))
        pins.append(q)
    for q in pins:
        s = s.union(q)
    return s


def motor():
    """Motor front end from the datasheet: gearbox, collar and D-shaft."""
    s = cq.Workplane("XY").circle(12.5).extrude(-21).union(cq.Workplane("XY").circle(COLLAR_D / 2).extrude(COLLAR_L))
    flat = cq.Workplane("XY").box(8, 4, FLAT_LEN).translate((0, SHAFT_FLAT - SHAFT_D / 2 + 2, SHAFT_TIP - FLAT_LEN / 2))
    return s.union(cq.Workplane("XY").circle(SHAFT_D / 2).extrude(SHAFT_TIP).cut(flat)).translate((AXIS_X, 0, 0))


def ring(ri, ro):
    """One ring of the bearing in the assembly frame."""
    return cq.Workplane("XY", origin=(AXIS_X, 0, BRG_Z)).circle(ro).circle(ri).extrude(BRG_W)


def save(part, name, step):
    """Writes the print-ready STL and the STEP, and checks that the STL is watertight. Returns its size."""
    cq.exporters.export(step, str(OUT / "STEP" / f"{name}.step"))
    f = OUT / f"{name}.stl"
    cq.exporters.export(part, str(f), tolerance=0.01, angularTolerance=0.12)
    if f.read_bytes()[:5] == b"solid":                                  # CadQuery writes ASCII: convert to binary
        num = [tuple(map(float, l.split()[-3:])) for l in f.read_text().splitlines() if "vertex" in l or "facet normal" in l]
        tri = [num[i:i + 4] for i in range(0, len(num), 4)]
        f.write_bytes(b"Crane Overload option C".ljust(80, b" ") + struct.pack("<I", len(tri)) +
                      b"".join(struct.pack("<12fH", *t[0], *t[1], *t[2], *t[3], 0) for t in tri))
    b = f.read_bytes()
    edges, pts = {}, []
    for i in range(struct.unpack_from("<I", b, 80)[0]):
        v = struct.unpack_from("<9f", b, 84 + 50 * i + 12)
        p = [tuple(round(c, 4) for c in v[k:k + 3]) for k in (0, 3, 6)]
        pts += p
        for a, c in ((0, 1), (1, 2), (2, 0)):
            edges[p[a], p[c]] = edges.get((p[a], p[c]), 0) + 1
    ok = all(edges.get((c, a), 0) == n for (a, c), n in edges.items())
    lo, hi = [min(c) for c in zip(*pts)], [max(c) for c in zip(*pts)]
    print(f"{name}: {' x '.join(f'{h - l:.1f}' for l, h in zip(lo, hi))}, solids {part.solids().size()}, watertight {ok}")
    assert ok and abs(lo[2]) < 1e-3


def main():
    """Builds, exports and checks all option C parts (the 3D page uses 08C in the assembly frame, from its STEP)."""
    d, s, t = drum(), support(), fit_test()
    save(d, "07C_rope_drum_688zz", d)
    save(s.translate((0, -2, -25)).rotate((0, 0, 0), (0, 1, 0), -90), "08C_drum_support_688zz", s)
    save(t, "09C_fit_test_PRINT_FIRST", t)
    base = cq.importers.importStep(str(OUT / "STEP" / "motor_bracket_base.step"))
    fixed = {"motor bracket 06": base, "support 08C": s, "bearing outer ring": ring(7.0, 8.0)}
    dist = lambda a, b: a.val().distance(b.val())
    hit = lambda a, b: sum(x.Volume() for x in a.intersect(b).solids().vals())
    for a in range(0, 360, 45):                                          # a full turn, in case the pocket could catch
        q = d.rotate((0, 0, 0), (0, 0, 1), a).translate((AXIS_X, 0, DRUM_Z))
        for n, f in fixed.items():
            g, v = dist(q, f), hit(q, f)
            if a == 0:
                print(f"drum to {n}: {g:.2f} mm")
            assert v < 1e-6 and g > 0.3, (a, n, g, v)
    q, m, inner = d.translate((AXIS_X, 0, DRUM_Z)), motor(), ring(4.0, 4.95)
    print(f"drum over shaft: overlap {hit(q, m):.4f} mm3; drum to inner ring: {dist(q, inner):.3f} mm, overlap {hit(q, inner):.4f}")
    print(f"motor to bracket: overlap {hit(m, base):.4f}; bearing to support: overlap {hit(ring(7.0, 8.0), s):.4f}; support to bracket: overlap {hit(s, base):.4f}")
    turns = DEAD_TURNS + TRAVEL / (math.pi * (10 + CORD_D))
    need, room = turns * PITCH, HOLE_EXIT - (2 + CORD_D / 2)
    print(f"{CORD_D} mm cord: {turns:.1f} turns need {need:.1f} mm, room {room:.1f} mm")
    assert need < room
    print(f"support to motor bracket bolts etc: volume old/new {cq.importers.importStep(str(OUT / 'STEP' / 'drum_outboard_support.step')).val().Volume():.0f} / {s.val().Volume():.0f} mm3")
    assert max(hit(q, m), hit(q, inner), hit(m, base), hit(ring(7.0, 8.0), s), hit(s, base)) < 1e-3


if __name__ == "__main__":
    main()
