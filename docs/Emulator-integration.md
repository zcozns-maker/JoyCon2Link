# UCL emulator integration guide

Use one adapter per emulator. [Eglantine](Eglantine.md) and [Eden](Eden.md) are the first targets. [Lichii](Lichii-UCL.md) provides a reference for a native path. These are integration plans, not certifications.

## Choose the smallest change that works

1. Verify standard gamepad input. Document the emulator build, operating system, controller, firmware, connection and input backend. Record physical and virtual devices separately.
2. Add motion through an existing provider where available. UCL's DSU path normally uses loopback port 26760. Check the configured address and port. A version reply alone proves neither emulator subscription nor gyro operation.
3. Prefer native profile import. Otherwise build a narrowly scoped adapter for an established settings format. Reject ambiguous formats. Preview the intended player, source and changed fields. Require confirmation, an adjacent backup, a stale-file check and a reversible write. Avoid modifying saves, accounts, keys or unrelated input profiles.
4. Only propose upstream work for demonstrated gaps. Separate input, display and feedback changes so they can be tested independently.

## Physical label contract

Resolve the source before applying a game action remap. Identify the reported controller model, input backend and control. A PlayStation cross mapped to a Nintendo B action should display × on the source side. Distinguish stick movement from stick clicks and left SL/SR from right SL/SR using the hand context.

A raw button number or axis sign has no universal physical meaning. Generic DSU and virtual gamepads cannot carry every original device marking. A future, optional metadata interface could expose a session-scoped controller ID, player, hand, family and control legend. Do not send persistent hardware identifiers. Preserve the emulator's binding IDs and fallback names when metadata is missing. This metadata interface is a proposal only.

## Direct reference for developers

Read [the sender](../src/joycon2link/output/lichii_direct.py) before implementing a receiver. The current Lichii-specific path targets 127.0.0.1 port 26771. Do not start competing receivers on the same endpoint. A future design needs explicit target selection or independent ports.

| Message | Direction | Purpose |
|---|---|---|
| J2LK v1 | UCL to receiver | Hand, flags, monotonic time, buttons, stick pair, angular rates and acceleration |
| J2LM v1 | UCL to receiver | Hand, optical contact and coordinates |
| J2LQ v1 | Receiver to UCL | Optical data request by hand |
| J2LR v1 | Receiver to UCL | Hand-specific vibration, sequence and time limit |

Keep the receiver opt-in and local. Validate packet size, version, hand, numeric values and lifetime. On timeout release held controls and stop feedback. Never silently change the wire format. Do not assume this Joy-Con path represents other families.

## Test matrix for each adapter

- Capture a minimal synthetic settings fixture. Test unsupported versions, optional fields, duplicate keys, BOM, line endings, alternate player order and changes between preview and apply.
- Test a clean launch, 10 reconnect cycles, USB handoff, sleep, simultaneous wake and a second controller continuing through a drop.
- Verify face labels, stick axes and clicks, diagonal hats, analog travel, motion orientation and feedback routing. Repeat with Steam closed and open. Use one game action per physical press as the duplicate-input check.
- Verify restore, redo and refusal after unrelated edits. Compare the original bytes. Keep real configs and backups private.
- Record test results in UCL Tests. For a new preview add versioned hardware and software cases to [the checklist catalog](../src/joycon2link/diag/checklists.py) and run the [release check](../tests/test_checklists.py).

## Next adapters

Dolphin, Cemu and PCSX2 currently retarget supported existing devices. Verify actual device enumeration and player order before implementing complete presets. Then evaluate RetroArch cores, DuckStation, RPCS3, Azahar, melonDS, Xenia, xemu, Flycast and the remaining [roadmap](../ROADMAP.md) targets. Keep a separate verification record per emulator and platform.
