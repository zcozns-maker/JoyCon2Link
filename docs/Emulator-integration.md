# Integrating Universal Controller Link

**Can players use the emulator without UCL?** Yes, if the emulator already handles their controller. Keep native input and existing presets available. UCL is an optional running companion for players who want its mapping, controller switching or motion features. The Direct receiver consumes UCL packets. It cannot pair a controller or replace a standalone Bluetooth or USB driver.

## Choose an input path

Start with the first feature you need. An emulator can combine a virtual pad for buttons with DSU for motion.

```mermaid
flowchart TD
    A{What do players need?}
    A -->|Current presets work| B[Keep native controls]
    A -->|Buttons and sticks| C[Select a UCL virtual pad]
    A -->|Motion| D[Use an existing DSU client]
    A -->|Per-hand input| E{Who connects the controller?}
    E -->|UCL desktop app| F[Use a matching Direct receiver]
    E -->|Your emulator| G[Decode raw reports with UCL Core]
```

## How native input and rumble travel

In the embedded path, your emulator opens the connection and owns the timing. UCL Core converts bytes to input and motor levels to bytes. The desktop app can stay closed.

```mermaid
sequenceDiagram
    participant Pad as Controller
    participant Host as Emulator USB or BLE driver
    participant Core as UCL Core
    participant Game as Emulator input system
    Pad->>Host: Hardware report
    Host->>Core: Decode report
    Core-->>Host: Buttons, sticks and available sensors
    Host->>Game: Apply player bindings and calibration
    opt A game requests vibration
        Game->>Host: Motor levels and duration
        Host->>Core: Encode levels and counter
        Core-->>Host: Rumble packet
        Host->>Pad: Write packet and schedule stop
    end
    opt Controller disconnects
        Host->>Game: Release held controls
        Host->>Core: Clear state and reset USB counters
    end
```

### When the desktop app owns the controller

![UCL routes buttons through a virtual pad and motion through DSU. Direct is an alternative for compatible builds.](input-routes.svg)

Select Direct only with a compatible receiver. If a single press triggers two actions, remove the duplicate physical or virtual binding for that player.



## What does my project need?

| Goal | Smallest integration | How to verify |
|---|---|---|
| Buttons and sticks | If your backend already enumerates virtual gamepads, document how to select one. No UCL source dependency. | Bind the virtual pad to P1. One press should produce one action. |
| Motion | If your emulator accepts Cemuhook UDP (DSU), subscribe to the configured UCL server, normally `127.0.0.1:26760`. Keep the existing button preset. | Select the intended slot. Rotate each hand separately and check which player moves. |
| Easier setup | Offer a named preset or profile import. Keep device selection separate from game actions. | Save, restart and reconnect. Check that P2 stays assigned and existing mappings survive. |
| Per-hand input in a custom build | Add an optional Direct receiver only if the first routes miss a feature you need. | Test both hands, stale input and app exit. Check feedback separately. |
| Controller support with no companion | Use your emulator's native backend. | Quit UCL and test a clean launch with the original presets. |

**Suggested text for your controller settings**

“Already playing with your controller? Keep your current preset. If you run Universal Controller Link, choose its virtual pad here. For motion, select the matching DSU slot if available.”

Only advertise features you have tested on that build. Leave native defaults unchanged when UCL is absent. Avoid binding both the physical and virtual pad to one player.

## Can I use the code without launching UCL?

For C++ hosts with a working USB or Bluetooth transport, use [UCL Core](../core/README.md). It decodes hardware reports directly and prepares vibration packets. Build the [example](../core/examples/read.cpp) first. No UCL process or Direct receiver is needed for this route.

If your project already receives Joy-Con 2 BLE notifications, the [Python report decoder](../src/joycon2link/protocol/report.py) can read them without launching the desktop app. Try this in Python 3.11+ from the repository root. The synthetic sample holds A and sets one raw gyro axis.

```python
import sys
sys.path.insert(0, "src")
from joycon2link.protocol.report import Button, parse_input_report

sample = bytearray(64)
sample[4] = int(Button.A)
sample[0x36:0x38] = (-12).to_bytes(2, "little", signed=True)
report = parse_input_report(bytes(sample))
assert report.buttons & Button.A
assert report.gyro == (-12, 0, 0)
print("A pressed, raw gyro", report.gyro)
```

Your application supplies the bytes and handles discovery, pairing, reconnects, calibration and feedback. This example does not open a Bluetooth connection. The C++ Direct receiver below reads a different format sent by UCL. UCL Core leaves those hardware connections to your project.

## Existing setup helpers

These are preview options. The stable 0.2.5 release has its own [setup guide](JC2L-0.2.5.md). A profile helper changes settings on the player's computer. It does not add an input backend to the emulator.

| Target | Integration starting point |
|---|---|
| Eglantine and Eden | Try the existing virtual pad and motion provider first. On a copy of a recognized `qt-config.ini`, try motion only before replacing bindings. Direct requires a compatible custom build. |
| Lichii | Use Direct only on a build offering the matching option. Older versions call it JoyCon2Link Direct. Otherwise use standard output. |
| Dolphin | Retarget an existing device in `GCPadNew.ini` or `WiimoteNew.ini`. Check each emulated controller separately. |
| Cemu | Retarget an existing `controller*.xml` profile. Verify the chosen device and GamePad motion separately. |
| PCSX2 | Retarget an existing profile in `PCSX2.ini`. Check pressure-sensitive actions separately. |
| RetroArch | Check device indices in player ports. Verify core overrides and menu controls after restart. |

Close the emulator before editing settings. Work on a copy, preview the changed fields and keep a backup. Refuse an automatic restore if another process has since changed the file. Keep saves, keys and account data outside the integration.

## Direct for Eglantine and Eden

For Eglantine, keep native controller support independent of the optional UCL input engine. When UCL owns a device, turn off competing native auto-connect for that device. The adapter touches input registration, its CMake list and three driver files. It includes no game fixes. This example uses the Preview 9 source as a baseline. Use matching sender and receiver versions for newer features.

Start in the [UCL Preview 9 source tree](https://github.com/zcozns-maker/UCL/tree/stage/ucl-preview9) with Python 3.11+, Git and a clean, separate emulator checkout. Replace the paths. The first command only checks the layout and patch applicability.

```sh
python integrations/direct/patch.py Eglantine /path/to/emulator
python integrations/direct/patch.py Eglantine /path/to/emulator --save /path/to/ucl.patch
git -C /path/to/emulator apply --stat /path/to/ucl.patch
git -C /path/to/emulator apply /path/to/ucl.patch
```

For Eden change the first argument to `Eden`. Use a new patch filename outside the emulator tree. If a check fails, compare the input registration and build files with your revision before proceeding. Build using the emulator's normal instructions. Select the corresponding Direct target in UCL and **UCL Direct Dual** in the emulator. Confirm player input in a game. An acknowledgment only confirms packet delivery.

To undo the test, switch back to the original input route, then reverse the same patch and rebuild.

```sh
git -C /path/to/emulator apply --reverse --check /path/to/ucl.patch
git -C /path/to/emulator apply --reverse /path/to/ucl.patch
```

## Porting to another emulator

The [receiver](https://github.com/zcozns-maker/UCL/blob/stage/ucl-preview9/integrations/direct/ucl_receiver.h) handles packets. The [driver](https://github.com/zcozns-maker/UCL/blob/stage/ucl-preview9/integrations/direct/ucl_direct.cpp) translates them into emulator devices. The [sender](https://github.com/zcozns-maker/UCL/blob/stage/ucl-preview9/src/joycon2link/output/lichii_direct.py) defines the wire format. The patch generator supports only Eden and Eglantine.

1. Register an optional input provider using your emulator's device API. Add a matching target in UCL. Choose a distinct loopback UDP port. Existing receivers use 26771 for Lichii, 26774 for Eden and 26775 for Eglantine.
2. For the baseline protocol, validate 52-byte `J2LK` v1 reports, hand index, timestamp and numeric ranges. Keep each hand's state separate. Return `UCL-OK/1` to the sender for accepted traffic. Release stale controls after about 250 ms per hand. Stop feedback on disconnect.
3. Keep binding IDs stable. Show physical labels only when the model and source control are known. Preserve a generic fallback for unknown axes and hats. Never infer a specific controller from a virtual Xbox pad alone.
4. Test first with one player. Disconnect while holding a button, keep P2 moving, wake P1, then restart the emulator. Repeat with Steam open and closed. Verify that removing UCL leaves native controls usable.

### Maintainer review checklist

- Preserve the distinction between a physical control and its mapped action. Keep left and right SL/SR separate. If you add optional label metadata, use session-local IDs and avoid exposing hardware identifiers.
- For profile adapters, test unknown formats, duplicate keys, missing fields, alternate player order, byte order marks and line endings. Test a byte-for-byte restore and rejection after an intervening edit.
- Test ten reconnects, sleep, simultaneous wake and USB handoff. Verify motion orientation, trigger travel and vibration independently. Record each platform and device separately.

## Emulator and core test checklist

Each row is a **manual test candidate** from the UCL profile catalog. A listing does not certify compatibility, Direct support, motion or an automatic preset. Start with standard gamepad input. For cores, select the device in the frontend first.

| System | Emulator or core | What to check |
|---|---|---|
| Switch / Switch 2 | Lichii, Eden, Eglantine, Ryujinx | Verify join and split, tilt per hand, grip buttons and rumble. |
| GameCube | Dolphin | Test both analog trigger travel and the separate digital click. |
| Wii | Dolphin | Test Wii Remote pointing, recenter, shake and Nunchuk movement. |
| Wii U | Cemu | Check GamePad tilt separately from Pro buttons and screen switching. |
| PlayStation 2 | PCSX2 | Check pressure-sensitive actions, both sticks and vibration. |
| Multiple systems | RetroArch | Test menu hotkeys first, then check per-core overrides. |
| NES / Famicom / FDS | Mesen, FCEUX | Check D-pad diagonals, A/B order and pointer if needed. |
| SNES | Snes9x, bsnes, Mesen | Check shoulder buttons and player order. |
| Nintendo 64 | RMG, Mupen64Plus, Project64, simple64 | Bind C buttons and Z. Check full stick range and rumble. |
| Game Boy / Color | SameBoy, mGBA | Test Select, Start and D-pad diagonals. |
| Game Boy Advance | mGBA, VBA-M | Check shoulder buttons and any game-specific tilt controls. |
| Virtual Boy | Mednafen, Beetle VB | Map each directional pad separately. |
| DS / DSi | melonDS, DeSmuME | Check touch pointer, screen swap and both shoulders. |
| 3DS | Azahar | Test circle pad, touch and gyro separately. |
| PlayStation | DuckStation, Beetle PSX | Test analog mode, vibration and stick clicks. |
| PlayStation 3 | RPCS3 | Check Sixaxis, Home and pressure-sensitive actions. |
| PlayStation 4 | shadPS4 | Check touchpad and gyro separately from button input. |
| PSP | PPSSPP | Check analog nub range and menu shortcuts. |
| Vita | Vita3K | Test front and rear touch substitutes. |
| Xbox | xemu, Cxbx-Reloaded | Map black and white buttons and test analog triggers. |
| Xbox 360 | Xenia, Xenia Canary | Check player order, triggers and vibration. |
| Master System / Game Gear / Mega Drive / Sega CD | Genesis Plus GX, PicoDrive | Check three or six-button layout and Mode. |
| 32X | PicoDrive, ares | Verify all six face buttons. |
| Saturn | Mednafen, Kronos, Beetle Saturn | Test 3D pad mode and triggers. |
| Dreamcast | Flycast, Redream | Test analog triggers and accessory slots. |
| NAOMI / Atomiswave | Flycast | Verify coin, start and service controls. |
| Atari 2600 | Stella | Check paddle range and console switches. |
| Atari 5200 | Atari800 | Check keypad and analog centering. |
| Atari 7800 | A7800 | Check both fire buttons. |
| Atari Lynx | Handy | Verify rotation and pause. |
| Atari Jaguar | BigPEmu | Bind keypad and option buttons. |
| Atari ST | Hatari | Check joystick port and mouse switching. |
| PC Engine / TurboGrafx-16 / CD / SuperGrafx | Beetle PCE, Mednafen | Check turbo and six-button modes. |
| Neo Geo / CD | FinalBurn Neo, MAME | Check four-button arcade order and coin. |
| Neo Geo Pocket | Mednafen | Check diagonals and Option. |
| 3DO | Opera | Check shoulders and play/pause. |
| CD-i | MAME | Test pointer and action button combinations. |
| ColecoVision | MAME | Check keypad and side buttons. |
| Intellivision | jzIntv, MAME | Check disc directions and keypad. |
| WonderSwan / Color | Mednafen, Beetle Cygne | Verify rotation and both directional groups. |
| Arcade | MAME, FinalBurn Neo, TeknoParrot | Verify coin, start and game-specific pedals, pointer or wheel. |
| Amiga | Amiberry | Check joystick ports and mouse. |
| Commodore 64 | VICE | Check joystick port swap and fire. |
| DOS | DOSBox Staging | Calibrate axes in game and test keyboard fallback. |
| MSX | openMSX | Check joystick ports and keyboard mapping. |

When reporting a result, include the emulator revision, OS, UCL version, controller model, connection, input route and exact reproduction steps. State what worked with UCL closed. Remove personal paths and device identifiers before sharing.

### Local implementation and tests

Review the [Direct build notes](../integrations/direct/README.md), [settings editor](../src/joycon2link/setup/emulator_edits.py), [physical labels](Physical-labels.md) and [manual profiles](../src/joycon2link/setup/console_profiles.py). Run the following from a development environment with the project installed.

```sh
python -m pytest tests/test_dsu.py tests/test_emulator_edits.py tests/test_retro_ports.py tests/test_preview9.py
```

Keep a separate result for each emulator revision and platform. Include a restore test after unrelated settings edits. Add new hardware checks to the [checklist catalog](../src/joycon2link/diag/checklists.py).

## Testing profile changes in Preview 13

Close the emulator and choose a disposable copy first. Review changes locally. Keep backup files private because they contain the full configuration. Restore through the same editor before making further edits.

- **Eden and Eglantine** use Manual DSU. Start with motion only. The preview identifies the affected players, setting count and local port. Resolve duplicate endpoints in the emulator first.
- **Dolphin, PCSX2 and Cemu** can retarget an existing P1–P4 profile to device 0–3. PCSX2 uses the numbered Pad section. Check multitap assignments in the emulator. Cemu requires a single XInput controller and a matching filename such as controller3.xml for P4.
- **RetroArch** can update up to four consecutive player indices starting at P1. Check for conflicts with any unchanged ports.

These are configuration editors. No emulator binary or game patch is installed. A file round trip alone cannot verify gameplay.
