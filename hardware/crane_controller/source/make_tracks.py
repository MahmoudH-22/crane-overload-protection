"""Writes ../tracks-1to1.pdf: the copper in black on white at real size, for a workshop that asks for a track PDF.

Run with KiCad 10's own Python:  "%LOCALAPPDATA%/Programs/KiCad/10.0/bin/python.exe" make_tracks.py
A4 landscape, page 1 top copper, page 2 bottom copper. Each page is seen from its own side, so the bottom is mirrored.
"""
import os
import sys

import pcbnew

import make_drawing as md

PAGE_W, PAGE_H = 297, 210


def copper(layer):
    """@param layer Copper layer.  @return SVG of the tracks, pads and vias in black, holes in white."""
    ink, drill = [], []
    for p in md.BOARD.GetPads():
        bare = p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH
        if not bare:
            ink.append(md.shape(p, layer))
        drill.append((p.GetPosition(), p.GetDrillSize().x, bare))
    for t in md.BOARD.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            ink.append(md.shape(t, layer))
            drill.append((t.GetPosition(), t.GetDrillValue(), False))
        elif t.GetLayer() == layer:
            ink.append(md.shape(t, layer))
    out = [md.fill(d, "#000") for d in ink]
    for at, size, bare in drill:
        x, y = md.pg(*md.pos(at))
        edge = ' stroke="#000" stroke-width="0.1"' if bare else ""
        out.append(f'<circle cx="{x:.3f}" cy="{y:.3f}" r="{pcbnew.ToMM(size) / 2:.3f}" fill="#fff"{edge}/>')
    return "".join(out) + md.outline()


def page(layer, title, mirror):
    """@param layer Copper layer.  @param title Text.  @param mirror True to draw it as seen from below.
    @return One A4 page."""
    body = copper(layer)
    if mirror:
        body = f'<g transform="translate({PAGE_W} 0) scale(-1 1)">{body}</g>'
    x0, x1, y0, y1 = md.X0, md.X0 + md.W, md.Y0, md.Y0 + md.H
    marks = [md.text(x0, y0 - 8, title, 4, "start", "#000", True, halo=False)]
    for a, b, c, d in ((x0, y1 + 8, x1, y1 + 8), (x0, y1 + 5, x0, y1 + 10), (x1, y1 + 5, x1, y1 + 10),
                       (x1 + 8, y0, x1 + 8, y1), (x1 + 5, y0, x1 + 10, y0), (x1 + 5, y1, x1 + 10, y1)):
        marks.append(md.line(a, b, c, d, "#000", 0.2))
    marks += [md.text((x0 + x1) / 2, y1 + 12, f"{md.num(md.W)} mm", 4, colour="#000", halo=False),
              md.text(x1 + 12, (y0 + y1) / 2, f"{md.num(md.H)} mm", 4, colour="#000", turn=-90, halo=False),
              md.text(x0, y1 + 20, "Real size (1:1): print at 100 %. Black = copper.", 3.2, "start", "#000",
                      halo=False)]
    return f'<svg viewBox="0 0 {PAGE_W} {PAGE_H - 0.1}">{body}{"".join(marks)}</svg>'


def main():
    """Writes the PDF.  @return None."""
    md.S, md.X0, md.Y0 = 1.0, (PAGE_W - md.W) / 2, (PAGE_H - md.H) / 2
    md.to_pdf([page(md.TOP, "TOP COPPER (parts side), seen from the top", False),
               page(md.BOTTOM, "BOTTOM COPPER, seen from the bottom", True)], PAGE_W, PAGE_H,
              md.OUT / "tracks-1to1.pdf")
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
