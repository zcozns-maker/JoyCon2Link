// SPDX-License-Identifier: MIT
#include <ucl/ble.hpp>
#include "../examples/ble_stream.hpp"
#include <sstream>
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
    CHECK(!s.receive(data,16,t+499ms));
    CHECK(!s.receive(data,7,t+501ms));
    data[0] = 0x15;
    data[4] = 8;
    CHECK(s.receive(data,16,t+501ms));
    CHECK(s.sample()->pressed(ucl::Button::A));
    Output output;
    std::ostringstream messages;
    output.update(messages,2,s);
    const auto first=messages.str();
    CHECK(first.find("\"slot\":2,\"online\":true")!=std::string::npos);
    output.update(messages,2,s);
    CHECK(messages.str()==first);
    data[4] = data[5] = data[6] = data[7] = 0;
    CHECK(!s.receive(data,16,t+500ms));
    CHECK(s.sample()->pressed(ucl::Button::A) && s.reports() == 1);
    CHECK(s.tick(t+751ms) == Action::None && !s.sample());
    output.update(messages,2,s);
    output.clear(messages,2);
    CHECK(messages.str()==first+"{\"v\":1,\"slot\":2,\"online\":false,\"buttons\":0}\n");
    CHECK(!s.receive(data,16,t+750ms) && !s.sample() && s.reports() == 1);
    CHECK(s.receive(data,16,t+751ms));
    CHECK(s.sample() && s.sample()->buttons==0);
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
    return 0;
}
