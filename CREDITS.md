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
