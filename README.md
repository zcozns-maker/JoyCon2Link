# Universal Controller Link

Use Joy-Con 2 controllers on Windows. Join two as one gamepad, split them between players, or send motion to a compatible emulator.

**[Download JoyCon2Link 0.2.5 for Windows x64](https://github.com/zcozns-maker/UCL/releases/download/v0.2.5/JoyCon2Link-Setup-0.2.5-Windows-x64.exe)** | [UCL preview builds](https://github.com/zcozns-maker/UCL/releases)

## Quick start

1. Open **Connection setup** and choose **Windows Bluetooth**.
2. Hold **SYNC** and pair each Joy-Con in Windows Bluetooth settings. For a charging grip, use a USB data cable instead.
3. Check both controller cards. For virtual Xbox output, install [ViGEmBus](https://github.com/nefarius/ViGEmBus/releases). For motion, open **Emulator setup**.

[Full setup](docs/JC2L-0.2.5.md) | [Restore Bluetooth](docs/JC2L-0.2.5.md#put-the-windows-driver-back) | [Troubleshooting](docs/JC2L-0.2.5.md#a-link-that-goes-quiet)

## Emulator maintainers

[Integration guide](docs/Emulator-integration.md) | [UCL Core for C++17](core/README.md)

## In development

[Roadmap](ROADMAP.md) · [Desktop Preview 13 and Core 0.3.0 source](https://github.com/zcozns-maker/UCL/tree/dev/native-linux) · [Linux and Steam Deck test builds](https://github.com/zcozns-maker/UCL/actions/workflows/linux-native.yml) · [Credits](https://github.com/zcozns-maker/UCL/blob/dev/native-linux/CREDITS.md)

Preview 12 is the published Windows preview. The development branch adds controller search, hardware-free tests, expanded emulator setup and a shared vibration encoder. Physical device verification is ongoing.
