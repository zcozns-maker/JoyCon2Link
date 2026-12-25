// SPDX-License-Identifier: MIT
#pragma once
#include <array>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <optional>

namespace ucl {
using Byte = std::uint8_t;
enum class Button : std::uint32_t {
    Y=1, X=2, B=4, A=8, SR_R=16, SL_R=32, R=64, ZR=128,
    MINUS=256, PLUS=512, STICK_R=1024, STICK_L=2048, HOME=4096,
    CAPTURE=8192, CHAT=16384, DOWN=0x10000, UP=0x20000, RIGHT=0x40000,
    LEFT=0x80000, SR_L=0x100000, SL_L=0x200000, L=0x400000,
    ZL=0x800000, GR=0x1000000, GL=0x2000000
};

struct Stick { int x, y; };
struct Mouse {
    int x, y, quality, distance;
    bool lifted() const noexcept {
        return distance >= 0x0c00 || (distance == 0xff && quality == 0);
    }
};
struct Motion { std::array<int,3> accel, gyro; };
struct Power { int millivolts, charging; };
// Host-mapped input remains separate from native 12-bit stick readings.
struct MappedAxes {
    using Pair = std::array<float,2>;
    std::optional<Pair> left, right;
    std::optional<float> zl, zr;
};
struct Report {
    std::uint32_t counter{}, buttons{};
    std::optional<Stick> left, right;
    std::optional<Mouse> mouse;
    std::optional<Motion> motion;
    std::optional<Power> power;
    std::optional<int> temperature;
    std::optional<MappedAxes> mapped;
    bool pressed(Button b) const noexcept {
        return (buttons & static_cast<std::uint32_t>(b)) != 0;
    }
};

namespace detail {
inline int word(const Byte* p) noexcept { return p[0] | (p[1] << 8); }
inline int signed_word(const Byte* p) noexcept { return (word(p) ^ 32768) - 32768; }
inline std::uint32_t dword(const Byte* p) noexcept {
    return std::uint32_t(word(p)) | (std::uint32_t(word(p+2)) << 16);
}
inline Stick stick(const Byte* p) noexcept {
    return {word(p) & 4095, word(p+1) >> 4};
}
} // namespace detail

// BLE common payload, excluding any report ID. A short packet has no missing-field defaults.
inline std::optional<Report> decode_common(const Byte* p, std::size_t n) noexcept {
    if (!p || n < 8) return std::nullopt;
    Report r;
    r.counter = detail::dword(p);
    r.buttons = detail::dword(p+4) & 0x03ffffffu;
    if (n >= 16) {
        r.left = detail::stick(p+10);
        r.right = detail::stick(p+13);
    }
    if (n >= 24) r.mouse = Mouse{detail::word(p+16), detail::word(p+18),
                                 detail::word(p+20), detail::word(p+22)};
    if (n >= 34) r.power = Power{detail::word(p+31), p[33]};
    if (n >= 48) r.temperature = detail::signed_word(p+46);
    if (n >= 60) {
        Motion m{};
        for (int i=0; i<3; ++i) {
            m.accel[i] = detail::signed_word(p+48+2*i);
            m.gyro[i] = detail::signed_word(p+54+2*i);
        }
        r.motion = m;
    }
    return r;
}

// One decoder per physical USB stream. Reset on device replacement or reconnect.
class UsbDecoder {
    struct Counter {
        int last = -1;
        std::uint32_t total = 0;
        std::uint32_t advance(Byte b) noexcept {
            if (last >= 0) total += (int(b) + 256 - last) % 256;
            last = b;
            return total;
        }
    };
    Counter counters[2]{};
public:
    void reset() noexcept { *this = UsbDecoder{}; }
    std::optional<Report> decode(const Byte* p, std::size_t n) noexcept {
        if (!p || !n) return std::nullopt;
        if (*p == 5) return decode_common(p+1,n-1);
        if (n < 9 || (*p != 7 && *p != 8)) return std::nullopt;
        const bool left = *p == 7;
        using B = Button;
        static constexpr B mapping[2][8] = {
            {B::DOWN,B::RIGHT,B::LEFT,B::UP,B::L,B::ZL,B::MINUS,B::STICK_L},
            {B::B,B::A,B::Y,B::X,B::R,B::ZR,B::PLUS,B::STICK_R}
        };
        Report r;
        const int side = left ? 0 : 1;
        r.counter = counters[side].advance(p[1]);
        auto add = [&](B b) { r.buttons |= static_cast<std::uint32_t>(b); };
        for (int i=0; i<8; ++i)
            if (p[3] & (1 << i)) add(mapping[side][i]);
        if (p[4] & 128) add(left ? B::SL_L : B::SL_R);
        if (p[4] & 64) add(left ? B::SR_L : B::SR_R);
        if (p[4] & 1) add(left ? B::CAPTURE : B::HOME);
        if (!left && (p[4] & 16)) add(B::CHAT);
        (left ? r.left : r.right) = detail::stick(p+6);
        const int level = (p[2] >> 2) & 15;
        r.power = Power{3300 + 100*(level > 9 ? 9 : level),
                        (p[2] & 2) ? 0x34 : ((p[2] & 1) ? 0x20 : 0)};
        return r;
    }
};

// Call expire from the host's polling loop even when no new packets arrive.
class InputState {
    using Clock = std::chrono::steady_clock;
    Clock::time_point last = Clock::time_point::min();
    std::optional<Report> current;
public:
    // Compare host timestamps, never wrapping device counters. Equal times
    // are valid when the host drains several packets in one poll.
    bool can_update(Clock::time_point now) const noexcept { return now >= last; }
    bool try_update(const Report& report, Clock::time_point now) noexcept {
        if (!can_update(now)) return false;
        current = report;
        last = now;
        return true;
    }
    void update(const Report& report, Clock::time_point now) noexcept {
        try_update(report, now);
    }
    const std::optional<Report>& sample() const noexcept { return current; }
    void disconnect() noexcept {
        current.reset();
        last = Clock::time_point::min();
    }
    bool expire(Clock::time_point now,
                std::chrono::milliseconds timeout = std::chrono::milliseconds(250)) noexcept {
        if (!current || now < last || now-last < timeout) return false;
        current.reset();
        last = now; // A queued packet from before expiry cannot restore input.
        return true;
    }
};

enum class Motor : Byte { JoyCon = 1, Pro = 2 };
inline std::array<Byte,17> rumble(Byte counter, int high, int low,
                                  Motor motor = Motor::JoyCon) noexcept {
    auto cap = [](int a) -> std::uint64_t { return a < 0 ? 0 : (a > 453 ? 453 : a); };
    const auto bits = 0x187ull | (cap(high)<<10) | (0x112ull<<20) | (cap(low)<<30);
    std::array<Byte,17> out{};
    out[0] = static_cast<Byte>(motor);
    out[1] = static_cast<Byte>(0x50 | (counter & 15));
    for (int i=0; i<5; ++i) out[2+i] = static_cast<Byte>(bits >> (8*i));
    return out;
}
} // namespace ucl
