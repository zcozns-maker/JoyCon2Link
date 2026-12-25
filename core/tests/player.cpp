// SPDX-License-Identifier: MIT
#include <ucl/player.hpp>
#include <ucl/rumble.hpp>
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
    RumbleStream motor(Motor::Pro);
    motor.set(120, 300, t + 250ms);
    CHECK(motor.poll(t) == rumble(1, 120, 300, Motor::Pro));
    CHECK(motor.poll(t + 250ms) == rumble(2, 0, 0, Motor::Pro));
    CHECK(!motor.poll(t + 251ms));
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
    // A virtual mirror and a physical pad compete for the same host key.
    CHECK(!table.claim(0) && !table.claim(99));
    auto usb = table.claim(2);
    auto other = table.claim(1);
    CHECK(usb && other && !table.claim(2));
    CHECK(!table.submit({2, 0}, r, t));
    CHECK(!table.update(2, r, t));
    CHECK(table.submit(*usb, r, t));
    CHECK(table.submit(*other, r, t + 10ms));
    table.expire(t + 250ms);
    CHECK(!table.sample(1, Part::Right) && !table.claim(2));
    CHECK(table.close(*usb) && !table.close(*usb));
    CHECK(!table.update(2, r, t + 251ms));
    auto ble = table.claim(2);
    CHECK(ble && table.submit(*ble, {}, t + 252ms));
    CHECK(!table.submit(*usb, r, t + 253ms) && !table.close(*usb));
    auto neutral = table.sample(1, Part::Right);
    CHECK(neutral && !neutral->buttons);
    CHECK(table.sample(0, Part::Left)->pressed(Button::A));
    table.disconnect(2);
    CHECK(!table.submit(*ble, r, t + 254ms));
    table.release(2);
    CHECK(table.reserve(2, 1, Part::Full));
    auto rebound = table.claim(2);
    CHECK(rebound && !table.close(*ble));
    CHECK(table.submit(*rebound, r, t + 255ms));
    CHECK(table.close(*rebound) && !table.sample(1, Part::Full));
    return 0;
}
