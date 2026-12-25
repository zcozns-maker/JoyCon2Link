# UCL native USB and Linux development builds

This branch uses the public Preview 9 desktop code with Linux USB input and UCL Core 0.2.0 preview. The stable Windows installer is unchanged.

[Linux and Deck builds](https://github.com/zcozns-maker/UCL/actions/workflows/linux-native.yml) | [Setup and testing](tools/linux/README.md) | [UCL Core SDK](core/README.md) | [Emulator guide](docs/Emulator-integration.md)

Open a successful run and download the artifact. Extract one matching tarball. Linux and Steam Deck use the same x86-64 engine. On Deck use Desktop Mode and start SteamDeck.sh. No Proton required.

For developers, the SDK archive contains the static USB library, headers, CMake package and device probe. Test with a wired Joy-Con 2 grip. Native Bluetooth support is still pending.
