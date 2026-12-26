// SPDX-License-Identifier: MIT
// UCL contributors. ViGEmClient notification ABI, vgamepad (core/CREDITS.md).
#pragma once
#include <atomic>
#include <chrono>
#include <string>
#include <ucl/feedback.hpp>
namespace ucl {
struct MotorState {
    std::atomic<unsigned long long> value{};
    static unsigned now() {return unsigned(std::chrono::duration_cast<std::chrono::milliseconds>(
        std::chrono::steady_clock::now().time_since_epoch()).count());}
    void set(unsigned lo,unsigned hi) {value.store((static_cast<unsigned long long>(now())<<16)|(lo<<8)|hi);}
    unsigned read() const {
        auto v=value.load();
        return now()-unsigned(v>>16)<300?unsigned(v&65535):0;
    }
};
struct MotorSink {
    unsigned previous=0;
    void update(Feedback& f,unsigned v) {
        if(v==previous) return;
        previous=v;
        f.accept("R "+std::to_string((v>>8)*453/255)+" "+std::to_string((v&255)*453/255)+" 300",
                 std::chrono::steady_clock::now());
    }
};
}
