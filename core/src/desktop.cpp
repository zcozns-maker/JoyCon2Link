// SPDX-License-Identifier: MIT
// Transport-free C ABI for the UCL desktop client. Packet credits in core/CREDITS.md.
#include <ucl/core.hpp>
#include <algorithm>
#if defined(_WIN32)
#define UCL_EXPORT __declspec(dllexport)
#else
#define UCL_EXPORT __attribute__((visibility("default")))
#endif

extern "C" UCL_EXPORT int ucl_rumble_v1(unsigned char* output, std::size_t capacity,
    int counter, int high, int low, int motor) noexcept {
    if (!output || capacity < 17 || (motor != 1 && motor != 2)) return 0;
    auto packet = ucl::rumble(static_cast<ucl::Byte>(counter), high, low,
                              motor == 2 ? ucl::Motor::Pro : ucl::Motor::JoyCon);
    std::copy(packet.begin(), packet.end(), output);
    return static_cast<int>(packet.size());
}

// Fixed-width values keep the ABI independent of C++ optional and structure padding.
// Flags: sticks, optical mouse, power, temperature and motion (in that order).
extern "C" UCL_EXPORT int ucl_decode_v1(const ucl::Byte* data, std::size_t size,
    std::int64_t* out, std::size_t capacity) noexcept {
    if (!out || capacity < 20) return 0;
    const auto report = ucl::decode_common(data, size);
    if (!report) return 0;
    const auto& r = *report;
    std::fill_n(out, 20, 0);
    out[1] = r.counter;
    out[2] = r.buttons;
    if (r.left && r.right) {
        out[0] |= 1;
        out[3] = r.left->x;
        out[4] = r.left->y;
        out[5] = r.right->x;
        out[6] = r.right->y;
    }
    if (r.mouse) {
        out[0] |= 2;
        out[7] = r.mouse->x;
        out[8] = r.mouse->y;
        out[9] = r.mouse->quality;
        out[10] = r.mouse->distance;
    }
    if (r.power) {
        out[0] |= 4;
        out[11] = r.power->millivolts;
        out[12] = r.power->charging;
    }
    if (r.temperature) {
        out[0] |= 8;
        out[13] = *r.temperature;
    }
    if (r.motion) {
        out[0] |= 16;
        std::copy_n(r.motion->accel.begin(), 3, out+14);
        std::copy_n(r.motion->gyro.begin(), 3, out+17);
    }
    return 20;
}
