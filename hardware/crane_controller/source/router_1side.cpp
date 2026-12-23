/** One-sided router for make_board_1side.py: tracks on the solder side, straight wire jumpers on the parts side.
 *
 *  Usage: router_1side problem.txt result.txt [seeds] [threads] [seconds] [seconds to improve]. Build: g++ -O2 -std=c++17 -pthread
 *  Negotiated routing (nets may overlap at a growing price until no overlap is left), then every net is routed again
 *  on its own to save jumpers. Runs one attempt per seed and keeps the cheapest.
 */
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <fstream>
#include <iostream>
#include <mutex>
#include <queue>
#include <random>
#include <sstream>
#include <string>
#include <thread>
#include <vector>

/** A pad: centre, half size, corner radius (mm), copper or bare hole, net number (-1 = none). */
struct Pad { double x, y, hw, hh, r; bool copper; int net; };
/** Pads joined by one track tree. Groups of the same net meet only at a pad they share (GND star). */
struct Group { std::string name; int net; double width; std::vector<int> pads; };
/** Rectangle in mm. */
struct Rect { double x0, y0, x1, y1; };
/** Routed copper of a group: cells on the solder side, jumper cells, jumper ends, paths of (layer, cell). */
struct Route { std::vector<int> low, high, ends; std::vector<std::vector<int>> paths; double cost = 0; };

double W, H, G, CLEAR, EDGE, HOLE_CLEAR, LAND, WIRE_GAP, JUMP;
int NX, NY, N;
std::vector<Pad> pads;
std::vector<Group> groups;
std::vector<Rect> bodies, keepouts;
std::vector<double> widths;
std::chrono::steady_clock::time_point stopAt;

/** @return x of a cell in mm. */
double cx(int c) { return (c % NX) * G; }
/** @return y of a cell in mm. */
double cy(int c) { return (c / NX) * G; }
/** @return Cell nearest to a point. */
int cell(double x, double y) { return int(std::lround(y / G)) * NX + int(std::lround(x / G)); }

/** Marks cells too close to pads, holes, the edge and keep-outs.
 *  @param g Group whose pads are allowed, or -1 (none).  @param half Half width of the copper.  @return Map. */
std::vector<char> hardMap(int g, double half) {
    std::vector<char> m(N, 0);
    std::vector<char> own(pads.size(), 0);
    if (g >= 0) for (int p : groups[g].pads) own[p] = 1;
    for (int c = 0; c < N; c++) {
        double x = cx(c), y = cy(c), e = half + EDGE;
        if (x < e || y < e || x > W - e || y > H - e) { m[c] = 1; continue; }
        for (auto& k : keepouts) if (x > k.x0 - half && x < k.x1 + half && y > k.y0 - half && y < k.y1 + half) m[c] = 1;
        for (size_t i = 0; i < pads.size() && !m[c]; i++) {
            if (own[i]) continue;
            const Pad& p = pads[i];
            double reach = p.r + half + (p.copper ? CLEAR : HOLE_CLEAR);
            double dx = std::max(std::fabs(x - p.x) - (p.hw - p.r), 0.0);
            double dy = std::max(std::fabs(y - p.y) - (p.hh - p.r), 0.0);
            if (dx * dx + dy * dy < (reach - 1e-6) * (reach - 1e-6)) m[c] = 1;
        }
    }
    return m;
}

/** Adds a number to every cell within reach of the given cells, once per call.
 *  @param m Map.  @param add Number.  @param cells Cells.  @param reach mm.  @param mark, tag Scratch.  @param skip Cells left alone. */
void stamp(std::vector<int>& m, int add, const std::vector<int>& cells, double reach, std::vector<int>& mark, int& tag,
           const std::vector<char>* skip = nullptr) {
    int k = int(reach / G) + 1;
    double lim = (reach - 1e-6) * (reach - 1e-6) / (G * G);
    tag++;
    for (int c : cells) {
        int x = c % NX, y = c / NX;
        for (int j = std::max(0, y - k); j <= std::min(NY - 1, y + k); j++)
            for (int i = std::max(0, x - k); i <= std::min(NX - 1, x + k); i++) {
                int q = j * NX + i;
                if (mark[q] != tag && (i - x) * (i - x) + (j - y) * (j - y) < lim) {
                    mark[q] = tag;
                    if (!skip || !(*skip)[q]) m[q] += add;
                }
            }
    }
}

/** One attempt with its own random order. */
class Attempt {
public:
    /** @param seed Random seed. */
    explicit Attempt(unsigned seed) : rnd(seed), routes(groups.size()), hist(3 * N, 0), mark(N, 0) {}

    /** Routes everything.  @param limit Rounds.  @return True when nothing overlaps. */
    bool run(int limit) {
        std::vector<int> order(groups.size());
        for (size_t i = 0; i < order.size(); i++) order[i] = i;
        std::shuffle(order.begin(), order.end(), rnd);
        std::stable_sort(order.begin(), order.end(), [](int a, int b) { return (groups[a].width >= 1.5) > (groups[b].width >= 1.5); });
        double price = 1.0;
        std::vector<char> dirty(groups.size(), 1);
        for (int round = 0; round < limit && std::chrono::steady_clock::now() < stopAt; round++) {
            for (int g : order) if (dirty[g] && (!round || overlaps(g, false)) && !route(g, price, false)) {
                std::cout << "no way to every pad of " + groups[g].name + "\n";
                return false;
            }
            int bad = 0;
            for (int g : order) { dirty[g] = overlaps(g, true); bad += dirty[g]; }
            left = bad;
            rounds = round + 1;
            if (!bad) { polish(order); return true; }
            price = std::min(price * 1.3, 25.0);
            learned = std::min(learned * 1.15, 12.0);
            std::shuffle(order.begin(), order.end(), rnd);
        }
        return false;
    }

    /** Takes a few nets near a random jumper out and routes them again in random order; keeps the result when it is
     *  cheaper.  @param until End time. */
    void improve(std::chrono::steady_clock::time_point until) {
        while (std::chrono::steady_clock::now() < until && jumpers()) {
            std::vector<int> ends;
            for (auto& r : routes) ends.insert(ends.end(), r.ends.begin(), r.ends.end());
            int c = ends[rnd() % ends.size()];
            double reach = 4 + rnd() % 12;
            std::vector<int> near;
            for (size_t g = 0; g < groups.size(); g++) for (int q : routes[g].low)
                if (std::hypot(cx(q) - cx(c), cy(q) - cy(c)) < reach) { near.push_back(g); break; }
            std::shuffle(near.begin(), near.end(), rnd);
            near.resize(std::min<size_t>(near.size(), 2 + rnd() % 4));
            std::vector<Route> old;
            double before = 0, after = 0;
            for (int g : near) { old.push_back(routes[g]); before += routes[g].cost; put(g, -1); routes[g] = Route(); }
            bool ok = true;
            for (int g : near) {
                ok = route(g, 0, true);
                after += routes[g].cost;
                if (!ok || after > before + 1e-6) { ok = false; break; }
            }
            if (!ok) for (size_t i = 0; i < near.size(); i++) { put(near[i], -1); routes[near[i]] = Route(); }
            if (!ok) for (size_t i = 0; i < near.size(); i++) { routes[near[i]] = old[i]; put(near[i], 1); }
        }
    }

    /** @return Price of the whole result. */
    double total() const { double s = 0; for (auto& r : routes) s += r.cost; return s; }
    /** @return Number of jumpers. */
    int jumpers() const { int s = 0; for (auto& r : routes) s += r.ends.size(); return s / 2; }

    std::mt19937 rnd;
    int left = -1, rounds = 0;
    std::vector<Route> routes;

private:
    std::vector<double> hist;
    std::vector<int> mark;
    int tag = 0;
    double learned = 0.6;                            // price added to a cell for each round it stays in conflict

    std::vector<std::vector<int>> lowAll;            // per track width: how many groups block a cell
    std::vector<int> landAll, highAll;

    /** Adds or removes a group's copper on a set of maps.  @param o Group.  @param add 1 or -1.  @param low Map for tracks
     *  of half width half.  @param land, high Maps for jumper ends and wires.  @param skip Cells left alone. */
    void mark1(int o, int add, std::vector<int>& low, double half, const std::vector<char>* skip) {
        double w = groups[o].width / 2;
        stamp(low, add, routes[o].low, w + half + CLEAR, mark, tag, skip);
        stamp(low, add, routes[o].ends, LAND / 2 + half + CLEAR, mark, tag, skip);
    }
    /** Same for jumper ends and wires.  @param o Group.  @param add 1 or -1.  @param land, high Maps.  @param skip Cells. */
    void mark2(int o, int add, std::vector<int>& land, std::vector<int>& high, const std::vector<char>* skip) {
        double w = groups[o].width / 2;
        stamp(land, add, routes[o].low, w + LAND / 2 + CLEAR, mark, tag, skip);
        stamp(land, add, routes[o].ends, LAND + CLEAR, mark, tag, skip);
        stamp(land, add, routes[o].high, LAND / 2 + WIRE_GAP / 2, mark, tag);
        stamp(high, add, routes[o].high, WIRE_GAP, mark, tag);
        stamp(high, add, routes[o].ends, LAND / 2 + WIRE_GAP / 2, mark, tag);
    }
    /** Puts a group's copper on the shared maps or takes it off.  @param g Group.  @param add 1 or -1. */
    void put(int g, int add) {
        if (lowAll.empty()) { lowAll.assign(widths.size(), std::vector<int>(N, 0)); landAll.assign(N, 0); highAll.assign(N, 0); }
        if (routes[g].paths.empty()) return;
        for (size_t k = 0; k < widths.size(); k++) mark1(g, add, lowAll[k], widths[k] / 2, nullptr);
        mark2(g, add, landAll, highAll, nullptr);
    }

    /** Maps of what other groups occupy; g itself must be off the shared maps.  Groups of the same net may touch near a
     *  pad they share.  @param g Group.  @param low, land, high Maps. */
    void others(int g, std::vector<int>& low, std::vector<int>& land, std::vector<int>& high) {
        double half = groups[g].width / 2;
        low = lowAll[std::find(widths.begin(), widths.end(), groups[g].width) - widths.begin()];
        land = landAll;
        high = highAll;
        for (size_t o = 0; o < groups.size(); o++) {
            if (int(o) == g || routes[o].paths.empty() || groups[o].net != groups[g].net) continue;
            std::vector<char> skip(N, 0);
            for (int p : groups[o].pads) for (int q : groups[g].pads) if (p == q)
                for (int c = 0; c < N; c++) if (std::hypot(cx(c) - pads[p].x, cy(c) - pads[p].y) < 3.5) skip[c] = 1;
            mark1(o, -1, low, half, nullptr);
            mark1(o, 1, low, half, &skip);
            mark2(o, -1, land, high, nullptr);
            mark2(o, 1, land, high, &skip);
        }
    }

    /** @param g Group.  @param learn Raise the price of the cells in conflict.  @return True if it overlaps others. */
    bool overlaps(int g, bool learn) {
        std::vector<int> low, land, high;
        put(g, -1);
        others(g, low, land, high);
        put(g, 1);
        bool bad = false;
        for (int c : routes[g].low) if (low[c]) { bad = true; if (learn) hist[c] += learned; }
        for (int c : routes[g].ends) if (land[c]) { bad = true; if (learn) hist[c] += learned; }
        for (int c : routes[g].high) if (high[c]) { bad = true; if (learn) hist[N + c] += learned; }
        return bad;
    }

    /** Routes each group again without any overlap and keeps it when cheaper.  @param order Groups. */
    void polish(std::vector<int> order) {
        std::fill(hist.begin(), hist.end(), 0);
        for (int pass = 0; pass < 6; pass++) {
            double before = total();
            std::shuffle(order.begin(), order.end(), rnd);
            for (int g : order) {
                Route old = routes[g];
                if (pass == 0) old.cost = 1e17;
                if (!route(g, 0, true) || routes[g].cost > old.cost - 1e-9) {
                    if (pass == 0) { old.cost = 0; for (auto& p : old.paths) old.cost += p.size(); old.cost += old.ends.size() * JUMP; }
                    put(g, -1);
                    routes[g] = old;
                    put(g, 1);
                }
            }
            if ((pass > 1 && total() > before - 1) || (pass && std::chrono::steady_clock::now() > stopAt + std::chrono::seconds(20))) break;
        }
    }

    /** Routes one group.  @param g Group.  @param price Price of an overlap.  @param strict Overlap forbidden.
     *  @return False if a pad can't be reached (the old route is gone then). */
    bool route(int g, double price, bool strict) {
        const Group& gr = groups[g];
        std::vector<int> low, land, high;
        put(g, -1);
        routes[g] = Route();
        others(g, low, land, high);
        const auto &hard = hards[g];
        std::vector<float> cost(3 * N), hop(N);
        for (int c = 0; c < N; c++) {
            bool no = hard[c] || (strict && low[c]);
            cost[c] = no ? 0 : 1 + low[c] * price + hist[c];
            bool noTop = topHard[c] || (strict && high[c]);
            cost[N + c] = cost[2 * N + c] = noTop ? 0 : 1 + high[c] * price + hist[N + c];
            hop[c] = (landHard[c] || (strict && land[c])) ? 0 : JUMP + land[c] * price * 4;
        }
        Route r;
        std::vector<int> todo(gr.pads.begin() + 1, gr.pads.end());
        std::vector<int> tree{cell(pads[gr.pads[0]].x, pads[gr.pads[0]].y)};
        std::vector<float> best(3 * N);
        std::vector<int> came(3 * N);
        while (!todo.empty()) {
            int pick = 0; double near = 1e18;
            for (size_t i = 0; i < todo.size(); i++) for (int c : tree) {
                double d = std::hypot(cx(c) - pads[todo[i]].x, cy(c) - pads[todo[i]].y);
                if (d < near) { near = d; pick = i; }
            }
            int goal = cell(pads[todo[pick]].x, pads[todo[pick]].y), gx = goal % NX, gy = goal / NX;
            auto guess = [&](int c) { int a = std::abs(c % N % NX - gx), b = std::abs(c % N / NX - gy); return float((strict ? 1.0 : 2.0) * (std::max(a, b) + 0.4142 * std::min(a, b))); };
            std::fill(best.begin(), best.end(), 1e30f);
            using Item = std::pair<float, int>;
            std::priority_queue<Item, std::vector<Item>, std::greater<Item>> heap;
            for (int c : tree) { best[c] = 0; came[c] = -1; heap.push({guess(c), c}); }
            bool found = false;
            while (!heap.empty()) {
                auto [f, s] = heap.top(); heap.pop();
                if (f > best[s] + guess(s) + 1e-3) continue;
                if (s == goal) { found = true; break; }
                int layer = s / N, c = s % N;
                auto push = [&](int t, float d) { if (best[s] + d < best[t] - 1e-6) { best[t] = best[s] + d; came[t] = s; heap.push({best[t] + guess(t), t}); } };
                if (layer == 0) {
                    int from = came[s] >= 0 && came[s] < N ? s - came[s] : 0;
                    for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++) if (dx || dy) {
                        int st = dy * NX + dx, t = c + st;
                        if (t < 0 || t >= N || cost[t] == 0) continue;
                        push(t, (dx && dy ? 1.4142f : 1.f) * cost[t] + (from && from != st ? 0.05f : 0.f));
                    }
                    if (hop[c] > 0) for (int l = 1; l <= 2; l++) if (cost[l * N + c] > 0) push(l * N + c, hop[c]);
                } else {
                    int st = layer == 1 ? 1 : NX;
                    for (int t : {c - st, c + st}) if (t >= 0 && t < N && cost[layer * N + t] > 0) push(layer * N + t, cost[layer * N + t]);
                    if (hop[c] > 0 && cost[c] > 0) push(c, hop[c]);
                }
            }
            if (!found) { routes[g] = Route(); return false; }
            std::vector<int> path;
            for (int s = goal; s >= 0; s = came[s]) path.push_back(s);
            std::reverse(path.begin(), path.end());
            for (size_t i = 0; i < path.size(); i++) {
                int l = path[i] / N, c = path[i] % N;
                (l ? r.high : r.low).push_back(c);
                if (!l) tree.push_back(c);
                if (i && (path[i - 1] / N == 0) != (l == 0)) r.ends.push_back(c);
            }
            r.cost += best[goal];
            r.paths.push_back(path);
            todo.erase(todo.begin() + pick);
        }
        routes[g] = r;
        put(g, 1);
        return true;
    }

public:
    static std::vector<std::vector<char>> hards;
    static std::vector<char> landHard, topHard;
};
std::vector<std::vector<char>> Attempt::hards;
std::vector<char> Attempt::landHard, Attempt::topHard;

/** Reads the problem file.  @param name File. */
void load(const char* name) {
    std::ifstream f(name);
    std::string row, key;
    while (std::getline(f, row)) {
        std::istringstream s(row);
        s >> key;
        if (key == "size") s >> W >> H >> G >> CLEAR >> EDGE >> HOLE_CLEAR >> LAND >> WIRE_GAP >> JUMP;
        else if (key == "pad") { Pad p; s >> p.x >> p.y >> p.hw >> p.hh >> p.r >> p.copper >> p.net; pads.push_back(p); }
        else if (key == "body" || key == "keepout") { Rect r; s >> r.x0 >> r.y0 >> r.x1 >> r.y1; (key == "body" ? bodies : keepouts).push_back(r); }
        else if (key == "group") { Group g; int p; s >> g.name >> g.net >> g.width; while (s >> p) g.pads.push_back(p); groups.push_back(g); }
    }
    NX = int(W / G) + 1; NY = int(H / G) + 1; N = NX * NY;
}

/** Loads, tries the seeds in parallel, writes the best result.  @return 0, or 1 when no attempt succeeded. */
int main(int argc, char** argv) {
    load(argv[1]);
    int seeds = argc > 3 ? std::stoi(argv[3]) : 8, workers = argc > 4 ? std::stoi(argv[4]) : 4;
    stopAt = std::chrono::steady_clock::now() + std::chrono::seconds(argc > 5 ? std::stoi(argv[5]) : 45);
    for (auto& g : groups) if (std::find(widths.begin(), widths.end(), g.width) == widths.end()) widths.push_back(g.width);
    for (size_t g = 0; g < groups.size(); g++) Attempt::hards.push_back(hardMap(g, groups[g].width / 2));
    Attempt::landHard = hardMap(-1, LAND / 2);
    Attempt::topHard.assign(N, 0);
    for (int c = 0; c < N; c++) {
        double x = cx(c), y = cy(c);
        bool no = x < 2 || y < 2 || x > W - 2 || y > H - 2;
        for (auto& b : bodies) no |= x > b.x0 - WIRE_GAP / 2 && x < b.x1 + WIRE_GAP / 2 && y > b.y0 - WIRE_GAP / 2 && y < b.y1 + WIRE_GAP / 2;
        for (auto& p : pads) no |= std::fabs(x - p.x) < p.hw + WIRE_GAP / 2 && std::fabs(y - p.y) < p.hh + WIRE_GAP / 2;
        Attempt::topHard[c] = no;
        if (no) Attempt::landHard[c] = 1;
    }
    int extra = argc > 6 ? std::stoi(argv[6]) : 40;
    std::atomic<int> next{0};
    std::mutex lock;
    double best = 1e30;
    std::vector<Route> keep;
    std::vector<std::thread> pool;
    for (int w = 0; w < workers; w++) pool.emplace_back([&] {
        for (int s; (s = next++) < seeds && std::chrono::steady_clock::now() < stopAt;) {
            Attempt a(s + 1);
            bool ok = a.run(1000);
            if (ok) a.improve(stopAt + std::chrono::seconds(extra));
            std::lock_guard<std::mutex> hold(lock);
            std::cout << "seed " << s + 1 << (ok ? " ok, jumpers " : " failed, jumpers ") << a.jumpers() << ", price " << a.total() << ", rounds " << a.rounds << ", overlapping " << a.left << std::endl;
            if (ok && a.total() < best) { best = a.total(); keep = a.routes; }
        }
    });
    for (auto& t : pool) t.join();
    if (keep.empty()) return 1;
    std::ofstream out(argv[2]);
    for (size_t g = 0; g < groups.size(); g++) for (auto& p : keep[g].paths) {
        out << groups[g].name;
        for (int s : p) out << ' ' << (s / N ? 1 : 0) << ' ' << s % N % NX << ' ' << s % N / NX;
        out << '\n';
    }
    return 0;
}
