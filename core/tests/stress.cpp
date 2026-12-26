// SPDX-License-Identifier: MIT
#include <ucl/ble.hpp>
#include "../examples/native_join.hpp"
#include <ucl/mapped.hpp>
#include <ucl/player.hpp>
#include <ucl/usb.hpp>
#include <iostream>
#include <random>

#define CHECK(expr) do { if (!(expr)) { std::cerr << "step " << i << ": " #expr << '\n'; return 1; } } while (false)
int main() {
    using namespace ucl;
    using namespace std::chrono_literals;
    // Synthetic time only. Repeat expiry, neutral release and reconnect.
    for(int i=0;i<100000;++i) {
        ble::Session session;
        auto t=std::chrono::steady_clock::time_point{}+i*10s;
        session.begin(t,1);
        CHECK(session.tick(t)==ble::Action::Connect && session.selected(t));
        CHECK(session.tick(t+500ms)==ble::Action::Activate);
        Byte report[63]{};
        report[4]=1;
        CHECK(session.receive(report,sizeof report,t+510ms) && session.sample());
        CHECK(session.tick(t+4s)==ble::Action::Close && !session.sample());
        CHECK(session.tick(t+6s)==ble::Action::Connect && session.selected(t+6s));
        CHECK(session.tick(t+6500ms)==ble::Action::Activate);
        report[4]=report[5]=report[6]=report[7]=0;
        CHECK(session.receive(report,sizeof report,t+6510ms));
        CHECK(session.sample() && session.sample()->buttons==0);
        session.stop();
        CHECK(!session.sample());
        if(i%100==0) CHECK(join::self_test());
    }
    // Four concurrent players. BLE, wired common, mapped and a changing route.
    PlayersTable<4> mixed;
    ble::Session radio;
    usb::Stream wired(usb::Hand::left);
    usb::Stream grip(usb::Hand::right);
    for (int i = 0; i < 4; ++i)
        CHECK(mixed.reserve(101+i, i, Part::Full));
    auto fourth = mixed.claim(104);
    for (int i = 0; i < 10000; ++i) {
        auto tick = PlayersTable<4>::Time{} + 500ms + i * 300ms;
        if (i == 0) {
            radio.begin(tick-500ms);
            CHECK(radio.tick(tick-500ms) == ble::Action::Connect);
            CHECK(radio.selected(tick-500ms));
            CHECK(radio.tick(tick) == ble::Action::Activate);
        }
        std::array<Byte, 64> payload{};
        payload[0] = 5;
        payload[1] = static_cast<Byte>(i);
        payload[5] = 1;
        payload[32] = 0xb2;
        payload[33] = 0x0c; // 3250 mV
        CHECK(radio.receive(payload.data()+1, payload.size()-1, tick));
        const auto& wireless = radio.sample();
        payload[5] = 2;
        CHECK(wired.accept(payload.data(), payload.size(), tick+1ms) == usb::Event::input);
        CHECK(wireless && wired.sample() && wireless->power && wireless->power->millivolts == 3250);
        MappedInput raw_pad;
        raw_pad.buttons[0] = true; // South
        raw_pad.axes[0] = 181;
        raw_pad.axes[1] = 16383;
        raw_pad.axes[5] = (i % 2) ? 11469 : 11468;
        if (i % 2) raw_pad.axes[2] = 32767; // Incomplete pair stays absent.
        auto mapped = decode_mapped(raw_pad, .5);
        CHECK(fourth && !mixed.claim(104));
        CHECK(mixed.update(101, *wireless, tick));
        CHECK(mixed.update(102, *wired.sample(), tick+1ms));
        CHECK(mapped && mixed.update(103, *mapped, tick+1ms));
        auto old_route = *fourth;
        // Alternate BLE and actual per-hand USB decoding. A truncated
        // transfer must not advance the grip counter or replace the route.
        Report next = *wireless;
        next.buttons = 8;
        if (i % 2) {
            std::array<Byte, 9> raw{8, Byte(i / 2 + 100), 0, 2, 0, 0, 0xff, 0x0f, 0};
            CHECK(grip.tick(tick) == (i == 1 ? usb::Event::idle : usb::Event::expired));
            CHECK(grip.accept(raw.data(), 8, tick) == usb::Event::invalid);
            CHECK(!grip.sample());
            raw[1] = Byte(i / 2);
            CHECK(grip.accept(raw.data(), raw.size(), tick+1ms) == usb::Event::input);
            CHECK(grip.sample() && grip.sample()->counter == unsigned(i / 2));
            // Rejected callbacks cannot contaminate the next USB count,
            // including when the device counter wraps from 255 to zero.
            raw[1] = Byte(i / 2 - 1);
            raw[3] = 0;
            CHECK(grip.accept(raw.data(), raw.size(), tick) == usb::Event::invalid);
            next = *grip.sample();
        }
        fourth = mixed.handoff(old_route, next, tick+1ms);
        CHECK(fourth && !mixed.submit(old_route, {}, tick+2ms));
        CHECK(!mixed.close(old_route));
        for (int slot = 0; slot < 4; ++slot) {
            auto sample = mixed.sample(slot, Part::Full);
            auto expected = 1u << slot;
            if (slot == 2 && i % 2) expected |= static_cast<unsigned>(Button::ZR);
            CHECK(sample && sample->buttons == expected);
            if (slot == 3) {
                CHECK(sample->right && sample->right->x == (i % 2 ? 4095 : 0));
                CHECK(bool(sample->motion) == (i % 2 == 0));
            }
            if (slot == 2) {
                CHECK(sample->mapped && sample->mapped->zr == *raw_pad.axes[5] / 32767.f);
                CHECK(sample->mapped->left == MappedAxes::Pair{} && !sample->mapped->right);
                CHECK(!sample->mapped->zl && !sample->motion);
            }
        }
        // Malformed frames on two paths must not extend either lifetime.
        CHECK(!radio.receive(payload.data()+1, 7, tick+249ms));
        CHECK(wired.accept(payload.data(), 63, tick+249ms) == usb::Event::invalid);
        CHECK(radio.reports() == unsigned(i+1));
        CHECK(wireless && wireless->buttons == 1);
        mixed.expire(tick+250ms);
        CHECK(!mixed.sample(0, Part::Full));
        CHECK(!mixed.update(101, *wireless, tick+20ms));
        CHECK(radio.tick(tick+250ms) == ble::Action::None && !radio.sample());
        CHECK(wired.tick(tick+250ms) == usb::Event::idle && wired.sample());
        CHECK(wired.tick(tick+251ms) == usb::Event::expired && !wired.sample());
        for (int slot = 1; slot < 4; ++slot)
            CHECK(mixed.sample(slot, Part::Full));
        if (i % 16 == 0) {
            CHECK(mixed.close(*fourth));
            CHECK(!mixed.sample(3, Part::Full));
            fourth = mixed.claim(104);
        }
    }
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
