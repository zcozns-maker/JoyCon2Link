# UCL (Universal Controller Link) roadmap

Universal should remember a controller once and let the player use it across games. The entries below are test targets. Only mark a feature verified for a specific emulator version, platform and controller after hands-on testing.

## Preview 6 and subsequent work

Preview 6 stages reversible settings edits and versioned acceptance checklists. Prioritize [Eglantine](docs/Eglantine.md) and [Eden](docs/Eden.md), then reuse the [integration guide](docs/Emulator-integration.md) for the remaining targets. Require hardware and software test instructions with each preview. Stable users can opt in to controller testing.

Preview 5 introduces the UCL name, eight navigation tabs, physical input labels before mapping, device-specific label overrides and coordinated input selection. See the [proposed Lichii changes](docs/Lichii-UCL.md). Keep the legacy namespace and profile paths for interoperability.

| Next target | Hardware or integration checks |
|---|---|
| 6 · Emulator setup | Reversible profiles for Dolphin, Cemu, Eden, Eglantine and PCSX2. Verify each config format on real versions. |
| 7 · Multiplayer | Promote reservations to live outputs only after hotplug, slot persistence and duplicate-device tests. |
| 8 · Controller features | Verify model-specific vibration, motion, touch, LEDs and battery reporting. |
| 9 · Specialty devices | Collect independent instrument and receiver reports. Track radio requirements and alternatives by model. |
| 10 · Linux and Steam Deck | Verify system Bluetooth, uinput, desktop sessions and packaging on physical machines. |

## Preview 4 foundations

- Phases 3 and 4 have bounded emulator discovery and one reversible editor for RetroArch device indices. Test on copies before adding other formats. Existing Direct setup is independent. See the [RetroArch input reference](https://github.com/libretro/RetroArch/blob/master/retroarch.cfg).
- Phase 5 now has offline validation. Save the candidate JSON from tools/compare_reports.py, then run python tools/replay_controls.py candidates.json replay.json. The replay is a list of objects such as {"hex":"01","held":["green"]}. Test idle, every single button and simultaneous holds in a separate recording. Failures show missing and unexpected controls. This does not claim hardware compatibility.
- Phase 6 has a four-player planning dialog isolated from live output and a Linux environment check. Run python3 tools/check_linux.py in the target environment. Check real pairing, permissions and uinput separately on Steam Deck and desktop Linux.

## Staged in Preview 3

Available for testing on Windows. These modules can be reviewed or reverted separately against Preview 2 (9de0b1a).

| Area | Local baseline commit | Boundary |
|---|---|---|
| Digital layouts | 6535162 | HID and SDL3 samples only. Empty maps leave input unchanged. Independent Qt settings. |
| Generic reports | 4a7a5da | HID report decoding and third-party Switch setup detection. No new radio protocol. |
| Controller comparison | bac2a21 | Reads snapshots while the dialog is open. No automatic speed changes. |
| Console setup | 8675247 | 45 system groups and 71 target entries including repeated emulators. Read-only guides with an optional loopback check. |
| Specialty input research | 1a2788f | Offline development tool only. No connection to the live input path. |

For specialty devices, run python tools/compare_reports.py samples.json in the source tree. A minimal synthetic input is {"idle":["00","00","00"],"green":["01","01","01"]}. Use separate captures per report ID, model and mode. A stable difference can still be a checksum or mode flag. Verify on a second capture and with simultaneous buttons before implementing a device adapter. Analog controls and receiver protocols need separate work.

## Phase 1 · Remember devices and recover connections

0.2.6 Preview 2 for Windows includes the per-user profile, offline device cards, Windows pairing controls, dedicated Joy-Con 2 pairing, temporary timeout fallback and optional SDL3 input. Preserve Stable during testing. Check restarts, upgrades, simultaneous wake, overnight sleep, Forget and re-pair. Compare report gaps and drops under the same battery, adapter and distance conditions. Test manual 7.5 ms separately. Verify Linux and Steam Deck independently.

## Phase 2 · Expand controller coverage

Start with Switch Pro and original Joy-Cons, DualShock 4, DualSense, Xbox, 8BitDo, GameSir and Aolion. Include the original Steam Controller and generic USB or Bluetooth pads. Record capabilities by controller, firmware, adapter and connection. Compare USB, Bluetooth and supported receivers. Prefer the fastest stable measured option with manual overrides. Distinguish polling from incoming reports. Test reconnect with a second active pad and guard against virtual input loops. Keep Steam privilege guidance in Settings.

## Phase 3 · First emulator setup profiles

Keep the controller layer independent. Offer a setup wizard with device selection, player order, test inputs and rollback. Start with each emulator's existing input options. Try motion separately where supported. Evaluate Direct changes only for missing features. Require user confirmation and a backup before editing any emulator settings. Leave saves and accounts alone.

| Console | First targets | Priority checks |
|---|---|---|
| Switch and Switch 2 | Lichii Direct, Eden and Eglantine where applicable | Maintain Lichii compatibility checks. Test the others individually with virtual pads and DSU before proposing native work. Verify join, split, GL/GR and per-hand feedback. |
| GameCube | Dolphin | Analog triggers, rumble, port order |
| Wii | Dolphin | Wii Remote motion, pointer, Nunchuk, recenter |
| Wii U | Cemu | GamePad gyro, second screen and Pro layout |
| PlayStation 2 | PCSX2 | Pressure-sensitive button alternatives and rumble |
| Multiple consoles | RetroArch | Controller profiles, per-core overrides and hotkeys |

## Phase 4 · Console and handheld coverage

Use the first target in each row as a starting point. Track alternatives independently. Choose standalone or a frontend core according to platform and input capabilities.

| System | Candidates | Special tests |
|---|---|---|
| NES, Famicom, FDS | Mesen, FCEUX | D-pad, Zapper pointer |
| SNES, Super Famicom | Snes9x, bsnes, Mesen | Shoulder buttons, multitap |
| Nintendo 64 | RMG, Mupen64Plus, Project64, simple64 | C buttons, stick range, Rumble Pak |
| Game Boy, Color, Advance | SameBoy, mGBA, VBA-M | Tilt and solar controls where available |
| Virtual Boy | Mednafen, Beetle VB | Two D-pads |
| DS, DSi | melonDS, DeSmuME | Touch pointer, screen swap |
| 3DS | Azahar, supported Citra derivatives | Gyro, touch, circle pad |
| PlayStation | DuckStation, Beetle PSX | Analog toggle and vibration |
| PlayStation 3 | RPCS3 | Sixaxis, analog buttons and Home |
| PlayStation 4 | shadPS4 | Touchpad and gyro where available |
| PSP | PPSSPP | Analog nub and hotkeys |
| Vita | Vita3K | Front and rear touch substitutes |
| Xbox | xemu, Cxbx-Reloaded | Black and white buttons, triggers |
| Xbox 360 | Xenia, Xenia Canary | XInput ordering and rumble |
| Master System, Game Gear, Genesis, Mega Drive, Sega CD | Genesis Plus GX, PicoDrive | Three and six-button layouts |
| Sega 32X | PicoDrive, ares | Six-button layout |
| Saturn | Mednafen, Kronos, Beetle Saturn | 3D pad, triggers |
| Dreamcast, NAOMI, Atomiswave | Flycast, Redream for Dreamcast | Triggers, accessory slots |
| Atari 2600, 5200, 7800 | Stella, Atari800, A7800 | Paddles and keypad |
| Atari Lynx, Jaguar, ST | Handy, BigPEmu, Hatari | Rotation, keypad, mouse |
| PC Engine, TurboGrafx-16, CD, SuperGrafx | Beetle PCE, Mednafen | Turbo and six-button modes |
| Neo Geo, Neo Geo CD, Pocket | FinalBurn Neo, MAME, Mednafen for Pocket | Arcade layouts and handheld controls |
| 3DO, CD-i, ColecoVision, Intellivision | Opera, MAME, jzIntv | Keypads and pointer |
| WonderSwan, Color | Mednafen, Beetle Cygne | Rotation and dual directional controls |
| Arcade | MAME, FinalBurn Neo, TeknoParrot | Coin, start, light guns, wheels and pedals |
| Amiga, Commodore 64, DOS, MSX | Amiberry, VICE, DOSBox Staging, openMSX | Joystick ports, keyboard and mouse profiles |

Monitor newer Xbox and PlayStation generations as usable emulator input interfaces become available. Recheck project maintenance and supported platforms before scheduling each profile. Reference catalogs include [EmuDeck](https://emudeck.github.io/emulators/steamos/supported-emulators/) and [Libretro](https://docs.libretro.com/guides/core-list/).

## Phase 5 · Specialty hardware and multiplayer

Test Guitar Hero and Guitar Hero Live by model, Rock Band instruments, WaveBird through compatible hardware, wheels, flight sticks and accessibility controllers. Document original receiver requirements and alternatives. Only offer receiver-free modes where a compatible radio and protocol have been demonstrated. Add multiple adapters, independent pointers and extended player layouts after reconnect and slot persistence pass.

## Verification for each profile

Record OS, emulator build, adapter, controller and firmware. Test cold launch, button layout, stick travel, triggers, motion and feedback as applicable. Unplug or sleep one pad mid-game. Verify wake without restarting, correct player order and no duplicate input with Steam both running and closed. Verify rollback, then retest after emulator updates. Label results planned, testing, verified or blocked with the reason.
