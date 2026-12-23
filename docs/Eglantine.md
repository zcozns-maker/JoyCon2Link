# Eglantine integration proposal

Preview 9 adds an [experimental Direct source adapter](../integrations/direct/README.md). Full emulator testing is pending. The following notes describe the earlier configuration path.

**Status** · UCL 0.2.6 Preview 6 has a conditional settings editor. No Eglantine changes have been submitted. Live input and motion remain unverified.

## Start with the existing input driver

At Eglantine-Community/Eglantine commit [3016237](https://github.com/Eglantine-Community/Eglantine/commit/3016237a5f61b08f64a4c0b276f001e8d72076c0), [input registration](https://github.com/Eglantine-Community/Eglantine/blob/3016237a5f61b08f64a4c0b276f001e8d72076c0/src/input_common/main.cpp) registers the UDP client as `cemuhookudp`. The [UDP implementation](https://github.com/Eglantine-Community/Eglantine/blob/3016237a5f61b08f64a4c0b276f001e8d72076c0/src/input_common/drivers/udp_client.cpp) uses a host-derived GUID, server port and pad index. Its button, analog and motion binding builders supply separate control fields.

That supports a DSU trial. Confirm the actual settings file format on the target build independently. The GUI refusing an unrecognized file is a useful compatibility result.

## First test

1. Record the exact Eglantine revision and platform. Configure the target players once in Eglantine, close it and duplicate the active settings folder. Keep an untouched reference copy.
2. In UCL select Manual output, enable DSU and confirm the controller cards report motion. Open Emulators, Switch / Switch 2, Eglantine. Check local DSU. This only verifies the local server replies.
3. Choose Configure or restore. Select the disposable qt-config.ini and leave Motion only enabled. Review the players. Confirm locally, then compare with the original. The preview should update UDP and motion settings while preserving button and stick mappings.
4. Use an isolated emulator profile for live testing. Confirm the emulator lists the expected UDP pads. Verify pitch, yaw and roll by moving one hand at a time. Check player ownership after disconnect and simultaneous wake.
5. In a second copy, turn off Motion only to test the current grip mapping. Test dual, single upright and sideways in both player orders. The full mapping replaces the affected players' buttons, sticks, type, connected flag and motion. Joined mode leaves P2 untouched.
6. Close Eglantine before restoring. An emulator rewrite may change the file. If automatic restore refuses, retain both copies and compare before replacing anything. Record each outcome under Tests.

## Questions for maintainers

- Is the current serialized controller format stable enough for external profiles? Is there a supported import path or a way to provide a temporary profile?
- Can the client preserve a player's binding through a short UDP disconnect without restarting emulation?
- Would a display-only source label hook be welcome? Existing generic UDP identifiers alone do not identify the physical pad family.
- Which features, if any, require a native backend after testing DSU? Candidates include per-hand feedback, optical contact and live join/split.

## Proposed contribution order

First add a small anonymized fixture for one supported build. Exercise the GUID, port, server order, axis signs and mappings against the actual client. Submit isolated reconnect or label fixes only for reproduced failures. Consider a separate opt-in Direct backend once the concrete limitations are known. See [shared integration requirements](Emulator-integration.md).
