"""Checks ../crane_controller.kicad_sch without KiCad and draws it.

Reads the written file (not the generator's data), traces the nets, compares them with EXPECTED (typed from
docs/exp/01-07 and config.h), looks for open pins, bad pin combinations and overlapping texts, and writes
../pcb_schematic.svg / .png / .pdf.  Run:  python check_schematic.py   (exit code 1 if anything is wrong)
"""
import html
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
SCH = OUT / "crane_controller.kicad_sch"
sys.path.insert(0, str(HERE.parents[2] / "docs" / "wiring diagrams" / "source"))

EXPECTED = {
    "BAT_IN": "J1.1 D1.2", "BAT_PROT": "D1.1 F1.1", "FUSED": "F1.2 J2.1",
    "+12V": "J2.2 U6.1 J3.1", "+12V_MOT": "J3.2 J34.1 R4.1 U4.1", "VIN_7V5": "U6.3 U3.30",
    "+5V": "U3.27 C5.1 J7.1 U1.7 U2.8 C1.1 C2.1 R1.1 U7.5 J17.1 J18.1 J19.1 R12.1 R13.1 U5.S2 J25.2 J26.2 "
           "D2.2 D3.2 D4.2 J31.2",
    "GND": "J1.2 U6.2 U6.4 J34.2 R5.2 C5.2 R6.2 R14.2 U4.2 J7.2 U1.4 U2.4 U2.5 C1.2 C2.2 C3.2 R2.2 U3.4 U3.29 U7.4 "
           "R11.2 J17.4 J18.2 J19.2 J24.5 U5.S1 J25.1 J26.1 SW1.2 "
           "SW2.2 SW3.2 SW4.2 J30.2 J31.3",
    "ESTOP_A3": "R4.2 R5.1 U3.22",
    "IN1_D3": "U3.6 J14.1", "IN1_SW": "J14.2 R6.1 J15.2 U4.4", "IN2_D2": "U3.5 J15.3 U4.5",
    "ENA_D5": "U3.8 J15.1 R14.1 U4.3",
    "RG_A": "U1.1 RG1.1", "RG_B": "U1.8 RG1.2", "LC_S-": "J7.3 U1.2", "LC_S+": "J7.4 U1.3",
    "AMP_OUT": "U1.6 R3.1", "LOAD_A1": "R3.2 C3.1 U3.20",
    "REF_DIV": "R1.2 R2.1 U2.3", "REF_1V56": "U2.1 U2.2 U1.5", "U2B_OFF": "U2.7 U2.6",
    "BT_TX_D9": "U3.12 R10.1", "BT_RXD_3V3": "R10.2 R11.1 U7.2", "BT_RX_D8": "U3.11 U7.3",
    "TRIG_D4": "U3.7 J17.2", "ECHO_D11": "U3.14 J17.3", "IR_A2": "U3.21 J18.3",
    "ENCA_D7": "U3.10 J19.3 R12.2", "ENCB_D10": "U3.13 J19.4 R13.2",
    "D13": "U3.16 J24.1", "A0": "U3.19 J24.2", "A6": "U3.25 J24.3", "A7": "U3.26 J24.4",
    "SDA": "U3.23 U5.S3 J25.3 J26.3", "SCL": "U3.24 U5.S4 J25.4 J26.4",
    "LIFT_P0": "U5.4 SW1.1", "LOWER_P1": "U5.5 SW2.1", "RESET_P2": "U5.6 SW3.1", "MODE_P4": "U5.11 SW4.1",
    "GREEN_P5": "U5.12 R7.1", "AMBER_P6": "U5.13 R8.1", "RED_P7": "U5.14 R9.1",
    "LED_G": "R7.2 D2.1", "LED_A": "R8.2 D3.1", "LED_R": "R9.2 D4.1",
    "STOP_D12": "U3.15 J30.1", "BUZZ_D6": "U3.9 J31.1",
}
NOT_CONNECTED = "U3.1 U3.2 U3.3 U3.17 U3.18 U3.28 U4.6 U4.7 U4.8 U7.1 U7.6"


def parse(text):
    """S-expression parser.  @param text File text.  @return Nested lists; strings keep no quotes."""
    stack, cur = [], []
    for m in re.finditer(r'\(|\)|"((?:[^"\\]|\\.)*)"|[^\s()]+', text):
        t = m.group(0)
        if t == "(":
            stack.append(cur)
            cur = []
        elif t == ")":
            done, cur = cur, stack.pop()
            cur.append(done)
        elif t[0] == '"':
            cur.append(re.sub(r"\\(.)", lambda k: "\n" if k.group(1) == "n" else k.group(1), m.group(1)))
        else:
            cur.append(t)
    assert not stack, "unbalanced parentheses"
    return cur[0]


def kids(node, key):
    """@param node List node.  @param key Child name.  @return Every child list with that name."""
    return [k for k in node if isinstance(k, list) and k and k[0] == key]


def kid(node, *path):
    """@param node List node.  @param path Child names.  @return The first match down the path, or None."""
    for key in path:
        node = next(iter(kids(node, key)), None)
        if node is None:
            return None
    return node


def pt(node):
    """@param node (at x y ...) style node.  @return (x, y) rounded to 1 µm."""
    return round(float(node[1]), 3), round(float(node[2]), 3)


class Sheet:
    """The parsed schematic."""

    def __init__(self, path):
        """@param path .kicad_sch file."""
        self.tree = parse(path.read_text(encoding="utf-8"))
        self.lib = {n[1]: n for n in kids(kid(self.tree, "lib_symbols"), "symbol")}
        self.wires = [(pt(w[1][1]), pt(w[1][2])) for w in kids(self.tree, "wire")]
        self.labels = [(n[1], pt(kid(n, "at"))) for n in kids(self.tree, "label")]
        self.junctions = [pt(kid(n, "at")) for n in kids(self.tree, "junction")]
        self.ncs = [pt(kid(n, "at")) for n in kids(self.tree, "no_connect")]
        self.symbols = []
        for n in kids(self.tree, "symbol"):
            props = {p[1]: p for p in kids(n, "property")}
            lib, (x, y) = self.lib[kid(n, "lib_id")[1]], pt(kid(n, "at"))
            pins = {}
            for unit in kids(lib, "symbol"):
                for p in kids(unit, "pin"):
                    px, py = pt(kid(p, "at"))
                    pins[kid(p, "number")[1]] = ((round(x + px, 3), round(y - py, 3)), p[1], kid(p, "name")[1])
            assert set(pins) == {p[1] for p in kids(n, "pin")}, props["Reference"][2]
            self.symbols.append({"ref": props["Reference"][2], "value": props["Value"][2], "lib": lib, "at": (x, y),
                                 "pins": pins, "props": props, "power": kid(lib, "power") is not None})


def on_wire(p, w, inside=False):
    """@param p Point.  @param w Wire.  @param inside Only strictly between the ends.  @return True if p is on w."""
    (x0, y0), (x1, y1) = w
    hit = min(x0, x1) <= p[0] <= max(x0, x1) and min(y0, y1) <= p[1] <= max(y0, y1)
    return hit and not (inside and p in w)


def trace(sheet):
    """Connects pins, wires, labels and junctions as KiCad does.

    @param sheet Sheet.  @return (nets {name: set of "REF.pin"}, problems [text]).
    """
    parent, problems = {}, []

    def find(a):
        """@param a Node.  @return Its group's root."""
        parent.setdefault(a, a)
        while parent[a] != a:
            a = parent[a]
        return a

    def join(a, b):
        """@param a, b Nodes to connect.  @return None."""
        parent[find(a)] = find(b)

    for w in sheet.wires:
        join(("p", w[0]), ("p", w[1]))
    for j in sheet.junctions:
        hits = [w for w in sheet.wires if on_wire(j, w)]
        for w in hits:
            join(("p", j), ("p", w[0]))
    for name, at in sheet.labels:
        hits = [w for w in sheet.wires if on_wire(at, w)]
        if not hits:
            problems.append(f"label {name} is not on a wire")
        for w in hits:
            join(("n", name), ("p", w[0]))
    ends = [e for w in sheet.wires for e in w]
    pins = [(f'{s["ref"]}.{n}', p[0], s) for s in sheet.symbols for n, p in s["pins"].items()]
    for name, at, s in pins:
        find(("p", at))
        if s["power"] and s["value"] != "PWR_FLAG":
            join(("n", s["value"]), ("p", at))
    for at in {e for e in ends} | {p[1] for p in pins}:
        if at not in sheet.junctions and any(on_wire(at, w, True) for w in sheet.wires):
            problems.append(f"point {at} touches the middle of a wire without a junction")
        n = ends.count(at) + sum(p[1] == at for p in pins)
        if n >= 3 and at not in sheet.junctions:
            problems.append(f"{n} ends meet at {at} without a junction")
        if at in ends and n == 1 and not any(l[1] == at for l in sheet.labels):
            problems.append(f"wire ends in the air at {at}")
    groups = {}
    for name, at, s in pins:
        groups.setdefault(find(("p", at)), {"pins": set(), "nc": False, "types": []})
        g = groups[find(("p", at))]
        g["types"].append(s["pins"][name.split(".")[1]][1])
        g["nc"] |= at in sheet.ncs
        if not s["power"]:
            g["pins"].add(name)
    names = {}
    for name in {l[0] for l in sheet.labels} | {s["value"] for s in sheet.symbols if s["power"]} - {"PWR_FLAG"}:
        names.setdefault(find(("n", name)), []).append(name)
    nets = {}
    for root, g in groups.items():
        label = names.get(root, [])
        if len(label) > 1:
            problems.append(f"two names on one net: {label}")
        if g["nc"] and len(g["pins"]) != 1:
            problems.append(f"no-connect on a connected net {g['pins']}")
        if not g["nc"] and len(g["pins"]) < 2:
            problems.append(f"open pin {g['pins']}")
        if "power_in" in g["types"] and "power_out" not in g["types"]:
            problems.append(f"power net without a source: {label or g['pins']}")
        if sum(t in ("output", "power_out") for t in g["types"]) > 1:
            problems.append(f"two outputs on one net: {label or g['pins']}")
        nets[label[0] if label else "NC " + " ".join(sorted(g["pins"])) if g["nc"] else "~" + min(g["pins"])] = g["pins"]
    return nets, problems


def compare(nets):
    """Compares the traced nets with EXPECTED.  @param nets From trace().  @return Problems."""
    out = []
    want = {k: set(v.split()) for k, v in EXPECTED.items()}
    got = {frozenset(v) for k, v in nets.items() if not k.startswith("NC ")}
    for k, v in want.items():
        if frozenset(v) not in got:
            out.append(f"net {k}: expected {sorted(v)}, drawn {sorted(nets.get(k, []))}")
        if not k.startswith("RG_") and k not in nets:
            out.append(f"net name {k} missing")
    extra = got - {frozenset(v) for v in want.values()}
    out += [f"unexpected net {sorted(e)}" for e in extra]
    nc = {p for k, v in nets.items() if k.startswith("NC ") for p in v}
    if nc != set(NOT_CONNECTED.split()):
        out.append(f"no-connect pins differ: {sorted(nc ^ set(NOT_CONNECTED.split()))}")
    return out


# ------------------------------------------------------------------------------------------------ drawing
def check_footprints(sheet):
    """Checks that every footprint of our own library exists and has exactly the pads the symbol has pins.

    @param sheet Sheet.  @return Problems [text].
    """
    problems = []
    for sym in sheet.symbols:
        lib, _, name = sym["props"]["Footprint"][2].partition(":")
        if lib != "crane":
            continue
        path = OUT / "crane.pretty" / f"{name}.kicad_mod"
        if not path.exists():
            problems.append(f"{sym['ref']}: no footprint file {path.name}")
            continue
        pads = {p[1] for p in kids(parse(path.read_text(encoding="utf-8")), "pad")}
        if pads != set(sym["pins"]):
            problems.append(f"{sym['ref']}: pads {sorted(pads)} but pins {sorted(sym['pins'])}")
    return problems


def draw(sheet):
    """Draws the sheet as SVG (mm) and lists overlapping texts.

    @param sheet Sheet.  @return (svg text, overlap problems).
    """
    g, boxes = [], []

    def text(s, x, y, node, color, kind="", dx=0.0):
        """One text.  @param s Text.  @param x, y Anchor.  @param node Node with (effects).  @param color Colour.
        @param kind Vertical anchor "bottom" or "" (middle).  @param dx Extra x shift.  @return None."""
        eff = kid(node, "effects")
        size = float(kid(eff, "font", "size")[1])
        j = (kid(eff, "justify") or [""])[1:]
        anchor = "start" if "left" in j else "end" if "right" in j else "middle"
        bold = ' font-weight="bold"' if kid(eff, "font", "bold") else ""
        lines = s.split("\n")
        for k, ln in enumerate(lines):
            base = y - (0.25 * size if kind == "bottom" else -0.45 * size) - (len(lines) - 1 - k) * size * 1.65
            g.append(f'<text x="{x + dx:.2f}" y="{base:.2f}" font-size="{size * 1.35:.2f}" text-anchor="{anchor}" '
                     f'fill="{color}"{bold}>{html.escape(ln)}</text>')
            w = len(ln) * size * 0.86
            x0 = x + dx - {"start": 0, "end": w, "middle": w / 2}[anchor]
            boxes.append((x0, base - size, x0 + w, base + 0.05 * size, ln))

    for r in kids(sheet.tree, "rectangle"):
        (x0, y0), (x1, y1) = pt(kid(r, "start")), pt(kid(r, "end"))
        g.append(f'<rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" fill="none" stroke="#7a7aa8" '
                 f'stroke-width="0.25" stroke-dasharray="2 1.2"/>')
    for s in sheet.symbols:
        x, y = s["at"]
        names_on = "hide" not in (kid(s["lib"], "pin_names") or [])
        for unit in kids(s["lib"], "symbol"):
            for n in unit:
                if not isinstance(n, list) or n[0] not in ("rectangle", "polyline", "circle", "pin"):
                    continue
                if n[0] == "pin":
                    px, py = pt(kid(n, "at"))
                    ang, ln = int(float(kid(n, "at")[3])), float(kid(n, "length")[1])
                    ex, ey = {0: (ln, 0), 180: (-ln, 0), 90: (0, -ln), 270: (0, ln)}[ang]
                    x0, y0 = x + px, y - py
                    g.append(f'<path d="M{x0:.2f} {y0:.2f} l{ex:.2f} {ey:.2f}" class="b"/>')
                    if names_on:
                        d = 1 if ang == 0 else -1
                        text(kid(n, "name")[1], x0 + ex + d * 0.5, y0,
                             ["", ["effects", ["font", ["size", "1.27"]], ["justify", "left" if d > 0 else "right"]]],
                             "#006464")
                        g.append(f'<text x="{x0 + ex / 2:.2f}" y="{y0 - 0.35:.2f}" font-size="1.25" fill="#a00000" '
                                 f'text-anchor="middle">{kid(n, "number")[1]}</text>')
                    continue
                f = {"none": "none", "background": "#ffffc2", "outline": "#840000"}[kid(n, "fill", "type")[1]]
                if n[0] == "rectangle":
                    (x0, y0), (x1, y1) = pt(kid(n, "start")), pt(kid(n, "end"))
                    g.append(f'<rect x="{x + min(x0, x1):.2f}" y="{y - max(y0, y1):.2f}" width="{abs(x1 - x0):.2f}" '
                             f'height="{abs(y1 - y0):.2f}" class="b" style="fill:{f}"/>')
                elif n[0] == "circle":
                    cx, cy = pt(kid(n, "center"))
                    g.append(f'<circle cx="{x + cx:.2f}" cy="{y - cy:.2f}" r="{kid(n, "radius")[1]}" class="b"/>')
                else:
                    pts = " ".join(f"{x + a:.2f},{y - b:.2f}" for a, b in (pt(p) for p in kid(n, "pts")[1:]))
                    g.append(f'<polyline points="{pts}" class="b" style="fill:{f}"/>')
        for key in ("Reference", "Value"):
            p = s["props"][key]
            if not kid(p, "effects", "hide"):
                text(p[2], *pt(kid(p, "at")), p, "#006464" if key == "Reference" else "#333")
    for (x0, y0), (x1, y1) in sheet.wires:
        g.append(f'<path d="M{x0} {y0} L{x1} {y1}" stroke="#009600" stroke-width="0.2" fill="none"/>')
    for x, y in sheet.junctions:
        g.append(f'<circle cx="{x}" cy="{y}" r="0.5" fill="#009600"/>')
    for x, y in sheet.ncs:
        g.append(f'<path d="M{x - .7} {y - .7} l1.4 1.4 m0 -1.4 l-1.4 1.4" stroke="#0000c8" stroke-width="0.2"/>')
    for n in kids(sheet.tree, "label"):
        text(n[1], *pt(kid(n, "at")), n, "#111", "bottom")
    for n in kids(sheet.tree, "text"):
        if n[1]:
            text(n[1], *pt(kid(n, "at")), n, "#0000a0", "bottom")
    tb = kid(sheet.tree, "title_block")
    g.append('<rect x="10" y="10" width="400" height="277" class="b"/><rect x="302" y="255" width="108" height="32" '
             'class="b"/>')
    rows = [(kid(tb, "title")[1], 2.8), (f'Rev {kid(tb, "rev")[1]}   {kid(tb, "date")[1]}   A3', 2.2)]
    rows += [(c[2], 2.2) for c in kids(tb, "comment")]
    for k, (t, size) in enumerate(rows):
        g.append(f'<text x="305" y="{261.5 + 5.4 * k}" font-size="{size}" fill="#840000">{html.escape(t)}</text>')
    problems = []
    for i, a in enumerate(boxes):
        if a[0] < 10 or a[2] > 410:
            problems.append(f"text off the sheet: {a[4]}")
        for b in boxes[i + 1:]:
            if min(a[2], b[2]) - max(a[0], b[0]) > 0.3 and min(a[3], b[3]) - max(a[1], b[1]) > 0.2:
                problems.append(f"texts overlap: {a[4]!r} / {b[4]!r}")
        for w in sheet.wires:
            (x0, y0), (x1, y1) = w
            if (min(max(x0, x1), a[2]) - max(min(x0, x1), a[0]) >= 0 and
                    min(max(y0, y1), a[3] - 0.1) - max(min(y0, y1), a[1] + 0.1) >= 0):
                problems.append(f"wire through text {a[4]!r}")
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="420mm" height="297mm" viewBox="0 0 420 297" '
           'font-family="Segoe UI, Arial"><style>.b{fill:none;stroke:#840000;stroke-width:.25}</style>'
           '<rect width="420" height="297" fill="#fff"/>' + "\n".join(g) + "</svg>")
    return svg, problems


def write_pdf(svg_path, pdf_path):
    """Prints the SVG to an A3 PDF with a headless browser.  @param svg_path, pdf_path Files.  @return None."""
    from make_diagrams import BROWSERS
    browser = next((b for b in BROWSERS if b.exists()), None)
    if browser is None:
        print("no Edge / Chrome found: PDF not written")
        return
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        page, tmp = Path(d) / "p.html", Path(d) / "p.pdf"
        page.write_text("<style>@page{size:420mm 297mm;margin:0}body{margin:0}svg{display:block}</style>" +
                        svg_path.read_text(encoding="utf-8"), encoding="utf-8")
        subprocess.run([str(browser), "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                        f"--user-data-dir={Path(d) / 'profile'}", f"--print-to-pdf={tmp}", page.as_uri()],
                       check=True, capture_output=True, timeout=60)
        for _ in range(50):
            if tmp.exists() and tmp.stat().st_size:
                break
            time.sleep(0.2)
        pdf_path.write_bytes(tmp.read_bytes())
    print("wrote", pdf_path)


def main():
    """Runs the checks and writes the drawings.  @return Exit code."""
    sheet = Sheet(SCH)
    nets, problems = trace(sheet)
    problems += compare(nets) + check_footprints(sheet)
    svg, overlaps = draw(sheet)
    problems += overlaps
    svg_path = OUT / "pcb_schematic.svg"
    svg_path.write_text(svg, encoding="utf-8")
    if "--no-render" not in sys.argv:
        from make_diagrams import render_png
        render_png(svg_path, OUT / "pcb_schematic.png", 1588, 1123, px=4200)
        write_pdf(svg_path, OUT / "pcb_schematic.pdf")
    real = [k for k in nets if not k.startswith("NC ")]
    print(f"{sum(not s['power'] for s in sheet.symbols)} parts, {len(real)} nets, "
          f"{sum(len(nets[k]) for k in real)} connected pins, {len(sheet.ncs)} no-connects")
    print("\n".join("PROBLEM " + p for p in problems) or "all checks passed")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
