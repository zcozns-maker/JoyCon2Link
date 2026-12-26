// SPDX-License-Identifier: MIT
#pragma once
#include "core.hpp"
#include <cmath>
#include <tuple>

namespace ucl {
// SDL gamepad order, independent of SDL handles. Missing axes are distinct
// from centered axes. Sticks are LX, LY, RX, RY followed by LT and RT.
struct MappedInput {
    std::array<bool, 18> buttons{};
    std::array<std::optional<std::int16_t>, 6> axes{};
};

inline std::optional<Report> decode_mapped(const MappedInput& input, double deadzone = 0.) noexcept {
    if (!std::isfinite(deadzone) || deadzone < 0 || deadzone >= 1) return std::nullopt;
    Report out;
    using B = Button;
    // Convert physical positions to the upright Nintendo bit layout.
    constexpr B map[] = {B::B, B::A, B::Y, B::X, B::MINUS, B::HOME, B::PLUS,
        B::STICK_L, B::STICK_R, B::L, B::R, B::UP, B::DOWN, B::LEFT, B::RIGHT,
        B::CAPTURE, B::GR, B::GL};
    static_assert(sizeof(map) / sizeof(B) == std::tuple_size_v<decltype(input.buttons)>);
    for (std::size_t i = 0; i < input.buttons.size(); ++i)
        if (input.buttons[i]) out.buttons |= static_cast<std::uint32_t>(map[i]);

    auto stick = [&](int i) -> std::optional<MappedAxes::Pair> {
        if (!input.axes[i] || !input.axes[i+1]) return std::nullopt;
        // Single precision can round an inside sample onto the boundary.
        const double x = *input.axes[i] / 32768., y = -*input.axes[i+1] / 32768.;
        if (x*x + y*y < deadzone*deadzone) return MappedAxes::Pair{};
        return MappedAxes::Pair{float(x), float(y)};
    };
    auto trigger = [&](int i, B button) -> std::optional<float> {
        if (!input.axes[i]) return std::nullopt;
        const auto raw = *input.axes[i];
        const float strength = raw > 0 ? raw / 32767.f : 0.f;
        if (strength > .35f) out.buttons |= static_cast<std::uint32_t>(button);
        return strength;
    };
    out.mapped = MappedAxes{stick(0), stick(2), trigger(4, B::ZL), trigger(5, B::ZR)};
    return out;
}
} // namespace ucl
