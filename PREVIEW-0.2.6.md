# JC2L Preview 0.2.6.dev1

This is a side-by-side test build. Exit Stable from its tray menu before opening the preview. Only one instance can own the radio and UDP ports. Close the preview before returning to Stable. Keep each build in its own directory. No driver changes are required to run the Windows controller test.

## First session

1. In Connection setup, select Universal • Auto. Existing HID pads can operate alongside the dedicated Joy-Con 2 radio. A dedicated adapter belongs to JC2L while in WinUSB mode. Use a separate Windows Bluetooth radio for Windows-paired pads.
2. Test Joy-Con 2 by itself at 7.5 ms. Under Tune record the negotiated interval, incoming report frequency, jitter, P99 and maximum gap during movement. P99 means 99% of recent gaps are at or below that value. These are host report statistics, not end-to-end input delay. A sleeping or idle device can fall silent.
3. Add one other controller. Check both cards, both sticks, motion and reconnect. Repeat in reverse order. Disconnect one controller while continuing to move the other.
4. Tune saves speed requests per controller and dedicated adapter model. Reconnect to apply. Universal follows dongle defaults. Performance requests 7.5 ms. If repeated drops occur, compare 11.25 ms and 15 ms at the same distance and battery level. No automatic rate reduction occurs. Reset with Universal.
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
- Test the selected hardware before marking adapter profiles verified. No universal performance guarantee, automatic downshift, SDL3 fallback or two-player independent pointer support yet.
- Retain ViGEm on Windows for the preview. Investigate a separately signed Windows output backend with rumble, reconnect and virtual-device filtering before replacing it. Linux uinput is a separate implementation.
- Native Eglantine and Eden integrations, extended multiplayer, multiple dedicated radios and Steam Deck packaging remain separate milestones.
