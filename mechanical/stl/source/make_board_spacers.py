"""Printed spacers and insulating washers for the controller board (plain Python, no packages needed).

Run: python make_board_spacers.py     Writes ../10_board_spacers.stl: 4 of each part + 1 spare, ready to print.
Sizes in mm. Distances on the board were measured in one_side/crane_controller_1side.kicad_pcb.
"""
import math
import struct
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "10_board_spacers.stl"
STEPS = 96
# name: (outside d, hole d, height, flat distance from the axis, height of the part with the flat), 5 pieces each.
# Board spacer: nearest other copper is 4.8 from the hole centre. L298N spacer: the flat leaves room for jumper W12,
# whose axis is 2.8 from hole H6. Washer: covers the 12 V tracks 2.5 from holes H5 and H6 under the screw head.
PARTS = {"board spacer": (8.0, 3.4, 10.0, None, 0.0), "L298N spacer": (7.0, 3.4, 8.0, 2.3, 2.6),
         "insulating washer": (9.0, 3.4, 1.2, None, 0.0)}


def ring(outer, hole, height, flat, notch, x, y):
    """One piece standing on the bed, its flat at the top so nothing overhangs.

    @param outer, hole, height Sizes.  @param flat Distance of the flat or None.  @param notch Height of the flat.
    @param x, y Place on the bed.  @return Triangles.
    """
    columns = []
    for i in range(STEPS):
        a = 2 * math.pi * i / STEPS
        c, s, big, small = math.cos(a), math.sin(a), outer / 2, hole / 2
        cut = min(big, flat / c) if flat and c > 1e-6 else big
        columns.append([(round(x + r * c, 5), round(y + r * s, 5), z) for r, z in (
            (small, 0.0), (big, 0.0), (big, height - notch), (cut, height - notch), (cut, height), (small, height))])
    out = []
    for i in range(STEPS):
        p, q = columns[i], columns[(i + 1) % STEPS]
        for k in range(6):
            m = (k + 1) % 6
            for t in ((p[k], q[k], q[m]), (p[k], q[m], p[m])):
                if len(set(t)) == 3:
                    out.append(t)
    return out


def check(triangles):
    """@param triangles Triangles.  @return Volume in mm3; stops when the surface is not closed."""
    edges = {}
    volume = 0.0
    for a, b, c in triangles:
        for e in ((a, b), (b, c), (c, a)):
            edges[e] = edges.get(e, 0) + 1
        volume += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0])
                   + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6
    assert all(n == 1 and edges.get((b, a)) == 1 for (a, b), n in edges.items()), "surface not closed"
    assert volume > 0, "inside out"
    return volume


def main():
    """Writes the STL and prints the sizes.  @return None."""
    everything = []
    for row, (name, size) in enumerate(PARTS.items()):
        pieces = [ring(*size, 6 + 13 * i, 6 + 13 * row) for i in range(5)]
        print(f"{name}: {size[0]} x {size[2]}, hole {size[1]}, {check(pieces[0]):.0f} mm3")
        everything += [t for p in pieces for t in p]
    check(everything)
    with OUT.open("wb") as f:
        f.write(b"controller board spacers".ljust(80) + struct.pack("<I", len(everything)))
        for a, b, c in everything:
            u, v = [b[i] - a[i] for i in range(3)], [c[i] - a[i] for i in range(3)]
            n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
            size = math.sqrt(sum(w * w for w in n)) or 1
            f.write(struct.pack("<12fH", *(w / size for w in n), *a, *b, *c, 0))
    print("wrote", OUT.name, len(everything), "triangles")


if __name__ == "__main__":
    main()
