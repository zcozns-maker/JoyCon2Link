# Controller integration decisions

These are design comparisons based on upstream documentation, not hardware benchmarks. No third-party code is bundled. The host owns the user interface and final bindings.

| Reference | Lesson for UCL | How to check it |
| --- | --- | --- |
| [SDL positions](https://wiki.libsdl.org/SDL3/SDL_GamepadButton) and [labels](https://wiki.libsdl.org/SDL3/SDL_GetGamepadButtonLabel) | Separate button location from artwork. Use a positional fallback for unknown pads. | Bind east once. Show A, B or Circle when switching layouts. |
| [RetroArch RetroPad](https://docs.libretro.com/guides/input-and-controls/) | Separate the physical pad mapping from the emulated console mapping. | Changing a game binding must preserve the device profile. |
| [Steam Input](https://partner.steamgames.com/doc/features/steam_controller/concepts) | The host knows which actions are meaningful in each context. | Switch menus and gameplay without changing physical labels. |
| [InputPlumber](https://shadowblip.github.io/InputPlumber/) | Multiple sources can belong to one logical device. Keep each source identifiable. | Disconnect one hand and verify the other hand continues updating. |
| [Linux gamepad specification](https://docs.kernel.org/input/gamepad.html) | Use predictable positions and axis conventions at the output boundary. | Check diagonals, negative Y for up, analog travel and neutral release. |
| [BetterJoy](https://github.com/Davidobot/BetterJoy) | Motion forwarding can serve hosts with no embedded library. | Test DSU motion separately from virtual buttons and verify one input route per hand. |
| [JoyShockMapper](https://github.com/JibbSmart/JoyShockMapper) | Gyro aiming is a user preference. Raw motion can also drive console sensors. | Disable aiming and confirm motion samples still reach the host. |
| [GamepadMotionHelpers](https://github.com/JibbSmart/GamepadMotionHelpers) | Bias estimation and sensor fusion deserve an independent layer. | Measure stationary drift and a known rotation for each hand before promising calibrated motion. |
| [AntiMicroX](https://github.com/AntiMicroX/antimicrox) | Foreground app profiles have desktop environment constraints. | Test Wayland and Gaming Mode separately from X11. Offer manual selection. |
| [HidHide](https://docs.nefarius.at/projects/HidHide/) | A physical and a virtual device can both reach the same game. | Check one press produces one action. Avoid automatic driver changes. |
| [Valve steam-devices](https://github.com/ValveSoftware/steam-devices) | Device permissions depend on the OS distribution. | Check ordinary user access to hidraw and uinput separately on SteamOS. |
| [SDL rumble](https://wiki.libsdl.org/SDL3/SDL_RumbleGamepad) | Strength and duration are distinct. Sending a frame alone does not guarantee a timely stop. | Test cancellation, overlapping effects, detach and reconnect on each motor. |

## Scope for testing

The Core player table and position helpers implement the first part of this design. They do not open Xbox or PlayStation devices, merge reports, rotate sideways controls, remove drift or hide physical devices. The host can keep its existing backend and use just the report decoder. Each host should reject callbacks from closed connections before reusing a key.

For a wired test, start with the installed probe. Record the OS, build, controller type and report count. Then run the host with the desktop app closed, hold a button, unplug, reconnect in reversed order, and verify neutral state and player identity. Repeat with both hands moving independently. For Bluetooth the host still supplies transport and initialization. Keep device addresses and personal paths out of reports.
