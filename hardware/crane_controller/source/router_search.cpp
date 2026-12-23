/** A* over the two copper layers for router.py, which builds it as a library: g++ -O2 -shared -static. */
#include <algorithm>
#include <cmath>
#include <functional>
#include <queue>
#include <utility>
#include <vector>

/** Cheapest way from any start cell to the goal, on either layer.
 *  Cells are layer * nx * ny + y * nx + x. A price of 0 means not allowed (the board edge must be 0).
 *  @param nx, ny Grid size.  @param price Price per cell, both layers.  @param via Price of a via per spot.
 *  @param starts, count Start cells.  @param gx, gy Goal.  @param out Path, start first (room for 2 * nx * ny).
 *  @param total Price of the path.  @return Path length, 0 when there is no way. */
extern "C" int search(int nx, int ny, const double* price, const double* via, const int* starts, int count, int gx, int gy,
                      int* out, double* total) {
    const int plane = nx * ny, all = 2 * plane;
    auto guess = [&](int c) {
        int a = std::abs(c % plane % nx - gx), b = std::abs(c % plane / nx - gy);
        return std::max(a, b) + 0.4142 * std::min(a, b);
    };
    std::vector<double> best(all, 1e18);
    std::vector<int> came(all, -1);
    using Item = std::pair<double, int>;
    std::priority_queue<Item, std::vector<Item>, std::greater<Item>> heap;
    for (int i = 0; i < count; i++) { best[starts[i]] = 0; heap.push({guess(starts[i]), starts[i]}); }
    while (!heap.empty()) {
        auto [f, node] = heap.top();
        heap.pop();
        if (f > best[node] + guess(node) + 1e-9) continue;
        int spot = node % plane;
        if (spot == gy * nx + gx) {
            *total = best[node];
            int n = 0;
            for (int c = node; c >= 0; c = came[c]) out[n++] = c;
            std::reverse(out, out + n);
            return n;
        }
        auto push = [&](int k, double d) {
            if (best[node] + d < best[k] - 1e-12) { best[k] = best[node] + d; came[k] = node; heap.push({best[k] + guess(k), k}); }
        };
        for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++) {
            int k = node + dy * nx + dx;
            if ((dx || dy) && k >= 0 && k < all && price[k] > 0) push(k, (dx && dy ? std::sqrt(2.0) : 1.0) * price[k]);
        }
        int k = (node + plane) % all;
        if (via[spot] > 0 && price[k] > 0) push(k, via[spot]);
    }
    return 0;
}
