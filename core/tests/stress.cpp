// SPDX-License-Identifier: MIT
#include <ucl/ble.hpp>
#include <ucl/player.hpp>
#include <ucl/usb.hpp>
#include <iostream>
#include <random>

#define CHECK(expr) do { if (!(expr)) { std::cerr << "step " << i << ": " #expr << '\n'; return 1; } } while (false)
int main() {
    using namespace ucl;
    using namespace std::chrono_literals;
    std::mt19937 rng(427);
    PlayersTable<> table;
    PlayersTable<1> paired;
    if (!paired.reserve(1, 0, Part::Left) || !paired.reserve(2, 0, Part::Right)) return 1;
    auto active = paired.claim(1);
    auto peer = paired.claim(2);
    if (!active || !peer) return 1;
    PlayersTable<>::Time now{};
    usb::Stream left(usb::Hand::left), right(usb::Hand::right);
    for (int i = 0; i < 100000; ++i, now += 1ms) {
        // Repeated link switches must never disturb the other half of the pair.
        Report fresh{};
        fresh.counter = i;
        CHECK(paired.submit(*peer, fresh, now));
        auto stale = *active;
        active = paired.handoff(stale, fresh, now);
        CHECK(active && !paired.close(stale));
        CHECK(!paired.submit(stale, {}, now + 1ms));
        CHECK(!paired.handoff(stale, {}, now + 1ms));
        CHECK(!paired.submit(*active, {}, now - 1ms));
        auto l = paired.sample(0, Part::Left);
        auto r = paired.sample(0, Part::Right);
        CHECK(l && r && l->counter == fresh.counter && r->counter == fresh.counter);
        const auto length = i % 81;
        std::vector<Byte> data(length);
        for (auto& byte : data) byte = static_cast<Byte>(rng());
        if (length) data[0] = Byte(5 + rng() % 4);
        const auto common = decode_common(data.data(), data.size());
        CHECK(bool(common) == (length >= 8));
        if (common) {
            CHECK(bool(common->motion) == (length >= 60));
            CHECK(bool(common->left) == (length >= 16));
            CHECK(bool(common->power) == (length >= 34));
        }
        auto a = left.accept(data.data(), data.size(), now);
        auto b = right.accept(data.data(), data.size(), now);
        CHECK((a == usb::Event::input) == (length >= 9 && (data[0] == 7 || (length == 64 && data[0] == 5))));
        CHECK((b == usb::Event::input) == (length >= 9 && (data[0] == 8 || (length == 64 && data[0] == 5))));
        auto key = 1 + rng() % 12;
        auto player = rng() % 5;
        auto part = Part(rng() % 4);
        Report sample{};
        sample.counter = key;
        switch (rng() % 5) {
            case 0: table.disconnect(key); break;
            case 1: table.release(key); break;
            case 2: table.reserve(key, player, part); break;
            case 3: table.update(key, sample, now); break;
            case 4: table.expire(now); break;
        }
        unsigned seen = 0;
        for (int p = 0; p < 4; ++p) {
            unsigned used = 0;
            for (int h = 0; h < 3; ++h) {
                if (auto x = table.sample(p, Part(h))) {
                    CHECK(x->counter > 0 && x->counter <= 12);
                    CHECK(!(seen & (1u << x->counter)));
                    seen |= 1u << x->counter;
                    used |= 1u << h;
                }
            }
            CHECK(used <= 4);
        }
    }
}
