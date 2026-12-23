# UCL Direct for Preview 9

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

Patch application and reversal were checked against selected input source files from [an Eden mirror](https://github.com/sniperking1234/eden/tree/9ea98dbb4cedaf7791c7ea25a8d3de8b8b6c8c17) and [Eglantine](https://github.com/Eglantine-Community/Eglantine/tree/3016237a5f61b08f64a4c0b276f001e8d72076c0). A standalone C++ receiver handled simulated UCL input. Neither full emulator build nor physical hardware has been verified with these adapters. No upstream integration is implied.
