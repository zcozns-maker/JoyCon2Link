// SPDX-License-Identifier: MIT
#pragma once
#include "mapped.hpp"
#include "player.hpp"
#include <SDL3/SDL_gamepad.h>
#include <algorithm>
#include <array>
#include <cmath>
#include <string_view>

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

// A remapper can expose a physical-looking VID/PID and no Steam handle.
// Match explicit output markers in either SDL field without allocating.
inline bool output_marker(const char* field) noexcept {
    if (!field) return false;
    const std::string_view text(field);
    constexpr std::string_view markers[] = {
        "virtual gamepad", "virtual controller", "virtual xbox",
        "vigem", "joycon2link", "ucl gamepad", "uinput", "vxbox"
    };
    const auto matches = [](char c, char lower) {
        return (c >= 'A' && c <= 'Z' ? c + ('a' - 'A') : c) == lower;
    };
    for (auto marker : markers)
        if (std::search(text.begin(), text.end(), marker.begin(), marker.end(), matches) != text.end())
            return true;
    return false;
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
inline std::optional<Report> read(SDL_Gamepad* pad, Purpose purpose, double deadzone = 0.) {
    if (!pad || !std::isfinite(deadzone) || deadzone < 0 || deadzone >= 1) return std::nullopt;
    const auto readable = [&] {
        return SDL_GamepadConnected(pad) && (purpose == Purpose::HostInput ||
            (!steam_mapped(pad) && !output_marker(SDL_GetGamepadName(pad)) &&
             !output_marker(SDL_GetGamepadPath(pad))));
    };
    if (!readable()) return std::nullopt;
    static_assert(SDL_GAMEPAD_BUTTON_SOUTH == 0 && SDL_GAMEPAD_BUTTON_LEFT_PADDLE1 == 17);
    static_assert(SDL_GAMEPAD_AXIS_LEFTX == 0 && SDL_GAMEPAD_AXIS_RIGHT_TRIGGER == 5);
    MappedInput input;
    for (int i = 0; i <= SDL_GAMEPAD_BUTTON_LEFT_PADDLE1; ++i)
        input.buttons[i] = SDL_GetGamepadButton(pad, SDL_GamepadButton(i));
    for (int i = 0; i <= SDL_GAMEPAD_AXIS_RIGHT_TRIGGER; ++i) {
        const auto axis = SDL_GamepadAxis(i);
        if (SDL_GamepadHasAxis(pad, axis)) input.axes[i] = SDL_GetGamepadAxis(pad, axis);
    }
    // A Steam or remapper handoff invalidates the whole bridge frame.
    if (!readable()) return std::nullopt;
    return decode_mapped(input, deadzone);
}
} // namespace ucl::sdl3
