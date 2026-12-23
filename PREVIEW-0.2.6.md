# UCL (Universal Controller Link) Preview 0.2.6.dev9

This is a side-by-side test build. Exit Stable from its tray menu before opening the preview. Only one instance can own the radio and UDP ports. Close the preview before returning to Stable. Keep each build in its own directory. No driver changes are required to run the Windows controller test.

## Preview 9

- Emulators > Direct input lets you choose Joy-Con hands or one connected full controller that UCL can decode. Use Dual for a full controller. The selection lasts for this session.
- Eden and Eglantine have experimental Direct receivers for custom source builds. Keep Automatic for standard releases. See [setup and rollback](integrations/direct/README.md) before selecting Direct.
- Tests > Build checks covers receiver confirmation, stick and button mapping, motion and disconnects. Please report the controller model, connection, emulator revision and which check failed.

### Steam overlay with Lichii Direct

Launch the game through Steam and wait for the game menu before testing Shift+Tab. With Joy-Con hands and **Hand off by focused window** enabled, tap Home to toggle the Steam overlay. Use Capture + Home for the emulated HOME button.

If Shift+Tab works but Home does nothing, check whether Steam is running as administrator. Matching privileges helped on one test PC. Try launching all three apps normally first. This is a troubleshooting step, and the cause is still unconfirmed.

## Preview 8

- Settings > Controllers selects Xbox 360 or DS4 for each type of Windows virtual target. Automatic prefers DS4 for DualShock and DualSense, Xbox 360 for others. Existing explicit global DS4, both and disabled preferences are respected. Translation only works on controllers UCL already reads. Native Windows passthrough, Linux uinput and Lichii Direct remain separate.
- General controls the 3D view. The Home drawings use projected shells, raised controls, live motion and per-frame input. The display refresh rate limits what can be shown. Shared shapes are used where exact models are unavailable.
- Joy-Con 2 and Lichii have dedicated settings. Per-emulator rules stay in Emulators.
- Devices > Supported controllers or Dongles shows feature-level support. Scan reads descriptors without changing the driver. Select a detected device to test it. Check live buttons requires one matching controller sending input. Follow the three randomized prompts. This proves a response from that input stream, not authenticity.
- Identify new model and test creates an unverified local record unless a detected ID is selected under Detected. Even with an ID, the user-entered name is a claim. Rows grouped by ID may refer to different units or revisions. No test changes official status.
- Local records are in JoyCon2Link/hardware.sqlite3 under Qt's generic data folder. Detailed results remain in the build-specific Tests store. Copy and review reports manually. No central collection is enabled.
- [Physical labels](docs/Physical-labels.md) describes the opt-in emulator interface. Upstream support is pending.

**Testing needed**. Check mixed controller types, virtual target order, trigger travel, gyro orientation, short taps, idle reconnect and adapter revisions. Use Tests > Build checks. Keep one UCL instance running at a time.

## Preview 7

Windows only. In Emulators enable **Auto-switch output**. UCL checks recognized process names locally every 1.2 seconds. Two matching samples switch the live output. With multiple emulators, focus the one to use. Switching to your desktop keeps the last route. Exit all recognized emulators or disable the switch to restore the original output.

Choose each emulator in its guide to save a rule. Automatic selects Lichii Direct for Lichii and Manual for other recognized apps. Universal selects Manual. Keep my original output uses the initial route. Virtual pads and DSU must already be configured. No emulator files, radio speeds or saved grip layouts are changed automatically. A process match cannot verify emulator compatibility. Eden and Eglantine still use experimental Manual setup.

Use Tests > Build checks for steps. Hardware, game input, timing and reconnect still need physical testing. Report the exact build, emulator, route, controller and connection. Remove personal details before sharing.

## Preview 6

Open **Tests > Build checks** for this version's guided checks. Choose New controller for a separate nine-step routine. Add a named run for each controller or connection. Notes are local. Never include private paths or emulator settings in public reports.

In Emulators choose Configure or restore. Close the emulator first, use a disposable copy with the original filename, and review the player and action before confirming. Restore requires the unchanged edited file and its matching backup beside it. An emulator may rewrite the file on exit. Keep your own copy of the original for this situation.

| Target | Supported operation |
|---|---|
| [Eglantine](docs/Eglantine.md) and [Eden](docs/Eden.md) | Existing qt-config.ini with matching Controls fields. Manual DSU motion only by default. Full current-grip replacement is optional. |
| Dolphin | Retarget one existing GCPadNew.ini or WiimoteNew.ini device using WGInput, SDL or XInput. |
| Cemu | Retarget a single XInput controller in controller0.xml or controller1.xml. |
| PCSX2 | Retarget a single SDL or XInput source in Pad1 or Pad2 of PCSX2.ini. |

These paths are experimental. A recognized filename alone does not confirm support. See [integration notes](docs/Emulator-integration.md).

## Preview 5

Run UCL.exe. Keep the previous builds for comparison. UCL reads the same profile and settings as the recent JC2L previews. The historical notes below refer to controls by their previous names.

1. Check Home and Profiles. On each controller press the four face buttons, D-pad, shoulders, triggers, stick clicks and system buttons. Move each stick up and right. Confirm the physical name matches the control.
2. Try a mapping swap on a supported HID or SDL3 device. Verify the input legend stays physical while the game action changes. Restore Original afterwards.
3. If a third-party pad uses different markings, pick a label family or hold one button and use Rename held button. Check persistence after restart. Reset names leaves output mapping intact.
4. Test one pad over each available transport. Check the detected route and verify that one physical press produces one game action. Test reconnect, grip handoff and simultaneous wake.
5. Check Emulators and Performance. Lichii controls its own labels and requires its own update for the proposed display changes. No emulator files are modified by launching UCL.

## Preview 4

Keep Preview 3 for comparison. All three recent previews use the same user profile. Run one build at a time.

- Devices > Plan players simulates reservations. Assign both Joy-Con hands to one player before filling the remaining slots. Disconnect and wake a hand to see Waiting and Ready. Closing the dialog discards the simulation.
- Emulator setup > All consoles and input checks > Find emulators in folder looks two levels below your chosen folder, up to 3,000 entries. Filename matches open guides only. No executable is started.
- Select Multiple systems > RetroArch > RetroArch player ports. Close RetroArch first. Start with a disposable copy of retroarch.cfg, select indices you have verified in RetroArch and review the changes. Only explicit confirmation writes the file. Keep the adjacent .bak file to restore. If unrelated settings change after applying, automatic restore stops. Index numbering starts at zero. No device order is assumed.
- The source archive includes tools/check_linux.py for read-only diagnostics and tools/replay_controls.py for offline button tests. Neither is required to run the Windows preview.

## Preview 3 test order

1. Keep Preview 2 as the Phase 1 baseline. These previews share the per-user profile, so pairing, Forget and speed changes in one also affect the other. The new button layouts live in separate per-user Qt settings. You can return to Preview 2 without converting its profile.
2. Open Devices > Compare controllers. Pick one connected controller and start. Hold each button briefly, move the sticks and triggers, then disconnect and wake it. Stop the run. Change one variable and repeat. The last two results stay in the window until closed. Copy results only if desired. Rolling statistics can include reports from before a run. SDL3 polling cannot measure hardware latency.
3. For a raw HID or SDL3 pad, open Tune > Edit button layout. Try swapping A/B and X/Y, save, and reopen the app. Restore Original and save to reset. Layouts affect shortcuts too. Triggers stay independent. Dedicated Joy-Con radio and grip inputs continue using their own mappings. If Tune still has other pending edits, Cancel there does not undo a layout already saved.
4. Compare the generic HID device to Preview 2. Look for centered sticks, positive up, released buttons and diagonal D-pad input. Record vendor/product and mode if a pad behaves differently. Avoid making simultaneous changes to the adapter or Steam settings.
5. Open Emulator setup > All consoles and input checks. Choose system, emulator and player. Refresh after a device change. The guides read current state. RetroArch edits require separate confirmation. Check local DSU sends a version request on loopback when applicable. A reply confirms a local service is listening. Verify gyro separately in game. Existing Lichii install and Apply controls are separate and still write settings when used.

## Device memory and pairing

On first Windows launch the preview copies installed settings into %LOCALAPPDATA%\JoyCon2Link\profile\joycon2link.toml. Keep that profile for later previews. Check Devices before pairing again. A regular button should wake a remembered controller. Disconnect releases the session. Forget removes JC2L history and blocks automatic reuse until allowed again. It keeps OS pairing and calibration. Use Re-pair on a saved controller if its paired host changed.

Pair controller opens Devices. Choose Pair Joy-Con 2 for a 90-second SYNC window, or Scan Windows Bluetooth for other devices. Confirm the selected device and any Windows prompt. A Windows-managed Bluetooth radio is required for the latter. Some controllers still require a compatible receiver.

Optional SDL3 input uses a local 3.2+ SDL3.dll in _internal/native or the default Windows Steam installation. No SDL library ships in this archive. Test one additional mapped pad at a time. Check for duplicate input and turn SDL3 off if needed. Motion, LED and rumble depend on device support. Xbox and existing raw HID devices keep their current paths. A device without a serial may appear separately on another port.

## First session

1. In Connection setup, select Universal • Auto. Existing HID pads can operate alongside the dedicated Joy-Con 2 radio. A dedicated adapter belongs to JC2L while in WinUSB mode. Use a separate Windows Bluetooth radio for Windows-paired pads.
2. Test Joy-Con 2 by itself at 7.5 ms. Under Tune record the negotiated interval, incoming report frequency, jitter, P99 and maximum gap during movement. P99 means 99% of recent gaps are at or below that value. These are host report statistics, not end-to-end input delay. A sleeping or idle device can fall silent.
3. Add one other controller. Check both cards, both sticks, motion and reconnect. Repeat in reverse order. Disconnect one controller while continuing to move the other.
4. Tune saves speed requests per controller and dedicated adapter model. Reconnect to apply. Universal follows dongle defaults. Performance requests 7.5 ms. If repeated drops occur, compare 11.25 ms and 15 ms at the same distance and battery level. In Universal, three active link timeouts within two minutes request the next slower available interval for ten minutes on subsequent reconnects. Manual settings override this. Reset with Universal.
5. In Settings, review the Steam privilege status. An elevated Steam session can trigger a restart offer. Decline to stay at normal permissions. Windows still handles UAC.

## Third-party testing

- Windows pads reads GameInput or falls back to XInput for diagnostics. Xbox and proprietary receivers stay usable through Windows. Some virtual devices may appear here. This panel does not remap Xbox devices.
- In Switch Pro mode the Aolion J30 may expose a gamepad HID collection. Test prior to opening an emulator. Enable its HID model only if necessary. Confirm motion before trying gyro aim. Compare with its receiver in XInput mode. Report model, VID/PID, firmware, transport and which buttons and sensors worked.
- Compare DualSense USB and Bluetooth. Enhanced Bluetooth report 0x31 and USB 0x01 use nominal motion scales pending hardware calibration. Some Bluetooth controllers send only the short basic report. Check all axes, particularly yaw direction.
- In Tune select gyro to Windows mouse or virtual right stick, choose a hold button and a different center button. Center acts on the foreground window's Windows cursor. Raw-input games may handle centering differently. Named presets are saved locally for manual selection. One controller can aim at a time. Re-enable after disconnect.
- Verify Lichii Direct with join/split, grip GL/GR, per-hand rumble, motion, optical mouse and Steam Home. For Eglantine and Eden follow Emulator setup for virtual pads and DSU. No native Direct patch is installed in either.

## Development

On Windows x64, build native/build.cmd with Visual Studio C++ and the Windows SDK, then run PyInstaller on JoyCon2Link.spec from the project root with the Windows dependencies installed. The old 0.2.5 installer scripts are not part of this preview. For Linux use Python 3.11+ in a virtual environment, install the project with pip install ".[linux]" and run python -m joycon2link. BlueZ and evdev/uinput come from the existing preview/linux-0.2.4 branch. Linux requires actual hardware validation. Without uinput write access the virtual pad is disabled.

## Remaining work

- Test overnight wake, receiver interference and repeated switches between USB and Bluetooth. Timeout diagnostics do not establish the cause of signal loss.
- Test the selected hardware before marking adapter profiles verified. Individual radio speeds and SDL mappings need hardware tests. Independent two-player pointer support remains planned.
- Retain ViGEm on Windows for the preview. Investigate a separately signed Windows output backend with rumble, reconnect and virtual-device filtering before replacing it. Linux uinput is a separate implementation.
- Native Eglantine and Eden integrations, extended multiplayer, multiple dedicated radios and Steam Deck packaging remain separate milestones.
