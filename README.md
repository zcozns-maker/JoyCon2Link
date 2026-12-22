# UCL (Universal Controller Link)

UCL is the new name for JoyCon2Link (JC2L). It connects supported controllers to games and emulators, with motion, input mapping, feedback and reconnect features that depend on the device and connection.

**This branch contains 0.2.6 Preview 6.** The [stable 0.2.5 Windows release](https://github.com/zcozns-maker/JoyCon2Link/releases/tag/v0.2.5) still uses the JC2L name. See the [original stable guide](docs/JC2L-0.2.5.md) for its setup, Bluetooth driver recovery and hardware notes. The preview is for testing. Running the preview does not upgrade the stable installation.

## Start here

1. Exit any running copy of JC2L or UCL from the tray. Keep the entire preview folder together and run **UCL.exe**.
2. Open **Devices**. Wake a remembered controller with a normal button. For a new Joy-Con 2, choose Pair Joy-Con 2 and hold SYNC. For other pads use a Windows Bluetooth radio, USB or a supported receiver. A dedicated WinUSB radio is unavailable to Windows Bluetooth while assigned to UCL.
3. Open **Profiles**, press a control and compare the name with your controller. Check the current input route and observed features. With an unfamiliar pad, pick its label family or hold one control and choose **Rename held button**.
4. Select **Emulators** to see setup instructions. Try **Performance** to compare two controller sessions. Use **Settings** to review Direct output and speed choices. **Reporting** and **Help** contain feedback and setup options.

## Tests

Previews always include **Tests**. Stable builds hide the tab until you enable **Settings > General > Show Tests tab**. Choose **Build checks** for preview-specific hardware and software instructions or **New controller** for an unfamiliar controller. Start a named run for each setup, mark Pass, Fail or Skip, and add notes. Results stay local per build and run. Copy results and review them before sharing through Reporting.

## Names and mappings

Physical controls and game actions are separate. A DualSense × mapped to ○ still reads × on the input display. Use **Edit button layout** on an eligible HID or SDL3 pad to change the output. Use **Reset names** to remove label overrides without changing the bindings.

| Source | Examples |
|---|---|
| Joy-Con and Switch Pro | A, B, X, Y, +, −, SL, SR, L, ZL, Capture, Home |
| Charging grip | GL, GR |
| DualShock 4 | ×, ○, □, △, Share, Options, L1, L2, L3 |
| DualSense | ×, ○, □, △, Create, Options, PS |
| Xbox-style controls | A, B, X, Y, LB, LT, View, Menu |
| Older and third-party pads | Choose a family or enter the marking on the controller |

The family list is a display aid. A selectable family does not establish transport support. Raw button and axis numbers vary by device, mode and emulator. Generic labels can need correction. Renaming a control in UCL cannot rewrite an emulator's own mapping screen.

## Lichii

Compatible builds support **Lichii Direct**. Older menus may say **JoyCon2Link Direct**. Keep existing profiles. The [optional source patch](tools/Lichii-UCL-labels.patch) proposes shorter device names and physical Joy-Con control labels in Lichii. It is separate from UCL and is intended for upstream review. See [integration notes](docs/Lichii-UCL.md).

For RetroArch, select **Multiple systems** and **RetroArch player ports**. Close RetroArch, verify the device indices and review the proposed changes. Confirmed changes create an adjacent backup. Automatic restore stops if the file has changed since the edit. For Eden and Eglantine, try motion-only or full current-grip mapping on compatible settings copies. Dolphin, Cemu and PCSX2 can retarget existing supported controller profiles. These adapters are experimental. Read the [integration guide](docs/Emulator-integration.md) and [Preview 6 steps](PREVIEW-0.2.6.md).

## Compatibility and performance

- The per-user Windows profile remains under `%LOCALAPPDATA%\JoyCon2Link\profile`. Recent previews share this profile. The internal package name, historical settings keys, single-instance lock and Direct engine ID remain compatible.
- USB grip handling, Windows-native Xbox input, raw HID and optional SDL3 use separate input paths. Virtual outputs are excluded where identifiable. SDL3 requires an installed runtime. Use a single input path per physical controller in game.
- A 7.5 ms request applies only to supported dedicated connections. The operating system or device chooses timing for other transports. Report gaps and app sampling are different from end-to-end latency.
- The player planner simulates four slots. Desktop Linux and Steam Deck still need hardware verification. See [preview notes](PREVIEW-0.2.6.md) and the [roadmap](ROADMAP.md).

## Development

Use Python 3.11 or later and an isolated environment. Windows builds require the Visual Studio C++ toolchain, Windows SDK and GameInput development files. Run from the repository root.

```powershell
python -m pip install -e ".[win,dev]" pyinstaller
native\build.cmd
python -m pytest
python -m PyInstaller JoyCon2Link.spec
```

The preview build produces `dist\UCL\UCL.exe`. Source installs expose both `ucl` and `joycon2link`. For Linux install `.[linux,dev]` and run `python tools/check_linux.py` before testing.

## License and credits

UCL is independent and unaffiliated with Nintendo, Sony, Microsoft or Valve. See [LICENSE](LICENSE), [NOTICE](NOTICE) and [the original acknowledgments](docs/JC2L-0.2.5.md#credits). Third-party components retain their respective licenses.
