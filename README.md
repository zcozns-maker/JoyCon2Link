# Universal Controller Link

**Development branch · Desktop Preview 13 and UCL Core 0.3.0 preview**

Play with joined or split Joy-Con 2 controllers, route motion to emulators, or integrate the C++17 library directly into your project.

[Stable Windows installer](https://github.com/zcozns-maker/UCL/releases/tag/v0.2.5) · [Windows Preview 12](https://github.com/zcozns-maker/UCL/releases/tag/v0.2.6.dev12) · [Roadmap](ROADMAP.md)

## Players

- **Windows** — follow the [preview setup guide](docs/Preview-setup.md). Use one input route per controller when Steam or another remapper is active.
- **Linux and Steam Deck** — download the matching x86-64 archive from a successful [Actions run](https://github.com/zcozns-maker/UCL/actions/workflows/linux-native.yml). On Deck, extract it in Desktop Mode and run `SteamDeck.sh`. See [Linux setup](tools/linux/README.md) for permissions and hardware checks.

## Developers

[Core SDK](core/README.md) · [Emulator integration](docs/Emulator-integration.md) · [Checks](https://github.com/zcozns-maker/UCL/actions) · [Credits](CREDITS.md)

Core works without the desktop app. The packaged app can use Core for vibration encoding while Desktop manages connections. Run `python tools/controller_lab.py` from a development checkout with Desktop dependencies to simulate two players and link failures. The catalog includes aliases and community mappings. Hardware support needs separate verification.
