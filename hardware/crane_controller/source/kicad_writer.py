"""Small writer for KiCad 8+ schematics (.kicad_sch) and symbol libraries (.kicad_sym).

Coordinates are in grid units U = 2.54 mm, y down (as on the sheet). Symbols are never rotated: each direction has its
own library symbol, so a pin always lands on symbol origin + pin offset.
"""
import uuid

U = 2.54
SHEET = "crane_controller"
NS = uuid.UUID("6f1c0a52-0d3b-4a8e-9a51-2b7c1d9e4f10")


def q(s):
    """Quotes a string for an S-expression.  @param s Text.  @return Quoted text."""
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def mm(v):
    """Grid units to a millimetre number.  @param v Units.  @return Text such as 12.7."""
    return f"{round(v * U, 4):g}"


def effects(size=1.27, justify="", bold=False, hide=False):
    """Text effects expression.  @param size Height (mm).  @param justify KiCad justify words.  @param bold Bold.
    @param hide Hidden text.  @return S-expression."""
    j = f" (justify {justify})" if justify else ""
    return f'(effects (font (size {size} {size}){" (bold yes)" if bold else ""}){j}{" (hide yes)" if hide else ""})'


class Symbol:
    """A library symbol: pins [(number, name, type, x, y, side)] and body graphics, in units with y down."""

    def __init__(self, name, pins, graphics, ref_at, val_at, prefix, power=False, show_pins=False, pin_len=1.0,
                 ref_just="", val_just=""):
        """@param name Symbol name.  @param pins Pin list; side = the side the wire leaves (L R U D).
        @param graphics List of ("rect"|"line"|"arc"|"circle", ...).  @param ref_at, val_at Default text positions.
        @param prefix Reference prefix.  @param power Power symbol.  @param show_pins Show pin names and numbers.
        @param pin_len Pin length.  @param ref_just, val_just Text justification."""
        self.name, self.pins, self.graphics = name, pins, graphics
        self.ref_at, self.val_at, self.prefix, self.power = ref_at, val_at, prefix, power
        self.show_pins, self.pin_len, self.ref_just, self.val_just = show_pins, pin_len, ref_just, val_just

    def sexpr(self, lib=""):
        """Library definition.  @param lib Library nickname prefix ("" inside a .kicad_sym).  @return S-expression."""
        full = f"{lib}:{self.name}" if lib else self.name
        hide = "" if self.show_pins else "(pin_numbers hide) "
        names = "(pin_names (offset 0.508))" if self.show_pins else "(pin_names (offset 0) hide)"
        out = [f'(symbol {q(full)} {"(power) " if self.power else ""}{hide}{names} '
               f'(exclude_from_sim no) (in_bom {"no" if self.power else "yes"}) (on_board yes)']
        for key, val, at, just, hidden in (("Reference", self.prefix, self.ref_at, self.ref_just, self.power),
                                           ("Value", self.name, self.val_at, self.val_just, False),
                                           ("Footprint", "", (0, 0), "", True), ("Datasheet", "", (0, 0), "", True),
                                           ("Description", "", (0, 0), "", True)):
            out.append(f'(property {q(key)} {q(val)} (at {mm(at[0])} {mm(-at[1])} 0) '
                       f'{effects(justify=just, hide=hidden)})')
        body = []
        for g in self.graphics:
            kind, pts, width, fill = g
            stroke = f"(stroke (width {width}) (type default)) (fill (type {fill}))"
            if kind == "rect":
                (x0, y0), (x1, y1) = pts
                body.append(f"(rectangle (start {mm(x0)} {mm(-y0)}) (end {mm(x1)} {mm(-y1)}) {stroke})")
            elif kind == "circle":
                (x, y), r = pts
                body.append(f"(circle (center {mm(x)} {mm(-y)}) (radius {mm(r)}) {stroke})")
            else:
                xy = " ".join(f"(xy {mm(x)} {mm(-y)})" for x, y in pts)
                body.append(f"(polyline (pts {xy}) {stroke})")
        out.append(f'(symbol {q(self.name + "_0_1")} ' + " ".join(body) + ")")
        angle = {"L": 0, "R": 180, "U": 270, "D": 90}      # from the wire end toward the body
        pins = [f'(pin {typ} line (at {mm(x)} {mm(-y)} {angle[side]}) (length {mm(self.pin_len)}) '
                f'(name {q(nm)} {effects()}) (number {q(num)} {effects(1.0)}))'
                for num, nm, typ, x, y, side in self.pins]
        out.append(f'(symbol {q(self.name + "_1_1")} ' + " ".join(pins) + "))")
        return "\n".join(out)


class Schematic:
    """Collects placed symbols, wires, labels and texts, and writes the KiCad files."""

    def __init__(self):
        """Empty sheet."""
        self.lib, self.items, self.refs, self._n, self.bom = {}, [], {}, 0, []
        self.root = str(uuid.uuid5(NS, "root"))

    def uid(self):
        """@return The next deterministic UUID, so regenerating gives the same file."""
        self._n += 1
        return str(uuid.uuid5(NS, str(self._n)))

    def place(self, sym, ref, value, x, y, footprint="", on_board=True, desc="", ref_at=None, val_at=None, bom=True):
        """Places a symbol.  @param sym Symbol.  @param ref, value Texts.  @param x, y Origin (units).
        @param footprint KiCad footprint.  @param on_board False = module or part that is not soldered to this PCB.
        @param desc Description for the BOM.  @param ref_at, val_at Text offsets instead of the symbol's defaults.
        @param bom Include in the bill of materials.  @return None."""
        self.lib[sym.name] = sym
        assert ref not in self.refs, f"duplicate reference {ref}"
        self.refs[ref] = (sym, x, y)
        yn = {True: "yes", False: "no"}
        in_bom = bom and not sym.power
        out = [f'(symbol (lib_id {q("crane:" + sym.name)}) (at {mm(x)} {mm(y)} 0) (unit 1) (exclude_from_sim no) '
               f'(in_bom {yn[in_bom]}) (on_board {yn[on_board]}) (dnp no) (uuid {q(self.uid())})']
        ra, va = ref_at or sym.ref_at, val_at or sym.val_at
        for key, val, at, just, hidden in (("Reference", ref, ra, sym.ref_just, sym.power),
                                           ("Value", value, va, sym.val_just, value == ""),
                                           ("Footprint", footprint, (0, 0), "", True),
                                           ("Datasheet", "", (0, 0), "", True), ("Description", desc, (0, 0), "", True)):
            out.append(f'(property {q(key)} {q(val)} (at {mm(x + at[0])} {mm(y + at[1])} 0) '
                       f'{effects(justify=just, hide=hidden)})')
        out += [f'(pin {q(p[0])} (uuid {q(self.uid())}))' for p in sym.pins]
        out.append(f'(instances (project {q(SHEET)} (path {q("/" + self.root)} (reference {q(ref)}) (unit 1)))))')
        self.items.append("\n".join(out))
        if in_bom:
            self.bom.append((ref, value, desc, footprint, on_board))

    def pin(self, ref, num):
        """Pin position.  @param ref Reference.  @param num Pin number.  @return (x, y, side) in units."""
        sym, x, y = self.refs[ref]
        p = next(p for p in sym.pins if p[0] == str(num))
        return x + p[3], y + p[4], p[5]

    def wire(self, *pts):
        """Wire through the given points.  @param pts (x, y) in units.  @return None."""
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            assert x0 == x1 or y0 == y1, "wires must be horizontal or vertical"
            self.items.append(f'(wire (pts (xy {mm(x0)} {mm(y0)}) (xy {mm(x1)} {mm(y1)})) '
                              f'(stroke (width 0) (type default)) (uuid {q(self.uid())}))')

    def junction(self, x, y):
        """Junction dot.  @param x, y Position.  @return None."""
        self.items.append(f'(junction (at {mm(x)} {mm(y)}) (diameter 0) (color 0 0 0 0) (uuid {q(self.uid())}))')

    def nc(self, ref, *nums):
        """No-connect crosses.  @param ref Reference.  @param nums Pin numbers.  @return None."""
        for n in nums:
            x, y, _ = self.pin(ref, n)
            self.items.append(f'(no_connect (at {mm(x)} {mm(y)}) (uuid {q(self.uid())}))')

    def label(self, name, x, y, left=False):
        """Net label sitting on a wire.  @param name Net.  @param x, y Position.  @param left Text runs to the left
        (for the right-hand end of a wire).  @return None."""
        self.items.append(f'(label {q(name)} (at {mm(x)} {mm(y)} {180 if left else 0}) (fields_autoplaced yes) '
                          f'{effects(justify="right bottom" if left else "left bottom")} (uuid {q(self.uid())}))')

    def text(self, s, x, y, size=1.27, bold=False):
        """Free text, left aligned.  @param s Text.  @param x, y Position.  @param size Height.  @param bold Bold.
        @return None."""
        self.items.append(f'(text {q(s)} (exclude_from_sim no) (at {mm(x)} {mm(y)} 0) '
                          f'{effects(size, "left bottom", bold)} (uuid {q(self.uid())}))')

    def frame(self, x0, y0, x1, y1, title):
        """Dashed block frame with a title.  @param x0, y0, x1, y1 Corners.  @param title Text.  @return None."""
        self.items.append(f'(rectangle (start {mm(x0)} {mm(y0)}) (end {mm(x1)} {mm(y1)}) '
                          f'(stroke (width 0.2) (type dash)) (fill (type none)) (uuid {q(self.uid())}))')
        if title:
            self.text(title, x0 + 1, y0 + 2, 2.2, True)

    def write(self, folder, title, rev, date, comments):
        """Writes the schematic and the symbol library.  @param folder Path.  @param title, rev, date, comments Title
        block.  @return None."""
        com = " ".join(f"(comment {i + 1} {q(c)})" for i, c in enumerate(comments))
        lib = "\n".join(s.sexpr("crane") for s in self.lib.values())
        (folder / f"{SHEET}.kicad_sch").write_text(
            f'(kicad_sch (version 20231120) (generator "eeschema") (generator_version "8.0")\n(uuid {q(self.root)})\n'
            f'(paper "A3")\n(title_block (title {q(title)}) (date {q(date)}) (rev {q(rev)}) {com})\n'
            f'(lib_symbols\n{lib}\n)\n' + "\n".join(self.items) +
            '\n(sheet_instances (path "/" (page "1")))\n)\n', encoding="utf-8", newline="\n")
        (folder / "crane.kicad_sym").write_text(
            '(kicad_symbol_lib (version 20231120) (generator "kicad_symbol_editor") (generator_version "8.0")\n' +
            "\n".join(s.sexpr() for s in self.lib.values()) + "\n)\n", encoding="utf-8", newline="\n")
