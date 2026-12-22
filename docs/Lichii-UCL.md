# UCL Direct display patch for Lichii

[Upstream request](https://github.com/zortos293/Lichii/pull/3421#issuecomment-7965058184) · [Patch discussion](https://github.com/zortos293/Lichii/pull/3421#issuecomment-7965301447)

The UCL preview does not patch an installed emulator. This optional source diff targets Lichii nx2 at 74b5271053e1675d05aa4904979cf3bfc59319e5. It passed forward and reverse application checks on the six affected files. Compilation and hardware testing are pending.

## What changes

- Direct input device names become UCL Direct (Left, Right or Dual).
- Button cells display the physical source button. A B press assigned to an A action reads B.
- Stick directions use the source hand, axis and configured inversion. Stick clicks are separate controls. GL and GR keep their distinct IDs.
- Advanced settings and the displayed hotkey name use UCL. The serialized engine, hotkey identifier, settings and protocol stay unchanged.
- Other input drivers retain their normal label generation. Per-device custom labels in UCL are local. Direct currently supplies Joy-Con bindings, not arbitrary controller legends.

## Review from a clean Lichii source checkout

Save the [raw diff](../tools/Lichii-UCL-labels.patch) outside the source checkout. Use its absolute path below. If the check fails, stop and review the upstream changes.

```sh
git apply --check /path/to/Lichii-UCL-labels.patch
git apply /path/to/Lichii-UCL-labels.patch
git diff --stat
```

Build Lichii using its normal instructions. Verify Left, Right and Dual, remapped B to A, SL/SR, GL/GR, D-pad, Home, Capture, both sticks, inversion, turbo and alternate bindings. Check that saved profiles reopen and that the existing join/split hotkey still works. Check a keyboard and a normal SDL controller for regressions.

To undo just this diff in an otherwise unchanged checkout, run `git apply --reverse --check /path/to/Lichii-UCL-labels.patch` and then `git apply --reverse /path/to/Lichii-UCL-labels.patch`. Rebuild after reverting.
