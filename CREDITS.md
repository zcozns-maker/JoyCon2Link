# Universal Controller Link credits

UCL grew out of JoyCon2Link. Thank you to the [project contributors](https://github.com/zcozns-maker/UCL/graphs/contributors), maintainers of the tools below, and testers who supplied controller measurements, logs and bug reports. Testers stay anonymous unless they agree to public credit.

## Controller research and integration

See the [UCL Core acknowledgments](https://github.com/zcozns-maker/UCL/blob/dev/native-linux/core/CREDITS.md) for ndeadly, JoeGeC, TheFrano, Nadeflore, SDL, joy2-protocol, libjoy2 and other protocol references. The packaged copy is in core/CREDITS.md.

- [v1993](https://v1993.github.io/cemuhook-protocol/) documented the Cemuhook UDP protocol used for DSU motion.
- [Logan-Gaillard's Joy2Win](https://github.com/Logan-Gaillard/Joy2Win) inspired the original press-hold timing, gyro gain setting and report-rate display. Joy2Win also acknowledges narr_the_reg and ndeadly for their help.
- [Lichii contributors](https://github.com/zortos293/Lichii) developed the host targeted by the Direct integration patch. The upstream context in that patch belongs to its original authors.
- Thanks to [Eglantine contributors](https://github.com/Eglantine-Community/Eglantine), the maintainers who provided integration and documentation feedback, and [mrformaggio005 for PR 1320](https://github.com/Eglantine-Community/Eglantine/pull/1320). [mrformaggio005's experimental release](https://github.com/mrformaggio005/Eglantine-BLE-switch-2-controllers-mouse-mode-hd-rumble-2/releases/tag/v1.1.0-sw2-r2) was a comparison point.
- [RetroArch](https://docs.libretro.com/guides/input-and-controls/), [BetterJoy](https://github.com/Davidobot/BetterJoy), [JoyShockMapper](https://github.com/JibbSmart/JoyShockMapper), [AntiMicroX](https://github.com/AntiMicroX/antimicrox) and the other projects in [our comparison](https://github.com/zcozns-maker/UCL/blob/dev/native-linux/core/RESEARCH.md) informed design and testing. References do not imply endorsement or inclusion of their code.

## Desktop design

The linked gamepad icon is an original SVG adaptation of a concept created with OpenAI image generation. Home and Players take inspiration from Nintendo’s Wii and Switch controller menus. UCL draws its own controller shapes in Qt using hardware from Nintendo, Sony Interactive Entertainment and Microsoft as visual references. The models are illustrative. No manufacturer photos or 3D files ship with these views.

## Software and hardware dependencies

Components vary by build. Each retains its own terms. Preserve original copyright and license notices alongside this acknowledgment.

- Bluetooth and USB access use [Google Bumble](https://github.com/google/bumble), [Bleak](https://github.com/hbldh/bleak), [BlueZ](https://www.bluez.org/), [libusb](https://libusb.info/), [libusb-package](https://pypi.org/project/libusb-package/), [python-libusb1](https://github.com/vpelletier/python-libusb1), [HIDAPI](https://github.com/libusb/hidapi) and [hidapi Python bindings](https://pypi.org/project/hidapi/).
- Windows integrations use [PyWinRT](https://github.com/pywinrt/pywinrt), [vgamepad](https://github.com/yannbouteiller/vgamepad) and Nefarius's [ViGEm](https://github.com/nefarius/ViGEmBus) ecosystem.
- Linux evdev input uses [python-evdev](https://python-evdev.readthedocs.io/) and the Linux kernel input subsystem.
- The UI and packaging rely on [Python](https://www.python.org/), [Qt for Python and PySide6](https://doc.qt.io/qtforpython-6/), [PyInstaller](https://pyinstaller.org/) and their contributors. [pytest](https://pytest.org/) and [CMake](https://cmake.org/) support testing and builds.
- Realtek Semiconductor Corporation supplied the firmware redistributed in applicable Windows builds through linux-firmware. See NOTICE and firmware/LICENCE.rtlwifi_firmware.txt.

- Windows builds made with UCL_SDL_PREFIX include [SDL3](https://github.com/libsdl-org/SDL) by Sam Lantinga and SDL contributors. See third_party/SDL3/LICENSE.txt in the bundle.

## Keeping credits current

When contributing code, translations, art, icons, fonts, documentation, patches or research, identify the creator, source, version and changes in the same pull request. Preserve attribution in the affected files and include applicable license texts with distributed copies. For original contributions, use the contributor's preferred public name. Flag uncertain provenance for review before distribution. Never infer permission from attribution alone.

## Packaged notices

Desktop builds include a third_party/INDEX.txt inventory (inside _internal on Windows). It lists the build environment's direct and transitive dependencies with versions, project links and the license files found in their wheel metadata. Check entries marked REVIEW before publishing. Native binaries and artwork also need manual review.

Supplemental texts come from [Qt Base 6.8.3](https://github.com/qt/qtbase/tree/v6.8.3/LICENSES), [Chris Liechti's pySerial 3.5](https://github.com/pyserial/pyserial/blob/v3.5/LICENSE.txt) and [CPython](https://github.com/python/cpython). Keep the license matching the packaged interpreter. The inventory does not grant rights or replace the original notices.

## Review and testing tools

[GitHub Actions](https://github.com/features/actions), [CodeQL](https://codeql.github.com/), [Dependabot](https://github.com/dependabot), [CodeRabbit](https://www.coderabbit.ai/), [Ruff](https://github.com/astral-sh/ruff), [mypy](https://github.com/python/mypy), [Hypothesis](https://github.com/HypothesisWorks/hypothesis), [pytest-cov](https://github.com/pytest-dev/pytest-cov), [coverage.py](https://coverage.readthedocs.io/), [pytest-timeout](https://github.com/pytest-dev/pytest-timeout) and [actionlint](https://github.com/rhysd/actionlint) support review and automated testing. See core/CREDITS.md for native testing tools.

## Controller catalog

[MDQ and SDL_GameControllerDB contributors](https://github.com/mdqinc/SDL_GameControllerDB/tree/3fcd764d7663159540146fc2840e044938581c1e) maintain the community mappings. Copyright (C) 1997-2025 Sam Lantinga. The original database and zlib notice ship together in the catalog directory. UCL adds lookup and browsing separately. [SDL contributors](https://github.com/libsdl-org/SDL) provide the gamepad, Steam handle and virtual joystick APIs. Community listings do not imply hardware testing or endorsement.

The hardware index is a UCL adaptation of [SDL joystick device groups](https://github.com/libsdl-org/SDL/blob/f00dc919ca35b9756316e86c4777392de442f9b2/src/joystick/SDL_joystick.c) and [Valve's controller descriptions](https://github.com/libsdl-org/SDL/blob/f00dc919ca35b9756316e86c4777392de442f9b2/src/joystick/controller_list.h). Credit to Sam Lantinga, Valve Corporation and SDL contributors. The catalog includes SDL-NOTICES.txt with the upstream notices.

## Development tools and models

The catalog comparison uses [SDL](https://github.com/libsdl-org/SDL) controller lists and [SDL_GameControllerDB](https://github.com/mdqinc/SDL_GameControllerDB) community mappings. The [Core credits](core/CREDITS.md) cover protocol authors and source notices. UCL contributors created the procedural controller geometry using Qt for Python. Model names identify compatible designs and remain the property of their respective owners.

Steering and pedal usages follow the [USB-IF HID Usage Tables 1.5](https://usb.org/sites/default/files/hut1_5.pdf). The Classic input adapter uses the interrupt event exposed by [Google Bumble](https://github.com/google/bumble/blob/main/bumble/hid.py). UCL contributors wrote the model routing, normalization, assignment and packaging changes.

Preview 19 uses [Bumble](https://github.com/google/bumble) for Classic discovery, pairing and L2CAP. UCL contributors wrote the session policy and Windows adapter integration. Windows bond storage uses [Microsoft DPAPI](https://learn.microsoft.com/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata).

Previews 20-27. UCL contributors implemented adapter selection, response curves and the local monitor interface. Bluetooth transport uses [Google Bumble](https://github.com/google/bumble), including HID, GATT and L2CAP. The desktop uses [Qt for Python](https://doc.qt.io/qtforpython-6/). Original project work and software simulations do not imply hardware certification.

UCL adapts the DualSense packet fields and presets from the
[SDL controller test](https://github.com/libsdl-org/SDL/blob/release-3.4.20/test/testcontroller.c)
for Python and per-device settings. SDL contributors, zlib license. See the bundled SDL3 license.

[Receiver research](docs/Receiver-research.md) references Valve, Activision, Nordic Semiconductor, Corsair, Acrox, Insignia, SDL contributors, Linux HID maintainers, ghlre and ykeara. Documentation research only. No firmware or driver code was incorporated.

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
