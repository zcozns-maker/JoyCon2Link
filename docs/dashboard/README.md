# UCL Desktop preview 13

These are screenshots from the running Qt interface using simulated input. The connected labels come from test fixtures. No hardware was connected to produce these examples.

## Home

Select **Pair controller** to see connection options. Select a card to inspect that controller. The sun or moon switches between light and dark. The gear opens the full tools, including output, emulators, profiles, diagnostics and support. **Back to Home** returns here.

![Home in dark mode](home-dark.png)

## Players

Open **Players** or **Change order**. In manual mode a pair of Joy-Cons can split into two players, swap sides and rejoin. In Direct mode, the emulator assignments stay in control. Empty slots open device setup. The list can scroll when zoomed.

![Players in light mode](players-light.png)

## Device Focus

Open **Devices** to browse live input or try a preview. Drag in 3D to inspect the projected model within a limited angle. Double-click to reset. The drawings approximate each device and some compatible models share a shape. **Use on Home** saves the view style.

![DualSense in 3D](device-focus.png)

**Test inputs** shows button labels. In an offline preview, click a label to light it up. No input goes to a game. **Edit mapping** is available for a connected device.

![DualShock 4 in 2D with Cross highlighted](device-inputs.png)

## Running alongside other applications

- Fresh installations leave Joy-Cons visible. Check existing HidHide preferences before running multiple input tools. Use one virtual output path per game to avoid duplicate inputs.
- UCL skips recognized Steam virtual gamepads as bridge sources. An emulator using Core can still read them with `Purpose::HostInput`.
- If a second DSU server already owns the port, the other UCL readers can keep running. Choose an available port for motion and update the client to match.
- The Community mappings search reports SDL bindings. A mapping alone does not confirm physical compatibility, motion or rumble.

## Windows build

Build the native helper from a Visual Studio x64 developer prompt using `native\build.cmd`. To include SDL3, set `UCL_SDL_PREFIX` to an SDL3 installation prefix containing `bin/SDL3.dll` and `licenses/SDL3/LICENSE.txt` before invoking PyInstaller with `JoyCon2Link.spec`. The local preview used SDL 3.4.20 with HIDAPI joystick support enabled. See [credits](../../CREDITS.md).
