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
    CHECK(!read(nullptr, Purpose::HostInput));
    CHECK(SDL_Init(SDL_INIT_GAMEPAD));
    SDL_VirtualJoystickDesc desc{};
    SDL_INIT_INTERFACE(&desc);
    desc.type = SDL_JOYSTICK_TYPE_GAMEPAD;
    desc.naxes = SDL_GAMEPAD_AXIS_COUNT;
    desc.nbuttons = SDL_GAMEPAD_BUTTON_COUNT;
    desc.name = "UCL software check";
    auto id = SDL_AttachVirtualJoystick(&desc);
    CHECK(id);
    auto* pad = SDL_OpenGamepad(id);
    CHECK(pad);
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
    PlayersTable<> players;
    CHECK(players.reserve(1,0,Part::Full));
    auto route = players.claim(1);
    CHECK(route && !players.claim(1));
    CHECK(players.submit(*route,*report,{}));
    CHECK(SDL_DetachVirtualJoystick(id));
    SDL_UpdateGamepads();
    CHECK(!read(pad, Purpose::HostInput));
    CHECK(players.close(*route) && !players.sample(0,Part::Full));
    SDL_CloseGamepad(pad);
    SDL_Quit();
}
