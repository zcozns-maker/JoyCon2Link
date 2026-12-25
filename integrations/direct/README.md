# UCL Direct for Preview 12

## Receiver restart with P1 offline

Use Preview 12 of both UCL and the Eglantine companion. After assigning extra players, turn off P1 and restart only Eglantine. Keep UCL Direct running and move a stick on another player. That player should resume in the same slot with P1 neutral. Check saved mappings separately. An intentional stop of Direct ends the session and clears assignments.

When the 800 ms capability lease expires with extra slots reserved, UCL sends an eight-byte UCL-4P/? query at most four times per second while polling. The new receiver responds with UCL-4P/2 without changing inputs or refreshing stale hands. Older receivers ignore the query. If using the Preview 11 receiver, reconnect P1 to resume.

## Preview 11 and 12 setup

## Local Eglantine multiplayer test

Use the matching Preview 11 UCL and Eglantine-UCL builds together. Keep native BLE auto-connect off in Eglantine while UCL owns the controllers. Under Emulators enable Auto-switch output, choose Eglantine and select Direct. Connect the first player and wait for receiver confirmation.

1. Bind P1 to UCL Direct Dual in Eglantine. Move each Joy-Con and check its motion separately.
2. In UCL open Emulators > Direct input. Choose P2 and the connected DS4. Repeat with P3 and the third-party Pro pad. Bind UCL Direct P2 and P3 in Eglantine. P4 accepts another full controller.
3. Save and reopen Controls. Hold a button on P2, disconnect P2 and keep moving P1 and P3. Reconnect P2. The same device identity should return to P2. Stop Direct to clear additional assignments.
4. Check P1 vibration on each hand. Report the emulator build, controller model, connection type and which hand responded.

The original P1 packets stay at 52 bytes. After UCL-4P/2 from the selected Eglantine endpoint, additional slots use J2LK v2 with slot 1–3 in byte 7 and a little-endian float trigger at offset 52. Axis 2 exposes travel on each additional hand. Default ZL/ZR bindings remain digital. Stale input clears after about 250 ms per hand. P1 Joy-Con feedback uses J2LR and a 180 ms expiry. Full-pad rumble, automatic split to P4 and game mouse feedback remain pending.

For a simulated test, compile tests/ucl_mixed_readback.cpp with the Direct driver, Eglantine input engine and its dependencies using UCL_DIRECT_PORT=26775. Close Eglantine first. Run python tests/ucl_mixed_readback.py with the compiled harness path as its argument.

## Preview 10 compatibility

## Choose a route

Use the existing Direct option with a Direct-capable Lichii build. For ordinary Eden and Eglantine installations keep Automatic. Their new Direct options require a custom build. Selecting Direct on an unmodified build can leave you without input.

In Emulators > Direct input, keep Joy-Con hands or select one connected full controller UCL already decodes. Selection is session-only. Choose Dual for a full controller. If a device disappears, check the selected source before resuming. An unrelated controller should never take over.

## Build a test copy

Use a separate clean source checkout and the emulator project's build instructions. Work from the UCL root. Replace the sample paths below. Use Eglantine in place of Eden for the other target.

```sh
python integrations/direct/patch.py Eden /path/to/checkout --save /path/to/Eden.patch
git -C /path/to/checkout apply --check /path/to/Eden.patch
git -C /path/to/checkout apply /path/to/Eden.patch
```

The generator needs Python 3.10+ and Git. Choose a new patch filename outside the checkout. If the source check fails, stop and review the revision. Build the modified emulator into its own directory. Keep your original executable and back up settings before testing.

## Try it

1. Enable automatic output switching in Emulators and choose Direct for the patched target. Launch that build. In Controls choose UCL Direct Dual or the separate Left and Right devices for individual hands. Clear competing bindings on the same player.
2. Move a stick. Receiver confirmed means the local receiver acknowledged a report. Check the game's actual response separately. Test both sticks, D-pad, face buttons and triggers. Verify one action per press.
3. For a full controller with supported motion, check tilt on the right motion channel. Analog triggers become digital at half travel. Extra controls may require manual binding. Full-pad rumble is pending.
4. Disconnect while holding a button. Input should release. Reconnect and check both sticks again. Close the emulator and verify UCL returns to the previous route.

To roll back, restore Automatic and use the original emulator. To undo the source changes, run both commands with the same patch file. Rebuild if reusing that checkout.

```sh
git -C /path/to/checkout apply --reverse --check /path/to/Eden.patch
git -C /path/to/checkout apply --reverse /path/to/Eden.patch
```

## Verification and limits

The receiver uses loopback UDP, port 26774 for Eden and 26775 for Eglantine. Lichii retains 26771. The new adapters release stale input after about 250 ms. Acknowledgements indicate traffic only.

The included Eden-10.patch and Eglantine-10.patch target the revisions below. Use the patch matching your source tree or generate a fresh patch using the steps above.

- [Eglantine 3016237a](https://github.com/Eglantine-Community/Eglantine/tree/3016237a5f61b08f64a4c0b276f001e8d72076c0) compiled and launched on Windows x64 using cached dependencies and an empty portable user/config directory. The emulator acknowledged two UCL Direct sessions on port 26775.
- [Eden 8bc56280](https://github.com/eden-emulator/mirror/tree/8bc56280e7287cc887479d5a2821858e279c67d8) passed an isolated compile of the Direct driver, input engine and registration code with clang-cl 22. The full Windows build requires clang-cl 23 or newer and remains unverified.

Physical controllers and in-game behavior still need testing on both emulators. These adapters are experimental and have no implied upstream support.
