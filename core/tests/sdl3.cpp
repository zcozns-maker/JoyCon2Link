// SPDX-License-Identifier: MIT
#include <ucl/sdl3.hpp>
#include <SDL3/SDL.h>
#include <iostream>

#define CHECK(x) do { if (!(x)) { std::cerr << #x << ": " << SDL_GetError() << '\n'; return 1; } } while (false)
int main() {
    using namespace ucl;
    using namespace ucl::sdl3;
    static_assert(accepts(Purpose::HostInput, 1));
    static_assert(!accepts(Purpose::VirtualOutput, Uint64{1} << 42));
    static_assert(accepts(Purpose::VirtualOutput, 0));
    static_assert(steam_mapped(0, 0x28de, 0x11ff));
    static_assert(!steam_mapped(0, 0x28de, 0x1102));
    static_assert(steam_mapped(Uint64{1} << 42, 0x054c, 0x0ce6));
    CHECK(!output_marker(nullptr) && !output_marker("Steam Controller"));
    CHECK(!output_marker("Valve Steam Deck") && !output_marker("UCL software check"));
    CHECK(output_marker("hid/ViGEmBus/01") && output_marker("/dev/uinput"));
    CHECK(output_marker("vXbox") && output_marker("JoyCon2Link"));
    CHECK(!capabilities(nullptr));
    CHECK(!read(nullptr, Purpose::HostInput));
    CHECK(SDL_Init(SDL_INIT_GAMEPAD));
    SDL_VirtualJoystickDesc desc{};
    SDL_INIT_INTERFACE(&desc);
    desc.type = SDL_JOYSTICK_TYPE_GAMEPAD;
    desc.naxes = SDL_GAMEPAD_AXIS_COUNT;
    desc.nbuttons = SDL_GAMEPAD_BUTTON_COUNT;
    SDL_VirtualJoystickSensorDesc gyro{SDL_SENSOR_GYRO, 60.f};
    SDL_VirtualJoystickTouchpadDesc touch{};
    touch.nfingers = 2;
    desc.nsensors = desc.ntouchpads = 1;
    desc.sensors = &gyro;
    desc.touchpads = &touch;
    desc.vendor_id = 0x1234;
    desc.product_id = 0x4321;
    int motor_calls = 0;
    desc.userdata = &motor_calls;
    desc.Rumble = [](void* ctx, Uint16, Uint16) {
        ++*static_cast<int*>(ctx);
        return true;
    };
    desc.name = "UCL software check";
    auto id = SDL_AttachVirtualJoystick(&desc);
    CHECK(id);
    auto* pad = SDL_OpenGamepad(id);
    CHECK(pad);
    auto caps = capabilities(pad);
    CHECK(caps && caps->vendor == 0x1234 && caps->product == 0x4321);
    CHECK(caps->gyro && !caps->accelerometer && caps->touchpads == 1);
    CHECK(caps->rumble && !caps->trigger_rumble && motor_calls == 0);
    CHECK(!SDL_GamepadSensorEnabled(pad, SDL_SENSOR_GYRO));
    CHECK(caps->buttons[SDL_GAMEPAD_BUTTON_EAST] && caps->axes[SDL_GAMEPAD_AXIS_LEFT_TRIGGER]);
    CHECK(!caps->battery_percent);
    auto* joystick = SDL_GetGamepadJoystick(pad);
    CHECK(!read(pad, Purpose::HostInput, 1.f));
    CHECK(SDL_SetJoystickVirtualButton(joystick, SDL_GAMEPAD_BUTTON_EAST, true));
    CHECK(SDL_SetJoystickVirtualAxis(joystick, SDL_GAMEPAD_AXIS_LEFTY, -32768));
    CHECK(SDL_SetJoystickVirtualAxis(joystick, SDL_GAMEPAD_AXIS_RIGHTX, 33));
    CHECK(SDL_SetJoystickVirtualAxis(joystick, SDL_GAMEPAD_AXIS_LEFT_TRIGGER, 32767));
    SDL_UpdateGamepads();
    auto report = read(pad, Purpose::HostInput, .06f);
    CHECK(report && pressed(*report, Face::East) && !pressed(*report, Face::South));
    CHECK(report->mapped && report->mapped->left && report->mapped->right);
    CHECK((*report->mapped->left)[1] == 1.f && (*report->mapped->right)[0] == 0.f);
    CHECK(report->pressed(Button::ZL) && report->mapped->zl == 1.f);
    // SDL maps signed joystick axes to unsigned gamepad trigger travel.
    // Check the analog sample independently from the digital press bit.
    for (int value : {-32768, -9832, -9830, 0, 16384, 32767}) {
        CHECK(SDL_SetJoystickVirtualAxis(joystick, SDL_GAMEPAD_AXIS_RIGHT_TRIGGER, Sint16(value)));
        SDL_UpdateGamepads();
        const int raw = SDL_GetGamepadAxis(pad, SDL_GAMEPAD_AXIS_RIGHT_TRIGGER);
        auto frame = read(pad, Purpose::VirtualOutput);
        CHECK(frame && frame->mapped && frame->mapped->zr);
        CHECK(*frame->mapped->zr == raw / 32767.f);
        CHECK(frame->pressed(Button::ZR) == (raw > 11468));
        CHECK(frame->pressed(Button::ZL) && frame->mapped->zl == 1.f);
    }
    PlayersTable<> players;
    CHECK(players.reserve(1,0,Part::Full));
    auto route = players.claim(1);
    CHECK(route && !players.claim(1));
    CHECK(players.submit(*route,*report,{}));
    CHECK(SDL_DetachVirtualJoystick(id));
    SDL_UpdateGamepads();
    CHECK(!read(pad, Purpose::HostInput));
    CHECK(players.close(*route) && !players.sample(0,Part::Full));
    CHECK(!capabilities(pad));
    SDL_CloseGamepad(pad);

    // A new mapping must not inherit the previous controller's features.
    SDL_VirtualJoystickDesc small{};
    SDL_INIT_INTERFACE(&small);
    small.type = SDL_JOYSTICK_TYPE_GAMEPAD;
    small.name = "UCL minimal pad";
    small.nbuttons = 2;
    small.button_mask = (1u << SDL_GAMEPAD_BUTTON_SOUTH) | (1u << SDL_GAMEPAD_BUTTON_EAST);
    id = SDL_AttachVirtualJoystick(&small);
    CHECK(id);
    pad = SDL_OpenGamepad(id);
    CHECK(pad);
    auto limited = capabilities(pad);
    CHECK(limited && !limited->gyro && !limited->accelerometer && limited->touchpads == 0);
    CHECK(!limited->rumble && !limited->trigger_rumble && !limited->steam_input);
    CHECK(limited->buttons[SDL_GAMEPAD_BUTTON_SOUTH] && !limited->buttons[SDL_GAMEPAD_BUTTON_NORTH]);
    CHECK(!limited->axes[SDL_GAMEPAD_AXIS_LEFTX]);
    auto minimal = read(pad, Purpose::VirtualOutput);
    CHECK(minimal && minimal->mapped && !minimal->mapped->left && !minimal->mapped->zl);
    SDL_CloseGamepad(pad);
    CHECK(SDL_DetachVirtualJoystick(id));
    // A host can consume virtual input. A bridge must not feed it back
    // even when the driver reports an unrelated hardware ID.
    small.vendor_id = 0x1234;
    small.product_id = 0x2345;
    for (auto name : {"Steam Virtual Gamepad", "UCL Gamepad", "Virtual Xbox 360 Controller",
                      "Virtual Controller", "Remapper Virtual Gamepad"}) {
        small.name = name;
        id = SDL_AttachVirtualJoystick(&small);
        CHECK(id);
        pad = SDL_OpenGamepad(id);
        CHECK(pad && read(pad, Purpose::HostInput));
        CHECK(!read(pad, Purpose::VirtualOutput));
        SDL_CloseGamepad(pad);
        CHECK(SDL_DetachVirtualJoystick(id));
    }
    small.vendor_id = 0x28de;
    small.product_id = 0x11ff;
    small.name = "Steam Virtual Gamepad";
    id = SDL_AttachVirtualJoystick(&small);
    CHECK(id);
    pad = SDL_OpenGamepad(id);
    CHECK(pad);
    auto steam = capabilities(pad);
    CHECK(steam && steam->steam_input);
    CHECK(read(pad, Purpose::HostInput));
    CHECK(!read(pad, Purpose::VirtualOutput));
    SDL_CloseGamepad(pad);
    CHECK(SDL_DetachVirtualJoystick(id));
    SDL_Quit();
}
