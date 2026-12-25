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
