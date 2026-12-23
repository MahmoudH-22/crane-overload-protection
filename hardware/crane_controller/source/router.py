"""Small two-layer grid router for make_board.py (KiCad has no autorouter of its own).

Every net is routed on a 0.25 mm grid with A* (router_search.cpp, built with g++ at each run). A net can be split into
branches that meet only at a pad they share (GND). When a branch finds no free way it goes over other tracks at a high
price, and those are taken out and routed again. Several random orders are tried; the shortest result with the fewest
vias is kept.
"""
import ctypes
import math
import random
import shutil
import subprocess
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pcbnew

G = 0.25                       # grid (mm)
RULE = 0.3                     # copper to copper that KiCad checks (mm)
CLEAR = 0.35                   # what the router keeps: pads are off the grid by up to 0.18 mm
EDGE = 0.6                     # copper to the board edge (mm)
HOLE_CLEAR = 0.5               # copper to a hole without copper (mm)
TRACK = 0.4                    # signal track (mm)
VIA, VIA_DRILL = 1.0, 0.5
VIA_COST, BOTTOM_COST, RIP_COST = 30.0, 1.25, 40.0
MEET = 3.0                     # branches of one net may touch this close to the pad they share (mm)


class Grid:
    """Obstacles and tracks of the board, in board millimetres."""

    def __init__(self, board, size, antenna, split):
        """@param board Placed board.  @param size (ox, oy, w, h) mm.  @param antenna Forbidden rectangle.
        @param split {net: [(width, "pad names")]}, "*" = every pad not named."""
        self.ox, self.oy, self.w, self.h = size
        self.nx, self.ny = int(self.w / G) + 1, int(self.h / G) + 1
        self.xs, self.ys = np.meshgrid(np.arange(self.nx) * G, np.arange(self.ny) * G)
        self.antenna = antenna
        self.pads = []                               # (branches, x, y, half width, half height, corner radius, copper)
        self.by_net, self.net, self.width = {}, {}, {}      # per branch: pads, net, track width
        self.sense = set()                           # resistor pads: no motor current, so a thin track will do
        for fp in board.GetFootprints():
            for p in fp.Pads():
                x, y = self.mm(p.GetPosition())
                b = p.GetBoundingBox()
                hw, hh = pcbnew.ToMM(b.GetWidth()) / 2, pcbnew.ToMM(b.GetHeight()) / 2
                copper = p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH
                r = 0.0 if p.GetShape() in (pcbnew.PAD_SHAPE_RECT, pcbnew.PAD_SHAPE_ROUNDRECT) else min(hw, hh)
                net = p.GetNetname()
                pin, parts = f"{fp.GetReference()}.{p.GetNumber()}", split.get(net, [(None, "*")] if net else [])
                named = {n for _, pins in parts for n in pins.split()}
                mine = []
                for i, (width, pins) in enumerate(parts):
                    if pin in pins.split() or "*" in pins.split() and pin not in named:
                        mine.append(f"{net}:{i}" if net in split else net)
                        self.by_net.setdefault(mine[-1], []).append((x, y))
                        self.net[mine[-1]], self.width[mine[-1]] = net, width
                self.pads.append((mine, x, y, hw, hh, r, copper))
                if net:
                    if fp.GetReference()[0] == "R":
                        self.sense.add((x, y))
        self.cache = {}

    def meet(self, a, b):
        """@param a, b Branches.  @return Pads they share."""
        return [p for p in self.by_net[a] if p in self.by_net[b]] if self.net[a] == self.net[b] else []

    def mm(self, p):
        """@param p KiCad point.  @return Board (x, y) in mm."""
        return pcbnew.ToMM(p.x) - self.ox, pcbnew.ToMM(p.y) - self.oy

    def stamp(self, mask, a, b, reach, value=True):
        """Marks the cells closer than reach to a segment.

        @param mask Array (changed in place).  @param a, b End points.  @param reach Distance (mm).
        @param value True / False to set, or a number to add.  @return None.
        """
        (x0, y0), (x1, y1) = a, b
        i0, i1 = max(0, int((min(x0, x1) - reach) / G)), int((max(x0, x1) + reach) / G) + 2
        j0, j1 = max(0, int((min(y0, y1) - reach) / G)), int((max(y0, y1) + reach) / G) + 2
        xs, ys = self.xs[j0:j1, i0:i1], self.ys[j0:j1, i0:i1]
        dx, dy = x1 - x0, y1 - y0
        n = dx * dx + dy * dy
        t = np.clip(((xs - x0) * dx + (ys - y0) * dy) / n, 0, 1) if n else 0.0
        near = (xs - x0 - t * dx) ** 2 + (ys - y0 - t * dy) ** 2 < (reach - 1e-6) ** 2
        if isinstance(value, bool):
            mask[j0:j1, i0:i1][near] = value
        else:
            mask[j0:j1, i0:i1] += near * value

    def fixed(self, net, half):
        """Cells a track (or via) of this half width can't use because of pads, holes, the edge or the antenna.

        @param net Net name.  @param half Half width (mm).  @return Boolean array.
        """
        key = (net, half)
        if key not in self.cache:
            e = half + EDGE
            m = (self.xs < e) | (self.ys < e) | (self.xs > self.w - e) | (self.ys > self.h - e)
            x0, y0, x1, y1 = self.antenna
            m |= (self.xs > x0 - half) & (self.xs < x1 + half) & (self.ys > y0 - half) & (self.ys < y1 + half)
            for names, x, y, hw, hh, r, copper in self.pads:
                if net in names:
                    continue
                reach = r + half + (CLEAR if copper else HOLE_CLEAR)
                fx, fy = hw - r, hh - r
                j0, i0 = max(0, int((y - fy - reach) / G)), max(0, int((x - fx - reach) / G))
                box = (slice(j0, int((y + fy + reach) / G) + 2), slice(i0, int((x + fx + reach) / G) + 2))
                dx, dy = np.maximum(abs(self.xs[box] - x) - fx, 0), np.maximum(abs(self.ys[box] - y) - fy, 0)
                m[box] |= dx * dx + dy * dy < (reach - 1e-6) ** 2
            self.cache[key] = m
        return self.cache[key]


def maps(grid, net, width, done):
    """Free / blocked maps for one net.

    @param grid Grid.  @param net Net.  @param width Track width.  @param done {net: (segments, vias)}.
    @return (track blocked, via blocked, tracks of others per layer, others near a via).
    """
    half = width / 2
    soft = np.zeros((2, grid.ny, grid.nx), bool)
    soft_via = np.zeros((grid.ny, grid.nx), bool)
    for other, (segments, vias) in done.items():
        if other == net:
            continue
        shared = grid.meet(net, other)
        mine, mine_via = (np.zeros_like(soft), np.zeros_like(soft_via)) if shared else (soft, soft_via)
        for layer, a, b, w in segments:
            grid.stamp(mine[layer], a, b, w / 2 + half + CLEAR)
            grid.stamp(mine_via, a, b, w / 2 + VIA / 2 + CLEAR)
        for v in vias:
            for layer in (0, 1):
                grid.stamp(mine[layer], v, v, VIA / 2 + half + CLEAR)
            grid.stamp(mine_via, v, v, VIA + CLEAR)
        if shared:
            for p in shared:
                for layer in (0, 1):
                    grid.stamp(mine[layer], p, p, MEET, False)
            soft |= mine
            soft_via |= mine_via
    return grid.fixed(net, half), grid.fixed("", VIA / 2), soft, soft_via


def search(grid, starts, goal, m, history, rip):
    """A* from the net's copper to a pad.

    @param grid Grid.  @param starts [(layer, ix, iy)].  @param goal (ix, iy), any layer.  @param m maps().
    @param history Extra price per cell from earlier conflicts.  @param rip May cross other nets.  @return Path or None.
    """
    hard, hard_via, soft, soft_via = m
    nx, plane = grid.nx, grid.nx * grid.ny
    price = np.stack([np.ones(hard.shape), np.full(hard.shape, BOTTOM_COST)]) + history
    blocked = np.stack([hard, hard])
    if rip:
        price, via_blocked = price + soft * RIP_COST, hard_via
    else:
        blocked, via_blocked = blocked | soft, hard_via | soft_via
    price = np.ascontiguousarray(np.where(blocked, 0.0, price), np.float64)          # 0 = not allowed
    via_price = np.ascontiguousarray(np.where(via_blocked, 0.0, VIA_COST + soft_via * RIP_COST * 3), np.float64)
    cells = np.array(sorted({k * plane + y * nx + x for k, x, y in starts}), np.int32)
    out, total = np.empty(2 * plane, np.int32), ctypes.c_double()
    ints, doubles = ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_double)
    n = LIB.search(nx, grid.ny, price.ctypes.data_as(doubles), via_price.ctypes.data_as(doubles),
                   cells.ctypes.data_as(ints), len(cells), *goal, out.ctypes.data_as(ints), ctypes.byref(total))
    return [(c // plane, c % plane % nx, c % plane // nx) for c in out[:n].tolist()] or None


def library():
    """Builds router_search.cpp.  @return Path of the library."""
    dll = Path(tempfile.mkdtemp()) / "router_search.dll"
    subprocess.run([shutil.which("g++"), "-O2", "-std=c++17", "-shared", "-static", "-o", str(dll),
                    str(Path(__file__).with_name("router_search.cpp"))], check=True)
    return str(dll)


LIB = None


def load(dll):
    """Loads the search library in a worker process.  @param dll Its path.  @return None."""
    global LIB
    LIB = ctypes.CDLL(dll)


def cell(p):
    """@param p Board point.  @return Nearest grid cell."""
    return round(p[0] / G), round(p[1] / G)


def route_net(grid, net, width, done, history, rip):
    """Joins all pads of a net.  @param grid Grid.  @param net Net.  @param width Track width.  @param done Routed nets.
    @param history Price map.  @param rip May cross other nets.  @return (segments, vias) or None."""
    pads = grid.by_net[net]
    ready = {}
    pads = sorted(pads, key=lambda p: p in grid.sense)
    joined, todo = [pads[0]], pads[1:]
    cells = [(k, *cell(pads[0])) for k in (0, 1)]
    segments, vias = [], []
    while todo:
        goal = min(todo, key=lambda p: (width >= 1 and p in grid.sense) * 1000 +
                   min(abs(p[0] - c[1] * G) + abs(p[1] - c[2] * G) for c in cells))
        w = TRACK if width >= 1 and goal in grid.sense else width
        if w not in ready:
            ready[w] = maps(grid, net, w, done)
        path = search(grid, cells, cell(goal), ready[w], history, rip)
        if path is None:
            return None
        points = [(k, x * G, y * G) for k, x, y in path]
        for p in joined:                             # start exactly on the pad centre
            if cell(p) == path[0][1:]:
                points[0] = (points[0][0], *p)
        points[-1] = (points[-1][0], *goal)
        run = [points[0]]
        for a, b in zip(points, points[1:]):
            if a[0] != b[0]:
                at_pad = any(cell(p) == cell(a[1:]) for p in pads)
                if not at_pad:
                    vias.append(a[1:])
                run.append(b)
                continue
            segments.append((a[0], a[1:], b[1:], w))
        cells += path + [(1 - k, x, y) for k, x, y in path if (x, y) == cell(goal)]
        cells += [(k, *cell(goal)) for k in (0, 1)]
        joined.append(goal)
        todo.remove(goal)
    return merge(segments), vias


def merge(segments):
    """Joins grid steps in one line into long segments.  @param segments [(layer, a, b, width)].  @return Same."""
    out = []
    for s in segments:
        if out and out[-1][0] == s[0] and out[-1][2] == s[1] and out[-1][3] == s[3]:
            (x0, y0), (x1, y1), (x2, y2) = out[-1][1], s[1], s[2]
            cross = (x1 - x0) * (y2 - y1) - (y1 - y0) * (x2 - x1)
            if abs(cross) < 1e-9 and (x1 - x0) * (x2 - x1) + (y1 - y0) * (y2 - y1) > 0:
                out[-1] = (s[0], out[-1][1], s[2], s[3])
                continue
        out.append(s)
    return out


def conflicts(grid, net, result, done):
    """@param grid Grid.  @param net Net.  @param result Its new copper.  @param done Other nets.
    @return Nets closer than CLEAR to it."""
    hit = set()
    items = [(k, a, b, w) for k, a, b, w in result[0]] + [(k, v, v, VIA) for v in result[1] for k in (0, 1)]
    for other, (segments, vias) in done.items():
        if other == net:
            continue
        theirs = segments + [(k, v, v, VIA) for v in vias for k in (0, 1)]
        shared = grid.meet(net, other)
        if shared:                                   # only what lies away from the shared pad counts
            if any(k == j and math.dist(p, q) < (w + z) / 2 + CLEAR - 1e-6
                   for k, p, w in dots(items, shared) for j, q, z in dots(theirs, shared)):
                hit.add(other)
        elif any(k == j and gap(a, b, c, d) < (w + z) / 2 + CLEAR - 1e-6
                 for k, a, b, w in items for j, c, d, z in theirs):
            hit.add(other)
    return hit


def dots(items, shared):
    """@param items [(layer, a, b, width)].  @param shared Pads.
    @return [(layer, point, width)] every G, except near those pads."""
    out = []
    for k, a, b, w in items:
        n = max(1, round(math.dist(a, b) / G))
        spots = [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n + 1)]
        out += [(k, p, w) for p in spots if all(math.dist(p, q) >= MEET for q in shared)]
    return out


def gap(a, b, c, d):
    """Distance between two segments.  @param a, b First.  @param c, d Second.  @return mm."""
    def side(p, q, r):
        """@param p, q, r Points.  @return Signed area."""
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    def far(p, q, r):
        """@param p Point.  @param q, r Segment.  @return Distance."""
        dx, dy = r[0] - q[0], r[1] - q[1]
        n = dx * dx + dy * dy
        t = max(0, min(1, ((p[0] - q[0]) * dx + (p[1] - q[1]) * dy) / n)) if n else 0
        return math.hypot(p[0] - q[0] - t * dx, p[1] - q[1] - t * dy)

    if side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0:
        return 0.0
    return min(far(a, c, d), far(b, c, d), far(c, a, b), far(d, a, b))


def attempt(grid, widths, seed, until):
    """Routes every branch in one random order.

    @param grid Grid.  @param widths {net: track width}.  @param seed Random seed.  @param until Time to give up.
    @return {branch: (segments, vias)} or None.
    """
    rnd = random.Random(seed)
    width = {n: grid.width[n] or widths.get(n, TRACK) for n in grid.by_net}

    def span(n):
        """@param n Branch.  @return Half perimeter of its pads, shuffled a little."""
        xs, ys = zip(*grid.by_net[n])
        return (max(xs) - min(xs) + max(ys) - min(ys)) * (rnd.uniform(0.5, 1.5) if seed else 1)

    queue = sorted((n for n, p in grid.by_net.items() if len(p) > 1), key=lambda n: (-(width[n] >= 1), span(n)))
    done, history = {}, np.zeros((2, grid.ny, grid.nx))
    while queue:
        if time.time() > until:
            return None
        net = queue.pop(0)
        result = route_net(grid, net, width[net], done, history, False)
        if result is None:
            result = route_net(grid, net, width[net], done, history, True)
            if result is None:
                raise SystemExit(f"{net}: pads can't be reached at {width[net]} mm")
            for other in conflicts(grid, net, result, done):
                for k, a, b, w in done[other][0]:
                    grid.stamp(history[k], a, b, w / 2 + 0.3, 1.0)
                del done[other]
                queue.append(other)
        done[net] = result
    for _ in range(2):                               # again one by one, now that the final neighbours are known
        for net in sorted(done, key=lambda n: rnd.random()):
            result = route_net(grid, net, width[net], done, history * 0, False)
            if result and price({net: result}) < price({net: done[net]}):
                done[net] = result
    return done


def price(done):
    """@param done {branch: (segments, vias)}.  @return Track length in mm + 8 per via."""
    return sum(sum(math.dist(a, b) for _, a, b, _ in s) + 8 * len(v) for s, v in done.values())


def route(board, nets, widths, antenna, size, split, seconds=240, seeds=12, workers=4):
    """Routes every net and adds the copper to the board.

    @param board Placed board.  @param nets {name: net item}.  @param widths {net: track width}, others TRACK.
    @param antenna Rectangle without copper.  @param size (ox, oy, w, h).
    @param split {net: [(width, "pad names")]}: branches that meet only at a shared pad.  @param seconds Longest search.
    @param seeds Orders to try.  @param workers Processes.  @return None.
    """
    dll, start = library(), time.time()
    grid = Grid(board, size, antenna, split)
    with ProcessPoolExecutor(workers, initializer=load, initargs=(dll,)) as pool:
        jobs = [pool.submit(attempt, grid, widths, seed, start + seconds) for seed in range(seeds)]
        results = [j.result() for j in jobs]
    for seed, done in enumerate(results):
        vias = sum(len(v) for _, v in done.values()) if done else 0
        print(f"  order {seed}:", f"{vias} vias, price {price(done):.0f}" if done else "no result in time")
    best = min(filter(None, results), key=price, default=None)
    if best is None:
        raise SystemExit("router gave up")
    print(f"routed {len(best)} branches, {sum(len(v) for _, v in best.values())} vias")
    for name, (segments, spots) in best.items():
        net = nets[grid.net[name]]
        for k, a, b, w in segments:
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(point(grid, a))
            t.SetEnd(point(grid, b))
            t.SetWidth(pcbnew.FromMM(w))
            t.SetLayer(pcbnew.B_Cu if k else pcbnew.F_Cu)
            t.SetNet(net)
            board.Add(t)
        for v in spots:
            add_via(board, grid, v, net)


def point(grid, p):
    """@param grid Grid.  @param p Board point.  @return KiCad point."""
    return pcbnew.VECTOR2I(pcbnew.FromMM(p[0] + grid.ox), pcbnew.FromMM(p[1] + grid.oy))


def add_via(board, grid, p, net):
    """@param board Board.  @param grid Grid.  @param p Board point.  @param net Net item.  @return None."""
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(point(grid, p))
    v.SetWidth(pcbnew.FromMM(VIA))
    v.SetDrill(pcbnew.FromMM(VIA_DRILL))
    v.SetNet(net)
    board.Add(v)
