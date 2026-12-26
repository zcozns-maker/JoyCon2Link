#include <ucl/core.hpp>
#include <ucl/packet_evidence.hpp>
#include <ucl/mapped.hpp>
#include <ucl/rumble.hpp>
#include <iostream>
#include <string>
#include <vector>

#define CHECK(x) do { if (!(x)) { std::cerr << "Failed: " #x << '\n'; return 1; } } while (0)

int main() {
    {
        ucl::Series series;
        unsigned out[12]{};
        series.trial=true;
        series.sample=32;
        series.observe(0,1,3,true,false,false);
        series.sample=0;
        series.observe(3,1,3,true,false,false);
        if(!series.tracks.empty()) return 90;
        series.observe(0,1,3,true,false,false);
        series.summary(1,out);
        if(out[0]!=1 || out[1]!=1) return 91;
        series.summary(32,out);
        if(out[0]!=0) return 92;
    }

    using namespace ucl;
    using namespace std::chrono_literals;
    UsbDecoder usb;
    CHECK(!decode_common(nullptr, 80));
    CHECK(!usb.decode(nullptr, 80));
    Byte tiny[9]{7,255,0,8};
    CHECK(!usb.decode(tiny,8));
    CHECK(usb.decode(tiny,9)->counter == 0);
    tiny[1] = 0;
    CHECK(usb.decode(tiny,9)->counter == 1);
    usb.reset();
    auto first = usb.decode(tiny,9);
    CHECK(first && first->counter == 0 && first->pressed(Button::UP));
    CHECK(!first->motion && !first->right && !first->mouse);
    tiny[0] = 6;
    CHECK(!usb.decode(tiny,9));
    usb.reset();
    InputState a, b;
    const auto now = std::chrono::steady_clock::now();
    RumbleStream hand, pro(Motor::Pro);
    CHECK(!hand.poll(now));
    hand.set(80, 300, now + 50ms);
    pro.set(-5, 700, now + 5ms);
    CHECK(hand.poll(now) == rumble(1, 80, 300));
    CHECK(pro.poll(now) == rumble(1, 0, 453, Motor::Pro));
    CHECK(pro.poll(now + 5ms) == rumble(2, 0, 0, Motor::Pro));
    CHECK(!pro.poll(now + 6ms));
    hand.set(10, 20, now + 15ms);
    CHECK(!hand.poll(now + 11ms));
    CHECK(hand.poll(now + 12ms) == rumble(2, 10, 20));
    CHECK(hand.poll(now + 15ms) == rumble(3, 0, 0));
    CHECK(!hand.poll(now + 16ms));
    hand.set(200, 100, now + 17ms);
    CHECK(!hand.poll(now + 20ms));
    hand.set(100, 101, now + 10s);
    for (int i = 0; i < 260; ++i)
        CHECK(hand.poll(now + 21ms + i * 12ms) == rumble(Byte(4 + i), 100, 101));
    hand.set(0, 0, now + 10s);
    CHECK(hand.poll(now + 3130ms) == rumble(8, 0, 0));
    CHECK(hand.stop() == rumble(9, 0, 0));
    hand.set(20, 30, now + 10s);
    hand.disconnect();
    CHECK(!hand.poll(now + 4s));
    hand.set(1, 2, now + 10s);
    CHECK(hand.poll(now + 5s) == rumble(1, 1, 2));
    a.update(*first,now);
    b.update(*first,now+100ms);
    CHECK(!a.expire(now+249ms) && a.expire(now+250ms));
    CHECK(!a.sample() && !a.expire(now+300ms));
    CHECK(!b.expire(now+300ms) && b.sample());
    a.update(*first,now+350ms);
    CHECK(a.sample()->pressed(Button::UP));
    b.disconnect();
    CHECK(!b.sample());

    // Optional batch input for the cross-language checks.
    char op;
    while (std::cin >> op) {
        if (op == 'm') {
            MappedInput input;
            unsigned bits;
            double deadzone;
            if (!(std::cin >> bits >> deadzone)) return 2;
            for (std::size_t i=0; i<input.buttons.size(); ++i)
                input.buttons[i] = (bits & (1u << i)) != 0;
            for (auto& axis : input.axes) {
                std::int16_t raw;
                if (!(std::cin >> raw)) return 2;
                axis = raw;
            }
            auto report = decode_mapped(input, deadzone);
            CHECK(report && report->mapped);
            const auto& m = *report->mapped;
            CHECK(m.left && m.right && m.zl && m.zr);
            std::cout << report->buttons;
            for (auto stick : {*m.left, *m.right})
                for (auto axis : stick) std::cout << ' ' << std::lround(axis * 32768);
            for (auto trigger : {*m.zl, *m.zr}) std::cout << ' ' << std::lround(trigger * 32767);
        } else if (op == 'r') {
            int counter, high, low, pro;
            if (!(std::cin >> counter >> high >> low >> pro)) return 2;
            for (auto v : rumble(Byte(counter), high, low, pro ? Motor::Pro : Motor::JoyCon))
                std::cout << int(v) << ' ';
        } else {
            std::string hex;
            if (!(std::cin >> hex) || hex.size()%2) return 2;
            std::vector<Byte> bytes;
            for (std::size_t i=0;i<hex.size();i+=2)
                bytes.push_back(Byte(std::stoi(hex.substr(i,2),nullptr,16)));
            auto r = op=='u' ? usb.decode(bytes.data(),bytes.size())
                             : decode_common(bytes.data(),bytes.size());
            if (!r) { std::cout << "invalid\n"; continue; }
            std::cout << r->counter << ' ' << r->buttons;
            for (auto s : {r->left,r->right})
                if (s) std::cout << ' ' << s->x << ' ' << s->y;
            if (auto m=r->mouse)
                std::cout << ' ' << m->x << ' ' << m->y << ' ' << m->quality
                          << ' ' << m->distance << ' ' << m->lifted();
            if (auto p=r->power) std::cout << ' ' << p->millivolts << ' ' << p->charging;
            if (r->temperature) std::cout << ' ' << *r->temperature;
            if (r->motion) {
                for (int v : r->motion->accel) std::cout << ' ' << v;
                for (int v : r->motion->gyro) std::cout << ' ' << v;
            }
        }
        std::cout << '\n';
    }
}
