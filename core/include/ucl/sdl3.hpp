// SPDX-License-Identifier: MIT
#pragma once
#include "player.hpp"
#include <SDL3/SDL_gamepad.h>
#include <cmath>

namespace ucl::sdl3 {
// An emulator can consume Steam's mapped input. A virtual-output bridge must
// avoid feeding the same input back through another emulated controller.
enum class Purpose { HostInput, VirtualOutput };
constexpr bool accepts(Purpose purpose, Uint64 steam_handle) noexcept {
    return purpose == Purpose::HostInput || steam_handle == 0;
}

// The host owns SDL initialization, event pumping and the gamepad lifetime.
inline std::optional<Report> read(SDL_Gamepad* pad, Purpose purpose, float deadzone = 0.f) {
    if (!pad || !SDL_GamepadConnected(pad) ||
        !accepts(purpose, SDL_GetGamepadSteamHandle(pad)) ||
        !std::isfinite(deadzone) || deadzone < 0 || deadzone >= 1) return std::nullopt;
    Report out;
    using B = Button;
    // Convert SDL positions to the upright Nintendo bit layout used by Report.
    // Preserve the physical position regardless of the printed face label.
    constexpr B map[] = {B::B, B::A, B::Y, B::X, B::MINUS, B::HOME, B::PLUS,
        B::STICK_L, B::STICK_R, B::L, B::R, B::UP, B::DOWN, B::LEFT, B::RIGHT,
        B::CAPTURE, B::GR, B::GL};
    static_assert(SDL_GAMEPAD_BUTTON_SOUTH == 0 && SDL_GAMEPAD_BUTTON_LEFT_PADDLE1 == 17);
    for (int i = 0; i <= SDL_GAMEPAD_BUTTON_LEFT_PADDLE1; ++i) {
        if (SDL_GetGamepadButton(pad, SDL_GamepadButton(i)))
            out.buttons |= static_cast<std::uint32_t>(map[i]);
    }
    auto axis = [pad](SDL_GamepadAxis a) { return SDL_GetGamepadAxis(pad, a); };
    auto stick = [&](SDL_GamepadAxis x, SDL_GamepadAxis y) -> std::optional<MappedAxes::Pair> {
        if (!SDL_GamepadHasAxis(pad, x) || !SDL_GamepadHasAxis(pad, y)) return std::nullopt;
        float a = axis(x) / 32768.f, b = -axis(y) / 32768.f;
        if (a*a + b*b < deadzone*deadzone) return MappedAxes::Pair{};
        return MappedAxes::Pair{a, b};
    };
    auto trigger = [&](SDL_GamepadAxis a, B button) -> std::optional<float> {
        if (!SDL_GamepadHasAxis(pad, a)) return std::nullopt;
        float strength = axis(a) / 32767.f;
        if (strength > .35f) out.buttons |= static_cast<std::uint32_t>(button);
        return strength;
    };
    out.mapped = MappedAxes{
        stick(SDL_GAMEPAD_AXIS_LEFTX, SDL_GAMEPAD_AXIS_LEFTY),
        stick(SDL_GAMEPAD_AXIS_RIGHTX, SDL_GAMEPAD_AXIS_RIGHTY),
        trigger(SDL_GAMEPAD_AXIS_LEFT_TRIGGER, B::ZL),
        trigger(SDL_GAMEPAD_AXIS_RIGHT_TRIGGER, B::ZR)};
    if (!SDL_GamepadConnected(pad)) return std::nullopt;
    return out;
}
} // namespace ucl::sdl3
