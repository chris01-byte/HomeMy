// The two slow loops of homemy_navigation/true_shape.py, where the rules stand and are explained: how much room the outline has in every place and
// direction of a window, and the cheapest way through them. Written in numpy they took 1 to 6 s on a slow computer, and as long as that the robot
// drove on with what it had been told before (homes of others, whole software, 2026-12-30). C functions, called with ctypes. They keep nothing.

#include <algorithm>
#include <cstdint>
#include <cstdlib>
#include <memory>
#include <vector>

namespace {
struct Free {
  void operator()(void* memory) const { std::free(memory); }
};
template <typename T>
using Zeros = std::unique_ptr<T[], Free>;           // calloc: memory that nobody touches costs nothing
template <typename T>
Zeros<T> zeros(size_t many) { return Zeros<T>(static_cast<T*>(std::calloc(many, sizeof(T)))); }
}  // namespace

extern "C" {

// Another number whenever a function here is called in another way or finds something else (compiled_search.VERSION).
int32_t homemy_way_search_version() { return 4; }

// room[n][i][j] = the least of what it was and of the fine lattice under every point of the outline, in mm. lattices: the fine lattice taken apart into
// ratio x ratio coarser ones, so that neighbours lie side by side. offsets: (x, y) of the points in fine cells, those of direction n from begins[n] on.
void homemy_least_room(const uint8_t* const* lattices, const int32_t* widths, const int32_t* offsets, const int32_t* begins, int32_t turns,
                       int32_t ratio, int32_t wide_x, int32_t wide_y, uint8_t* room) {
  for (int32_t n = 0; n < turns; ++n) {
    for (int32_t i = 0; i < wide_x; ++i) {
      uint8_t* row = room + (static_cast<size_t>(n) * wide_x + i) * wide_y;
      for (int32_t k = begins[n]; k < begins[n + 1]; ++k) {
        const int32_t dx = offsets[2 * k], dy = offsets[2 * k + 1], which = (dx % ratio) * ratio + dy % ratio;
        const uint8_t* from = lattices[which] + static_cast<size_t>(dx / ratio + i) * widths[which] + dy / ratio;
        for (int32_t j = 0; j < wide_y; ++j) row[j] = std::min(row[j], from[j]);
      }
    }
  }
}

struct Rules {
  int32_t turns, wide_x, wide_y;                    // directions, and places of the window
  int32_t begin_i, begin_j;                         // where the robot stands
  int32_t near_square;                              // so many cells away, squared: there it may be as close to something as it stands now
  int32_t usual, wide_enough;                       // mm: less is no way; less is narrow
  int32_t narrow, first_straight, run_up, turn;     // the price from which on it is narrow, and what a turn costs there, on the way to there, and anywhere
  int32_t swing_least, swing_turns;                 // mm that the arms need in so many directions further round, or the L2 lets it neither turn nor bend
  int32_t askew, felt_askew;                        // what a step costs on top on which a caster is where a threshold may be, or is, and not square to it
};

// The cheapest way from one of the poses where it may begin to one of the wanted ones: the numbers of its poses (n * wide_x + i) * wide_y + j, how many
// of them. 0: there is none for less than the limit. -1: longer than most. begins, begin_costs: where it may begin, and what that costs. cost: what the
// way costs with that. steps, longs: for each direction the step straight on, in cells, and how many units long it is.
// price, price_here: of a unit with so many mm of room, 0: no way. left: what it costs at least from each place to the next goal. swing: like room, but
// only for the arms, beside what only the L2 sees; null: there is no such thing. sill: what the robot may not do in a pose because one of its casters may
// stand at a threshold: 1 turn left, 2 turn right, 4 go on without paying ``askew``, 8 without paying ``felt_askew``, 16 turn on the spot; null: there is none.
int32_t homemy_cheapest_way(const Rules* rules, const uint8_t* room, const int32_t* begins, const int32_t* begin_costs, int32_t many_begins,
                            const int32_t* steps, const int32_t* longs, const int32_t* price, const int32_t* price_here, const uint8_t* wanted,
                            const int32_t* left, const uint8_t* swing, const uint8_t* sill, int32_t limit, int64_t* way, int32_t most,
                            int32_t* cost_of_it) {
  const Rules& r = *rules;
  const int32_t plane = r.wide_x * r.wide_y, size = plane * r.turns;
  // What is known of a pose: one more than the least that has been paid to get there, how it got there, and whether the ways on from there have been
  // looked at. 0: it has not been there.
  enum How : uint32_t { kStraight, kLeftAndOn, kRightAndOn, kLeft, kRight, kBegin };
  const int32_t turned_by[] = {0, 1, -1, 1, -1, 0};
  constexpr uint32_t kLookedAt = 1;
  auto known = zeros<uint32_t>(size);
  if (!known) return 0;
  const auto paid = [&](int32_t node) { return static_cast<int32_t>(known[node] >> 4) - 1; };
  std::vector<int32_t> between(static_cast<size_t>(r.turns) * 4), step(r.turns);
  for (int32_t n = 0; n < r.turns; ++n) {
    step[n] = steps[2 * n] * r.wide_y + steps[2 * n + 1];
    for (int32_t k = 0; k < 4; ++k) {
      const auto part = [&](int32_t full) {         // a quarter of the step after the other, to the nearest cell, half to even as numpy does
        const int32_t four = full * (k + 1), down = four >= 0 ? four / 4 : -((3 - four) / 4), rest = four - 4 * down;
        return down + (rest > 2 || (rest == 2 && (down & 1)) ? 1 : 0);
      };
      between[4 * n + k] = part(steps[2 * n]) * r.wide_y + part(steps[2 * n + 1]);
    }
  }
  const auto is_near = [&](int32_t cell) {
    const int32_t di = cell / r.wide_y - r.begin_i, dj = cell % r.wide_y - r.begin_j;
    return di * di + dj * dj < r.near_square;
  };
  const auto dearer = [&](int32_t node, int32_t n, int32_t there) {        // what a turn costs on top, where it is narrow or soon will be
    if (there >= r.narrow) return r.turn + r.first_straight * there;
    for (int32_t k = 1; k < 4; ++k) {
      const int32_t ahead = node + k * step[n];
      if (ahead >= n * plane && ahead < (n + 1) * plane && room[ahead] >= r.usual && room[ahead] < r.wide_enough) return r.turn + r.run_up;
    }
    return r.turn;
  };
  std::vector<uint8_t> beside(swing ? plane : 0);   // places where the arms come too close to such a thing in some direction
  if (swing) {
    for (int32_t n = 0; n < r.turns; ++n)
      for (int32_t cell = 0; cell < plane; ++cell) beside[cell] |= swing[n * plane + cell] < r.swing_least;
  }
  const auto may_turn = [&](int32_t n, int32_t cell, int32_t by) {
    if (sill && sill[n * plane + cell] & (by > 0 ? 1 : 2)) return false;
    if (!swing || !beside[cell]) return true;
    const int32_t least = std::min<int32_t>(swing[n * plane + cell], r.swing_least);     // what is nearer already it may turn away from
    for (int32_t k = 1; k <= r.swing_turns; ++k)
      if (swing[(n + by * k + r.turns) % r.turns * plane + cell] < least) return false;
    return true;
  };
  std::vector<std::vector<int32_t>> waiting;        // poses by what a way through them costs at least
  size_t now = 0;
  const auto offer = [&](int32_t node, int32_t cost, How how) {
    if (known[node] != 0 && paid(node) <= cost) return;
    known[node] = static_cast<uint32_t>(cost + 1) << 4 | how << 1;
    const size_t at = std::max(now, static_cast<size_t>(cost + left[node % plane]));
    if (at >= waiting.size()) waiting.resize(at + 256);
    waiting[at].push_back(node);
  };
  for (int32_t k = 0; k < many_begins; ++k) offer(begins[k], begin_costs[k], kBegin);
  std::vector<int32_t> those;
  for (; now < waiting.size() && now < static_cast<size_t>(limit); ++now) {
    while (!waiting[now].empty()) {
      those.clear();
      those.swap(waiting[now]);
      for (const int32_t node : those) {
        if (known[node] & kLookedAt) continue;
        known[node] |= kLookedAt;
        if (wanted[node]) {
          *cost_of_it = paid(node);
          int32_t many = 0;
          for (int32_t at = node;;) {
            if (many == most) return -1;
            way[many++] = at;
            const uint32_t how = known[at] >> 1 & 7u;
            if (how == kBegin) break;
            const int32_t n = at / plane, before = (n - turned_by[how] + r.turns) % r.turns;
            at = before * plane + at % plane - (how < kLeft ? step[n] : 0);
          }
          std::reverse(way, way + many);
          return many;
        }
        const int32_t n = node / plane, cell = node % plane, cost = paid(node);
        const int32_t* here = is_near(cell) ? price_here : price;
        for (const How how : {kStraight, kLeftAndOn, kRightAndOn}) {
          const int32_t to = (n + turned_by[how] + r.turns) % r.turns, turned = to * plane + cell;
          if (how != kStraight && !may_turn(n, cell, turned_by[how])) continue;
          if (how != kStraight && !(sill && sill[node] & 16)) {        // on the spot
            const int32_t there = here[room[turned]];
            if (there > 0) offer(turned, cost + there + dearer(turned, to, there), how == kLeftAndOn ? kLeft : kRight);
          }
          uint8_t least = 255, rules_there = sill ? sill[turned] : 0;
          for (int32_t k = 0; k < 4; ++k) {
            const int32_t on_it = std::min(turned + between[4 * to + k], size - 1);
            least = std::min(least, room[on_it]);
            if (sill) rules_there |= sill[on_it];
          }
          const int32_t there = here[least];
          const int32_t more = (how == kStraight ? 0 : dearer(turned, to, there)) +
                               (rules_there & 8 ? r.felt_askew : rules_there & 4 ? r.askew : 0);
          if (there > 0) offer(turned + step[to], cost + there * longs[to] + more, how);
        }
      }
    }
    std::vector<int32_t>().swap(waiting[now]);
  }
  return 0;
}
}
