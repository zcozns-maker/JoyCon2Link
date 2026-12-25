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
