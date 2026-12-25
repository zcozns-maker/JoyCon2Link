#include <ucl/core.hpp>
#include <iostream>
#include <string>
#include <vector>

#define CHECK(x) do { if (!(x)) { std::cerr << "Failed: " #x << '\n'; return 1; } } while (0)

int main() {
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
        if (op == 'r') {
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
