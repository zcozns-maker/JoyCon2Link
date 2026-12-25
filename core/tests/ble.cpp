// SPDX-License-Identifier: MIT
#include <ucl/ble.hpp>
using namespace ucl::ble;
using namespace std::chrono_literals;
#define CHECK(expr) do { if (!(expr)) return __LINE__; } while (false)
int main() {
    ucl::Byte data[16] = {1,0,3,0x7e,5,0x67,0x20};
    CHECK(!identify(0x553,nullptr,16));
    CHECK(!identify(0x553,data,15));
    CHECK(!identify(1,data,16));
    CHECK(identify(0x553,data,16)->model == Model::Left);
    data[5] = 0x66;
    CHECK(identify(0x553,data,16)->model == Model::Right);
    data[5] = 0x69;
    CHECK(identify(0x553,data,16)->sync);
    data[15] = 1;
    CHECK(!identify(0x553,data,16)->sync);
    data[5] = 0x73;
    CHECK(!identify(0x553,data,16));
    CHECK(feature(false)[0] == 12 && feature(false)[3] == 2);
    CHECK(feature(true)[0] == 12 && feature(true)[3] == 4);
    Session s;
    std::chrono::steady_clock::time_point t{};
    s.begin(t,1);
    CHECK(s.tick(t) == Action::Connect);
    CHECK(s.selected(t));
    CHECK(!s.selected(t));
    CHECK(!s.receive(data,16,t));
    CHECK(s.tick(t+499ms) == Action::None);
    CHECK(s.tick(t+500ms) == Action::Activate);
    CHECK(!s.receive(data,7,t+501ms));
    data[0] = 0x15;
    data[4] = 8;
    CHECK(s.receive(data,16,t+501ms));
    CHECK(s.sample()->pressed(ucl::Button::A));
    CHECK(s.tick(t+751ms) == Action::None && !s.sample());
    CHECK(s.receive(data,16,t+800ms));
    s.failed(t+801ms);
    CHECK(!s.sample() && !s.receive(data,16,t+802ms));
    CHECK(s.tick(t+2800ms) == Action::None);
    CHECK(s.tick(t+2801ms) == Action::Connect);
    CHECK(s.tick(t+17801ms) == Action::Close);
    CHECK(s.phase() == Phase::End);
    s.begin(t);
    CHECK(s.tick(t) == Action::Connect && s.selected(t));
    CHECK(s.tick(t+500ms) == Action::Activate);
    CHECK(s.tick(t+5500ms) == Action::Close);
    CHECK(s.phase() == Phase::End && !s.reports());
    s.begin(t,3);
    s.stop();
    CHECK(s.tick(t+100s) == Action::None);
    // Hold A through a silent link, then reconnect with a neutral first sample.
    s.begin(t, 1);
    CHECK(s.tick(t) == Action::Connect && s.selected(t));
    CHECK(s.tick(t+500ms) == Action::Activate);
    ucl::Byte held[8] = {0, 0, 0, 0, 8, 0, 0, 0};
    CHECK(s.receive(held, sizeof held, t+510ms));
    CHECK(s.tick(t+759ms) == Action::None);
    CHECK(s.sample() && s.sample()->pressed(ucl::Button::A));
    CHECK(s.tick(t+760ms) == Action::None && !s.sample());
    CHECK(s.phase() == Phase::Streaming);
    CHECK(!s.receive(held, 7, t+3509ms)); // Invalid input cannot extend the deadline.
    CHECK(!s.receive(held, sizeof held, t+3510ms));
    CHECK(s.tick(t+3510ms) == Action::Close);
    CHECK(s.phase() == Phase::Retry && !s.sample());
    CHECK(s.tick(t+5509ms) == Action::None);
    CHECK(s.tick(t+5510ms) == Action::Connect);
    CHECK(s.selected(t+5520ms));
    CHECK(!s.receive(held, sizeof held, t+6019ms));
    CHECK(s.tick(t+6020ms) == Action::Activate);
    const ucl::Byte neutral[8]{};
    CHECK(s.receive(neutral, sizeof neutral, t+6021ms));
    CHECK(s.sample() && s.sample()->buttons == 0);
    CHECK(s.reports() == 2);
    CHECK(s.tick(t+9021ms) == Action::Close);
    CHECK(!s.sample() && s.phase() == Phase::End);
    CHECK(s.tick(t+30s) == Action::None);
    return 0;
}
