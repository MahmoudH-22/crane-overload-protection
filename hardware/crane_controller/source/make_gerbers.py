"""Makes the manufacturer's files from ../crane_controller.kicad_pcb and reads them back to check them.

Run with KiCad 10's own Python:  "%LOCALAPPDATA%/Programs/KiCad/10.0/bin/python.exe" make_gerbers.py
Writes ../gerber/ (Gerber X2 + Excellon drill), ../crane_controller-gerbers.zip (the file to upload) and
../print-1to1.pdf (the board at real size, to lay the parts on). Stops if KiCad's board check finds an error.
"""
import os
import re
import subprocess
import sys
import zipfile
from collections import Counter
from pathlib import Path

import pcbnew

OUT = Path(__file__).resolve().parent.parent
BOARD = OUT / "crane_controller.kicad_pcb"
FOLDER = OUT / "gerber"
CLI = Path(sys.executable).resolve().parent / "kicad-cli.exe"
LAYERS = {"F.Cu": "gtl", "B.Cu": "gbl", "F.Mask": "gts", "B.Mask": "gbs", "F.SilkS": "gto", "Edge.Cuts": "gm1"}


def cli(*args):
    """Runs kicad-cli pcb.  @param args Arguments.  @return None; stops on an error."""
    subprocess.run([str(CLI), "pcb", *map(str, args), str(BOARD)], check=True, stdout=subprocess.DEVNULL)


def export():
    """Writes every file.  @return The Gerber and drill files."""
    FOLDER.mkdir(exist_ok=True)
    cli("drc", "--severity-error", "--schematic-parity", "--exit-code-violations", "-o", FOLDER / "drc.rpt")
    (FOLDER / "drc.rpt").unlink()
    cli("export", "gerbers", "--layers", ",".join(LAYERS), "--subtract-soldermask", "-o", FOLDER)
    cli("export", "drill", "--format", "excellon", "--excellon-units", "mm", "--excellon-separate-th", "-o",
        str(FOLDER) + os.sep)
    cli("export", "pdf", "--mode-single", "--layers", "F.SilkS,F.Mask,F.Fab,Edge.Cuts", "--black-and-white",
        "--drill-shape-opt", "2", "-o", OUT / "print-1to1.pdf")
    files = sorted(p for p in FOLDER.iterdir() if p.suffix[1:] in {*LAYERS.values(), "drl"})
    with zipfile.ZipFile(OUT / "crane_controller-gerbers.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, p.name)
    return files


def drills(path):
    """@param path Excellon file (mm).  @return Counter of (diameter, x, y), y down as on the board."""
    tools, tool, hits = {}, None, Counter()
    for row in path.read_text().splitlines():
        if m := re.match(r"T(\d+)C([\d.]+)", row):
            tools[m[1]] = float(m[2])
        elif m := re.fullmatch(r"T(\d+)", row):
            tool = m[1]
        elif m := re.match(r"X(-?[\d.]+)Y(-?[\d.]+)", row):
            hits[(round(tools[tool], 2), round(float(m[1]), 2), round(-float(m[2]), 2))] += 1
    return hits


def flashes(path):
    """@param path Gerber file (mm, 4.6).  @return (set of flashed points, extent of all points), y down."""
    text = path.read_text()
    assert "%MOMM*%" in text and "%FSLAX46Y46*%" in text, path.name
    x = y = 0
    spots, xs, ys = set(), [], []
    for m in re.finditer(r"^(?:X(-?\d+))?(?:Y(-?\d+))?(?:I-?\d+)?(?:J-?\d+)?D0([123])\*", text, re.M):
        x, y = int(m[1]) if m[1] else x, int(m[2]) if m[2] else y
        p = (round(x / 1e6, 2), round(-y / 1e6, 2))
        xs.append(p[0])
        ys.append(p[1])
        if m[3] == "3":
            spots.add(p)
    return spots, (min(xs), min(ys), max(xs), max(ys))


def check(files):
    """Compares the written files with the board.  @param files Files.  @return Problems."""
    board, bad = pcbnew.LoadBoard(str(BOARD)), []

    def mm(v):
        """@param v KiCad units.  @return mm, 2 decimals."""
        return round(pcbnew.ToMM(v), 2)

    plated, bare, copper = Counter(), Counter(), set()
    for p in board.GetPads():
        at = (mm(p.GetPosition().x), mm(p.GetPosition().y))
        npth = p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH
        if p.GetDrillSize().x:
            (bare if npth else plated)[(mm(p.GetDrillSize().x), *at)] += 1
        if not npth:
            copper.add(at)
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            at = (mm(t.GetPosition().x), mm(t.GetPosition().y))
            plated[(mm(t.GetDrillValue()), *at)] += 1
            copper.add(at)
    by = {p.suffix[1:] if p.suffix != ".drl" else p.stem.rsplit("-", 1)[1]: p for p in files}
    if set(by) != {*LAYERS.values(), "PTH", "NPTH"}:
        return [f"files: {sorted(by)}"]
    for name, want in (("PTH", plated), ("NPTH", bare)):
        got = drills(by[name])
        print(f"{name}: {sum(got.values())} holes", dict(sorted(Counter(k[0] for k in got.elements()).items())))
        if got != want:
            bad.append(f"{name} holes differ: {list(((got - want) + (want - got)))[:5]}")
    for name in ("gtl", "gbl"):
        missing = copper - flashes(by[name])[0]
        print(f"{name}: {len(copper)} pads + vias expected, {len(missing)} not flashed at their centre")
        if missing:
            bad.append(f"{name} misses {sorted(missing)[:5]}")
    x0, y0, x1, y1 = flashes(by["gm1"])[1]
    print(f"outline {x1 - x0:g} x {y1 - y0:g} mm")
    if (round(x1 - x0, 2), round(y1 - y0, 2)) != (120, 90):
        bad.append("outline size")
    return bad


def main():
    """Exports and checks.  @return None (exit code 1 on a problem)."""
    files = export()
    bad = check(files)
    print("\n".join("PROBLEM " + b for b in bad) or f"all checks passed, {len(files)} files")
    sys.stdout.flush()
    os._exit(1 if bad else 0)


if __name__ == "__main__":
    main()
