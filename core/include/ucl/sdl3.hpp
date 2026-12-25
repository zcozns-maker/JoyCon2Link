// SPDX-License-Identifier: MIT
#pragma once
#include "player.hpp"
#include <SDL3/SDL_gamepad.h>
#include <array>
#include <cmath>

namespace ucl::sdl3 {
// An emulator can consume Steam's mapped input. A virtual-output bridge must
// avoid feeding the same input back through another emulated controller.
enum class Purpose { HostInput, VirtualOutput };
constexpr bool accepts(Purpose purpose, Uint64 steam_handle) noexcept {
    return purpose == Purpose::HostInput || steam_handle == 0;
}

// Steam Virtual Gamepad can have a zero handle outside Steam's process.
constexpr bool steam_mapped(Uint64 handle, Uint16 vendor, Uint16 product) noexcept {
    return handle != 0 || (vendor == 0x28de && product == 0x11ff);
}

inline bool steam_mapped(SDL_Gamepad* pad) {
    return steam_mapped(SDL_GetGamepadSteamHandle(pad), SDL_GetGamepadVendor(pad),
                        SDL_GetGamepadProduct(pad));
}

// Snapshot of the open SDL mapping, independent of catalog matches. This
// queries the host's SDL instance without enabling sensors or sending output.
struct Capabilities {
    Uint16 vendor{}, product{}, firmware{};
    SDL_JoystickConnectionState connection{};
    SDL_PowerState power{};
    std::optional<int> battery_percent;
    std::array<bool, SDL_GAMEPAD_BUTTON_COUNT> buttons{};
    std::array<bool, SDL_GAMEPAD_AXIS_COUNT> axes{};
    bool gyro{}, accelerometer{}, rumble{}, trigger_rumble{}, steam_input{};
    int touchpads{};
};

inline std::optional<Capabilities> capabilities(SDL_Gamepad* pad) {
    if (!pad || !SDL_GamepadConnected(pad)) return std::nullopt;
    Capabilities out;
    out.vendor = SDL_GetGamepadVendor(pad);
    out.product = SDL_GetGamepadProduct(pad);
    out.firmware = SDL_GetGamepadFirmwareVersion(pad);
    out.connection = SDL_GetGamepadConnectionState(pad);
    int percent = -1;
    out.power = SDL_GetGamepadPowerInfo(pad, &percent);
    if (percent >= 0 && percent <= 100) out.battery_percent = percent;
    for (int i = 0; i < SDL_GAMEPAD_BUTTON_COUNT; ++i)
        out.buttons[i] = SDL_GamepadHasButton(pad, SDL_GamepadButton(i));
    for (int i = 0; i < SDL_GAMEPAD_AXIS_COUNT; ++i)
        out.axes[i] = SDL_GamepadHasAxis(pad, SDL_GamepadAxis(i));
    out.gyro = SDL_GamepadHasSensor(pad, SDL_SENSOR_GYRO);
    out.accelerometer = SDL_GamepadHasSensor(pad, SDL_SENSOR_ACCEL);
    out.touchpads = SDL_GetNumGamepadTouchpads(pad);
    out.steam_input = steam_mapped(SDL_GetGamepadSteamHandle(pad), out.vendor, out.product);
    const auto props = SDL_GetGamepadProperties(pad);
    if (!props || out.touchpads < 0) return std::nullopt;
    out.rumble = SDL_GetBooleanProperty(props, SDL_PROP_GAMEPAD_CAP_RUMBLE_BOOLEAN, false);
    out.trigger_rumble = SDL_GetBooleanProperty(props, SDL_PROP_GAMEPAD_CAP_TRIGGER_RUMBLE_BOOLEAN, false);
    if (!SDL_GamepadConnected(pad)) return std::nullopt;
    return out;
}

// The host owns SDL initialization, event pumping and the gamepad lifetime.
inline std::optional<Report> read(SDL_Gamepad* pad, Purpose purpose, float deadzone = 0.f) {
    if (!pad || !SDL_GamepadConnected(pad) ||
        (purpose == Purpose::VirtualOutput && steam_mapped(pad)) ||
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
        const auto raw = axis(a);
        const float strength = raw > 0 ? raw / 32767.f : 0.f;
        if (strength > .35f) out.buttons |= static_cast<std::uint32_t>(button);
        return strength;
    };
    out.mapped = MappedAxes{
        stick(SDL_GAMEPAD_AXIS_LEFTX, SDL_GAMEPAD_AXIS_LEFTY),
        stick(SDL_GAMEPAD_AXIS_RIGHTX, SDL_GAMEPAD_AXIS_RIGHTY),
        trigger(SDL_GAMEPAD_AXIS_LEFT_TRIGGER, B::ZL),
        trigger(SDL_GAMEPAD_AXIS_RIGHT_TRIGGER, B::ZR)};
    // A Steam handoff during polling invalidates the whole bridge frame.
    if (!SDL_GamepadConnected(pad) ||
        (purpose == Purpose::VirtualOutput && steam_mapped(pad))) return std::nullopt;
    return out;
}
} // namespace ucl::sdl3
