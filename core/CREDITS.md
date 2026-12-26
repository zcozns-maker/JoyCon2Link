# UCL Core credits

Thank you to the [UCL and JoyCon2Link contributors](https://github.com/zcozns-maker/UCL/graphs/contributors) and everyone who documented hardware, reproduced bugs and tested builds. The library carries the project MIT license in LICENSE.

## Protocol references

- [ndeadly and contributors](https://github.com/ndeadly/switch2_controller_research) documented Switch 2 Bluetooth advertisements, GATT services and HID report layouts.
- [JoeGeC and joycon2android contributors](https://github.com/JoeGeC/joycon2android) documented field offsets, motion measurements, initialization and rumble formats.
- [TheFrano and joycon2cpp contributors](https://github.com/TheFrano/joycon2cpp) documented alternative stick offsets and motion scaling.
- [Nadeflore and switch2-controllers contributors](https://github.com/Nadeflore/switch2-controllers) and [SDL contributors](https://github.com/libsdl-org/SDL) are credited in the desktop rumble research behind the Core encoder.
- [joy2-protocol and libjoy2 contributors](https://docs.rs/joy2-protocol) informed the original protocol research.

## Integration and design

[Qt contributors](https://www.qt.io/) provide the optional Qt Bluetooth API. Hosts link their own Qt installation. Windows wired input uses Microsoft HID and SetupAPI. Linux wired input uses the kernel hidraw interface. [SDL gamepad labels](https://wiki.libsdl.org/SDL3/SDL_GetGamepadButtonLabel) and [InputPlumber](https://shadowblip.github.io/InputPlumber/) informed the position and player APIs. See RESEARCH.md for additional project comparisons.

Thanks to the Eglantine maintainers for feedback on a standalone, UI-independent library and concise maintainer documentation. Protocol references and design feedback do not imply that upstream projects ship, endorse or maintain UCL.

## Review and testing tools

Thanks to the [LLVM and Clang contributors](https://clang.llvm.org/) for AddressSanitizer and UndefinedBehaviorSanitizer, and [Cppcheck contributors](https://cppcheck.sourceforge.io/) for C++ static analysis. GitHub Actions hosts the checks. CodeRabbit and GitHub CodeQL provide repository review tooling.

[Nefarius and HidHide contributors](https://docs.nefarius.at/projects/HidHide/) provide the optional Windows device filtering used by Desktop. Core's per-source routing is an independent in-process implementation. It includes no HidHide driver code.

## Controller catalog

[MDQ and SDL_GameControllerDB contributors](https://github.com/mdqinc/SDL_GameControllerDB/tree/3fcd764d7663159540146fc2840e044938581c1e) maintain the community mappings. Copyright (C) 1997-2025 Sam Lantinga. The original database and zlib notice ship together in the catalog directory. UCL adds lookup and browsing separately. [SDL contributors](https://github.com/libsdl-org/SDL) provide the gamepad, Steam handle and virtual joystick APIs. Community listings do not imply hardware testing or endorsement.

The hardware index is a UCL adaptation of [SDL joystick device groups](https://github.com/libsdl-org/SDL/blob/4bfd37513cc099f79cda9b8cf3617351b3daf185/src/joystick/SDL_joystick.c) and [Valve's controller descriptions](https://github.com/libsdl-org/SDL/blob/4bfd37513cc099f79cda9b8cf3617351b3daf185/src/joystick/controller_list.h). Credit to Sam Lantinga, Valve Corporation and SDL contributors. The catalog includes SDL-NOTICES.txt with the upstream notices.

The optional Desktop codec wraps the existing UCL rumble encoder and shares its protocol credits above. The catalog review and capability export derive from the SDL and community sources credited here. Keep the catalog notices with any redistributed data.

UCL contributors wrote the reader preferences, seat selection and bounded Classic input envelope checks for Preview 18. The host integration follows [Google Bumble HID](https://github.com/google/bumble/blob/main/bumble/hid.py).

Preview 19 uses [Bumble](https://github.com/google/bumble) for Classic discovery, pairing and L2CAP. UCL contributors wrote the session policy and Windows adapter integration. Windows bond storage uses [Microsoft DPAPI](https://learn.microsoft.com/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata).

Previews 20-27. UCL contributors implemented adapter selection, response curves and the local monitor interface. Bluetooth transport uses [Google Bumble](https://github.com/google/bumble), including HID, GATT and L2CAP. The desktop uses [Qt for Python](https://doc.qt.io/qtforpython-6/). Original project work and software simulations do not imply hardware certification.

Preview 28. UCL contributors implemented six-fret input in C++ and Python using USB field information from [ghlre GHLtarUtility](https://github.com/ghlre/GHLtarUtility/blob/master/PS3Guitar.cs) and [Linux HID identifiers](https://github.com/torvalds/linux/blob/master/drivers/hid/hid-ids.h). Pairing control references [SDL 3.4.20](https://github.com/libsdl-org/SDL/blob/release-3.4.20/src/joystick/hidapi/SDL_hidapi_steam.c). No receiver firmware is included.

Preview 37. UCL contributors developed the standalone runtime, replay checks, monitor and desktop integration. Thanks to Ryujinx and SDL contributors for the configuration and input conventions and to ghlre for the USB report documentation referenced above.

Preview 38. UCL contributors wrote the native input host, routing, diagnostic UI and tests. The optional worker uses [SDL 3.4.20](https://github.com/libsdl-org/SDL/tree/release-3.4.20) gamepad and HID APIs by SDL contributors (zlib license). The guitar mapping continues to use the ghlre references above. No firmware is included.

Preview 39. UCL contributors implemented the native Windows BLE transport and offline diagnostics with [Microsoft C++/WinRT](https://github.com/microsoft/cppwinrt) from the Windows SDK. Valve layout notes derive from local Windows device metadata. No receiver firmware included.

Preview 40. UCL contributors developed the Windows input bridge, receiver report comparison and tests. The [SDL Valve controller definitions](https://github.com/libsdl-org/SDL/blob/main/src/joystick/hidapi/steam/controller_constants.h) were reviewed for protocol context. No firmware or additional third-party code was imported.

Preview 41. UCL contributors implemented feedback routing, single-session adapter reservations, pairing handoff and timed USB observation. The worker reuses UCL rumble and command layouts credited above, Microsoft WinRT and SDL HID APIs. No receiver firmware is included.

Preview 42. UCL contributors wrote the mixed-length HID comparison and desktop sweep analysis. Research references include [Activision filing XLU0000654](https://manuals.plus/m/2fec9a46fe1ee97d5c2c57945a6c7fc85db6cbf163db66d634bfe3716a893960), [Great Scott Gadgets sweep format](https://hackrf.readthedocs.io/en/stable/hackrf_tools.html), [SDL contributors](https://github.com/libsdl-org/SDL/blob/main/src/joystick/hidapi/SDL_hidapi_steam.c) and [hilll.dev](https://hilll.dev/blog/flashing-the-firmware-and-bootloader-of-a-steam-controller-dongle). No new third-party code, firmware or assets included.

Preview 43. UCL contributors wrote the signal timing comparison, BLE recovery and HCI diagnostics. Protocol references include [ndeadly and contributors](https://github.com/ndeadly/switch2_controller_research), [Bumble](https://github.com/google/bumble) and [Bluetooth SIG Core specification](https://www.bluetooth.com/specifications/specs/core-specification-5-4/). No new external code or firmware bundled.

Preview 44. UCL contributors implemented native Windows host write scheduling, offline pairing simulation and repeated signal comparison. The worker uses the existing UCL pairing frames. See [Switch 2 controller research by ndeadly and contributors](https://github.com/ndeadly/switch2_controller_research) and [Microsoft C++/WinRT](https://github.com/microsoft/cppwinrt). No new external code or firmware included.

Preview 45. UCL contributors implemented the Windows dedicated USB worker, C++ discovery and offline transport tests. References include [libusb contributors](https://libusb.sourceforge.io/api-1.0/group__libusb__syncio.html), [Google Bumble](https://github.com/google/bumble), [Microsoft C++/WinRT](https://github.com/microsoft/cppwinrt) and the [Bluetooth SIG](https://www.bluetooth.com/specifications/specs/core-specification-5-4/). The app dynamically uses the existing replaceable libusb DLL under LGPL-2.1-or-later, with notices in third_party. The SDK worker requires a separate libusb runtime for live use. No new firmware included.

Preview 46. UCL contributors independently implemented offline trace analysis using the UCL Env research archive (HANDOFF.md, trace.cpp and test.py), [USBPcap capture format](https://desowin.org/usbpcap/captureformat.html) and [SDL 3.4.20 Steam driver](https://github.com/libsdl-org/SDL/blob/release-3.4.20/src/joystick/hidapi/SDL_hidapi_steam.c). No external source files or private captures redistributed.

Previews 47-53. Original UCL native host, session monitor and output work. Protocol and API references include [Bluetooth SIG Core](https://www.bluetooth.com/specifications/specs/), [Google Bumble](https://github.com/google/bumble) Realtek driver and existing bond layout, [ViGEmClient](https://github.com/nefarius/ViGEmClient), [vgamepad](https://github.com/yannbouteiller/vgamepad), [SDL](https://github.com/libsdl-org/SDL), Microsoft WinRT and DPAPI, libusb and the previously credited UCL Joy-Con protocols. Existing packaged libraries and firmware retain their notices. Research only, [Nordic Gazell](https://devzone.nordicsemi.com/f/nordic-q-a/97257/manage-channel-table-with-gazell-pairing), [nRFgo parameters](https://0w0.pw/nRFGo_SDK/gzp__params_8h.html) and the [community GH Live dongle experiment](https://www.reddit.com/r/CloneHero/comments/1xbh4li/built_my_own_guitar_hero_dongle/). No Gazell code or third-party dongle firmware was incorporated.

## Preview 55 packet analysis

UCL contributors implemented the offline detector using the [Nordic nRF24L01 specification, sections 7.3 and 7.4](https://devzone.nordicsemi.com/cfs-file/__key/support-attachments/beef5d1b77644c448dabff31668f3a47-aad1a46f307945a7b0204fd969e86bdf/content.pdf) as a format reference. The [SDL Steam HID driver](https://github.com/libsdl-org/SDL/blob/main/src/joystick/hidapi/SDL_hidapi_steam.c) informed USB event interpretation. Neither reference establishes guitar compatibility.

## Preview 62

Original UCL work on HCI scanning, two-radio sessions, feedback, UI and offline capture comparison uses the previously credited Bluetooth SIG, SDL, ViGEmClient, vgamepad, libusb and Nintendo protocol references. [Nordic Gazell pairing guide](https://docs.nordicsemi.com/r/bundle/nrf5_sdk_v17.1.1/page/gzp_02_user_guide.html) informed research only. No Valve or Gazell firmware is distributed. Thanks to [CodeRabbit](https://github.com/zcozns-maker/UCL/pull/3) for the neutral reconnect fixture review.

## UCL Core 0.3.0 Developer Preview

UCL contributors prepared the SDK, offline checks and installed consumer examples. The optional Windows workers require the separately supplied [SDL 3.4.20 runtime](https://github.com/libsdl-org/SDL/releases/tag/release-3.4.20) by Sam Lantinga and SDL contributors under the zlib license. Keep the SDL license with the runtime. Controller database and device index attribution remain in the catalog. No third-party radio firmware is bundled.
