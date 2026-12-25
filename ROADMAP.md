# Universal Controller Link roadmap

Updated December 25, 2026 · [Development branch](https://github.com/zcozns-maker/UCL/tree/dev/native-linux) · [Builds and checks](https://github.com/zcozns-maker/UCL/actions)

[Windows 0.2.5](https://github.com/zcozns-maker/UCL/releases/tag/v0.2.5) is stable. [Preview 12](https://github.com/zcozns-maker/UCL/releases/tag/v0.2.6.dev12) is the published Windows preview. The work below targets Desktop Preview 13 and Core 0.3.0 preview. Development builds can change between commits.

## What works in software and what comes next

| Area | In development | Next milestone |
| --- | --- | --- |
| Desktop and Core | Desktop can call the Core vibration encoder with a Python fallback. The bridge opens no devices. | Share input decoding next. Verify byte parity and keep one reader per physical pad. |
| Controller catalog | 1,986 searchable records cover 1,412 vendor/product pairs, including aliases. Mapping data describes controls. CI compares upstream sources and exports reviewed capabilities. | Review additions, preserve licenses, and record controller, firmware and transport evidence separately. Weekly scheduling starts when the workflow reaches the default branch. |
| Virtual testing | Replay two players, low battery, dropped links, stale and truncated reports, and Steam routing decisions. Core tests exercise virtual SDL input, handoffs and packet boundaries. | Extend replay to four players and mixed transports. Compare long sessions for stuck buttons and missed rumble stops. |
| Emulator setup | Eden and Eglantine offer DSU motion or full mapping. Dolphin, Cemu and PCSX2 can retarget existing profiles through P4. RetroArch edits up to four consecutive ports. | Check launch, restart, rollback and per-game overrides on each supported emulator version. Keep unrelated game patches out. |
| Desktop views | Player slots, Device Focus and couch layouts. Ten model variants share 2D outlines and projected 3D shell and stick geometry. | Refine grips, shoulder controls and materials against physical references. Check small displays, both themes and high Windows scaling. |

## Before promotion

- **Windows 10 and 11** — pair both hands, wake repeatedly, switch between Bluetooth and the USB grip, and verify independent motion, GL/GR, battery and vibration stop.
- **Linux and Steam Deck** — check permissions, reconnect, suspend/resume and Steam Input in Desktop and Gaming Mode. A successful Linux package build does not establish hardware compatibility.
- **Coexistence** — test with Steam Input, native emulator input and other remappers. Confirm one action per press, no hidden devices by default and no leftover output after exit.
- **Core SDK** — build a clean C++17 consumer, run packet and handoff tests, check bundled licenses and verify a host can use Core with Desktop closed.
- **Release** — review CI, publish checksums and credits, describe known limitations and keep a rollback path.

## Longer term

Expand native transports and controller-specific capabilities. Priorities include Steam Controller, GameCube adapters and WaveBird, classic pads, guitars, wheels and accessibility devices. Retain SDL interoperability and let host applications own their interface and bindings. Catalog entries are research leads until a physical test confirms behavior.

[Core developer guide](https://github.com/zcozns-maker/UCL/blob/dev/native-linux/core/README.md) · [Emulator guide](https://github.com/zcozns-maker/UCL/blob/dev/native-linux/docs/Emulator-integration.md) · [Linux setup](https://github.com/zcozns-maker/UCL/blob/dev/native-linux/tools/linux/README.md) · [Credits](https://github.com/zcozns-maker/UCL/blob/dev/native-linux/CREDITS.md) · [Earlier roadmap and detailed emulator matrix](https://github.com/zcozns-maker/UCL/blob/6935a5f1937f4e34823788692a5dba8b7e35bba1/ROADMAP.md)
