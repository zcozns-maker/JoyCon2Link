// SPDX-License-Identifier: MIT
#include <ucl/player.hpp>
using namespace ucl;
using namespace std::chrono_literals;
#define CHECK(expr) do { if (!(expr)) return __LINE__; } while (false)
int main() {
    static_assert(label(Layout::Nintendo, Face::East) == "A");
    static_assert(label(Layout::Xbox, Face::East) == "B");
    static_assert(label(Layout::PlayStation, Face::East) == "Circle");
    static_assert(label(Layout::Unknown, Face::East) == "East");
    PlayersTable<2> table;
    PlayersTable<2>::Time t{};
    CHECK(!table.reserve(0, 0, Part::Left));
    CHECK(!table.reserve(1, 2, Part::Left));
    CHECK(table.reserve(1, 0, Part::Left));
    CHECK(table.reserve(2, 0, Part::Right));
    CHECK(!table.reserve(3, 0, Part::Full));
    CHECK(!table.reserve(1, 1, Part::Left));
    CHECK(table.reserve(3, 1, Part::Full));
    CHECK(!table.reserve(4, 1, Part::Right));
    Report r{};
    r.buttons = static_cast<unsigned>(Button::A);
    CHECK(pressed(r, Face::East) && !pressed(r, Face::South));
    CHECK(table.update(1, {}, t));
    CHECK(table.update(2, r, t + 10ms));
    table.expire(t + 250ms);
    CHECK(!table.sample(0, Part::Left));
    CHECK(table.sample(0, Part::Right)->pressed(Button::A));
    table.disconnect(2);
    CHECK(!table.sample(0, Part::Right));
    CHECK(!table.reserve(4, 0, Part::Right));
    CHECK(table.reserve(2, 0, Part::Right));
    CHECK(table.update(2, {}, t + 300ms));
    CHECK(!table.sample(0, Part::Right)->pressed(Button::A));
    table.release(2);
    CHECK(!table.update(2, r, t + 310ms));
    table.release(3);
    CHECK(table.reserve(2, 1, Part::Right));
    CHECK(!table.sample(1, Part::Right));
    return 0;
}
