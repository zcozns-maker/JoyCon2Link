# Eden integration proposal

Preview 9 adds an [experimental Direct source adapter](../integrations/direct/README.md). Full emulator testing is pending. The following notes describe the earlier configuration path.

**Status** · UCL 0.2.6 Preview 6 generated a dry run for both available mapping modes from an installed Eden desktop configuration. The original file was left unchanged. This confirms file compatibility for that sample only. Emulator behavior, current upstream input implementation and platform differences still need verification.

Upstream reference: [Eden project](https://git.eden-emu.dev/eden-emu/eden/).

## Minimum viable integration

Start with the existing virtual controller for buttons and sticks. Add DSU for motion. Keep this route usable without a custom Eden build.

1. Record Eden version, platform and whether the installation is portable. Close Eden and duplicate the active configuration. Use only the copy for the first review.
2. In UCL choose Manual output. Enable DSU and verify a live motion sample in Profiles. Open Emulators, Switch / Switch 2, Eden and run Check local DSU.
3. Select Configure or restore and point it to the copy of qt-config.ini. Leave Motion only selected. Confirm the preview lists the intended players. Verify existing SDL or other button bindings remain unchanged.
4. On an isolated test profile, verify left and right motion independently and then together. Check stationary drift, recenter, reconnection and wake without relaunching the game. Repeat after restarting Eden.
5. Test a full profile on a separate copy. Disable Motion only and verify both stick directions, A/B, D-pad, shoulder buttons, Start/Plus and player order. Check if selecting a physical or Steam device alongside DSU causes duplicate actions.
6. Restore the untouched test copy using the adjacent backup and compare the result with the original bytes. Verify that a later independent change blocks restoration. Record results under Tests.

## Configuration contract to verify upstream

- The desktop sample uses a Controls section, UDP server list and enable flags, player-prefixed motion and input keys and default flags. UCL requires existing fields and refuses incomplete layouts.
- Preserve unrelated server entries and their order. Compare the GUID, port and pad values Eden generates itself with UCL's proposed bindings before advertising support. Verify that an existing secondary DSU server does not change player identity.
- Check whether controller type values or player-specific overrides differ across builds. Never assume a desktop profile can be copied into an Android or Linux install.
- Determine whether Eden exposes a profile-import API. Prefer that for future work where supported.

## Proposed upstream request after testing

Could Eden expose short source-control labels and stable motion-slot identity for external controllers? We can provide an anonymized profile fixture, exact revision and reproduction steps. We would like to test a small display or reconnect change independently before proposing native Direct support.

See [common test and protocol notes](Emulator-integration.md).
