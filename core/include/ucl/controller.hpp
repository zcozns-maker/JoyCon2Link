// SPDX-License-Identifier: MIT
#pragma once
#include "mapped.hpp"
#include <algorithm>

namespace ucl {
// Input layout reference: github.com/ghlre/GHLtarUtility/blob/master/PS3Guitar.cs.
// These fields belong to the PS3/Wii U USB receiver, never to a Valve RF frame.
struct SixFretInput {
    std::uint32_t buttons{};
    double tilt{}, whammy{};
};

inline std::optional<SixFretInput> decode_ghlive(const Byte* data, std::size_t size) noexcept {
    if (!data) return std::nullopt;
    if (size==28 && data[0]==0) { ++data; --size; }
    if (size!=27) return std::nullopt;
    SixFretInput out;
    using B=Button;
    constexpr B frets[]={B::A,B::Y,B::L,B::R,B::B,B::X};
    for (unsigned i=0;i<6;i++)
        if (data[0] & (1u<<i)) out.buttons |= static_cast<std::uint32_t>(frets[i]);
    auto set=[&](B b) { out.buttons |= static_cast<std::uint32_t>(b); };
    if (data[1]&1) set(B::MINUS);
    if (data[1]&2) set(B::PLUS);
    if (data[1]&4) set(B::STICK_L);
    if (data[1]&16) set(B::HOME);
    if (data[4]==0) set(B::UP);
    if (data[4]==255) set(B::DOWN);
    const auto axis=[](int v) { return (v-128)/(v<128 ? 128. : 127.); };
    out.tilt=axis(data[19]);
    out.whammy=axis(data[6]);
    return out;
}

// The host persists one profile per controller and adapter, separately from OS bonds.
// Keep the six address bytes in display order. Address type is a transport hint.
using AddressBytes = std::array<Byte,6>;
struct PeerProfile {
    AddressBytes address{};
    std::optional<AddressBytes> host;
    double deadzone = .08;
    double requested_ms = 0; // zero selects Auto
    bool ignored = false;
    bool allows(std::optional<AddressBytes> advertised, bool explicit_repair = false) const noexcept {
        return !ignored && (!host || !advertised || *advertised == AddressBytes{} ||
                            *host == *advertised || explicit_repair);
    }
};

inline double retry_seconds(double previous) noexcept {
    return previous > 0 && std::isfinite(previous) ? std::min(15., previous * 2.) : 2.;
}

// Select the next slower configured interval, never overriding a manual request.
inline double fallback_ms(double active, const double* values, std::size_t count) noexcept {
    double best = 0;
    if (!values || !std::isfinite(active) || active < 7.5) return 0;
    for (std::size_t i = 0; i < count; ++i) {
        const double v = values[i];
        if (v > active && v <= 30 && (!best || v < best)) best = v;
    }
    return best;
}

class Recovery {
    using Time = std::chrono::steady_clock::time_point;
    std::array<Time, 3> events{};
    unsigned used = 0;
    double limit = 0;
    Time expiry{};
public:
    void reset() noexcept { *this = Recovery{}; }
    double minimum_ms(Time now) const noexcept { return now < expiry ? limit : 0; }
    double timeout(Time now, const PeerProfile& profile, double active,
                   const double* choices, std::size_t count, bool sleeping = false) noexcept {
        if (sleeping || profile.ignored || profile.requested_ms != 0) {
            used = 0;
            return 0;
        }
        if (used && now < events[used-1]) return 0;
        events[used++] = now;
        if (used < 3) return 0;
        if (now - events[0] >= std::chrono::minutes(2)) {
            events[0] = events[1]; events[1] = now; used = 2;
            return 0;
        }
        used = 0;
        const double next = fallback_ms(std::max(active, minimum_ms(now)), choices, count);
        if (next) { limit = next; expiry = now + std::chrono::minutes(10); }
        return next;
    }
};

// The host validates physical endpoints, discovers adapters and owns their handles.
// Dedicated Switch 2 sessions and Windows gamepads can operate concurrently.
enum class Reader : int { System, Grip, Hid, Sdl };
inline Reader reader(unsigned vid, unsigned pid, bool system_reserved,
                     bool hid_supported, bool sdl_enabled) noexcept {
    if (system_reserved || vid == 0x045e) return Reader::System;
    if (vid == 0x057e && (pid == 0x2066 || pid == 0x2067)) return Reader::Grip;
    if (hid_supported) return Reader::Hid;
    if (vid == 0x054c && pid == 0x05c4) return Reader::System;
    return sdl_enabled ? Reader::Sdl : Reader::System;
}

// Prefer another enabled reader only for non-reserved gamepad interfaces.
inline Reader prefer_reader(unsigned vid, unsigned pid, bool reserved, bool hid,
                            bool sdl, bool prefer_sdl) noexcept {
    const auto route = reader(vid,pid,reserved,hid,sdl);
    if (route == Reader::Hid && sdl && prefer_sdl) return Reader::Sdl;
    return route;
}

// An existing radio bond cannot be copied to a different radio.
// The caller passes an eligible set after excluding ambiguous USB identities.
inline int choose_radio(unsigned eligible, unsigned used0, unsigned used1,
                        unsigned capacity, int preferred=-1) noexcept {
    if (!capacity || capacity>7) return -1;
    const bool a=(eligible & 1) && used0<capacity;
    const bool b=(eligible & 2) && used1<capacity;
    if (!a) return b ? 1 : -1;
    if (!b) return 0;
    if (preferred==0 || preferred==1) return preferred;
    return used0<=used1 ? 0 : 1;
}

inline double response_axis(double value, double dead, double exponent) noexcept {
    if (!std::isfinite(value) || !std::isfinite(dead) || !std::isfinite(exponent)) return 0;
    dead=std::clamp(dead,0.,.8);
    const auto t=std::clamp((std::abs(value)-dead)/(1.-dead),0.,1.);
    return std::copysign(std::pow(t,std::clamp(exponent,.25,4.)),value);
}

// Classic host policy. Reconnecting is allowed only with an existing bond.
// Re-pairing requires a fresh explicit selection even after a failed wake.
enum class ClassicAction { Stop, Pair, Dial, Retry };
inline ClassicAction classic_action(bool selected, bool bonded, bool paused,
                                    bool failed) noexcept {
    if (paused) return ClassicAction::Stop;
    if (selected && !failed) return ClassicAction::Pair;
    if (!bonded) return ClassicAction::Stop;
    return failed ? ClassicAction::Retry : ClassicAction::Dial;
}

// One complete input transaction from an existing Classic HID interrupt channel.
// Return the length of the unwrapped report at offset 1, or zero on rejection.
inline std::size_t classic_input(const Byte* p, std::size_t size) noexcept {
    return p && size >= 3 && size <= 1025 && p[0] == 0xa1 ? size - 1 : 0;
}

// Reserve occupied players, then choose an available remembered seat or first free.
inline int vacant_player(unsigned occupied, int preferred, unsigned count) noexcept {
    if (!count || count > 4) return -1;
    if (preferred >= 0 && unsigned(preferred) < count && !(occupied & (1u << preferred)))
        return preferred;
    for (unsigned i=0; i<count; ++i) if (!(occupied & (1u << i))) return int(i);
    return -1;
}

struct ButtonRoute { std::uint32_t source, target; };
inline std::uint32_t remap(std::uint32_t buttons, const ButtonRoute* routes,
                           std::size_t count) noexcept {
    if (!routes) return buttons;
    std::uint32_t clear = 0, set = 0;
    for (std::size_t i = 0; i < count; ++i) {
        clear |= routes[i].source;
        if (buttons & routes[i].source) set |= routes[i].target;
    }
    return (buttons & ~clear) | set;
}

enum class Connection { Unknown, USB, Bluetooth, Receiver };
struct BatteryReading {
    int percent = -1; // midpoint estimate, -1 if unavailable
    int charge = 0;
    Connection connection = Connection::Unknown;
};

// Full report formats documented by the Linux hid-playstation driver.
inline BatteryReading sony_power(unsigned vid, unsigned pid, const Byte* p, std::size_t n) noexcept {
    if (!p || !n || vid != 0x054c) return {};
    const bool usb = n == 64 && p[0] == 1;
    auto link = usb ? Connection::USB : Connection::Bluetooth;
    int mode, level;
    if (pid == 0x0ce6 || pid == 0x0df2) {
        if (!usb && !(n == 78 && p[0] == 0x31)) return {};
        const auto status = p[usb ? 53 : 54];
        mode = status >> 4; level = status & 15;
    } else if (pid == 0x05c4 || pid == 0x09cc || pid == 0x0ba0) {
        if (!usb && !(n == 78 && p[0] == 0x11)) return {};
        if (usb && pid == 0x0ba0) link = Connection::Receiver;
        const auto status = p[usb ? 30 : 32];
        level = status & 15;
        mode = (status & 16) ? (level == 11 ? 2 : 1) : 0;
    } else return {};
    if (mode == 2) return {100, 0x20, link};
    if (mode > 1 || level > 10) return {-1, 0, link};
    return {std::min(100, 10 * level + 5), mode ? 0x34 : 0, link};
}

// XINPUT_STATE bytes supplied by a host. This function never polls a Windows slot.
// Preserve literal Xbox button labels for the diagnostics display.
inline std::optional<Report> xinput_diagnostic(const Byte* p, std::size_t n) noexcept {
    if (!p || n != 16) return std::nullopt;
    Report result;
    using B = Button;
    constexpr B keys[] = {B::UP,B::DOWN,B::LEFT,B::RIGHT,B::PLUS,B::MINUS,B::STICK_L,
        B::STICK_R,B::L,B::R,B{},B{},B::A,B::B,B::X,B::Y};
    const auto flags = detail::word(p+4);
    for (int i=0; i<16; ++i)
        if (flags & (1u << i)) result.buttons |= static_cast<std::uint32_t>(keys[i]);
    if (p[6] > 30) result.buttons |= static_cast<std::uint32_t>(B::ZL);
    if (p[7] > 30) result.buttons |= static_cast<std::uint32_t>(B::ZR);
    auto axis = [&](int i) {
        int v = detail::word(p+i);
        return v >= 32768 ? (v-65536)/32768.f : v/32767.f;
    };
    result.mapped = MappedAxes{MappedAxes::Pair{axis(8),axis(10)},
                               MappedAxes::Pair{axis(12),axis(14)}, p[6]/255.f, p[7]/255.f};
    return result;
}
} // namespace ucl
