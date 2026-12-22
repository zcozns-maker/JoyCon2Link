"""Release-specific acceptance checks. IDs are stable within a build."""
from joycon2link import __version__


def preview(version):
    return not all(part.isdigit() for part in version.split("."))


CONTROLLER = (
    ("identify", "Connect one controller", "Note its model, firmware, adapter and connection. Confirm one card or native Windows input. Check Profiles for the expected label family."),
    ("buttons", "Physical labels", "Press each face, D-pad and shoulder button separately. Check system buttons, stick clicks and rear buttons where present. Release each one. The input name should match the controller and clear on release."),
    ("axes", "Sticks and triggers", "In Performance start a run. Sweep both sticks, center them and squeeze each trigger. Check direction, full travel and return to neutral."),
    ("motion", "Motion and feedback", "In a compatible game, tilt each supported axis and trigger rumble. Check the correct hand, LEDs and battery. Skip features the device lacks."),
    ("mapping", "Mapping and persistence", "Save the current layout first. Swap two buttons on an eligible pad. Check the physical name stays the same and game output changes. Restart UCL and verify, then restore the original layout."),
    ("wake", "Disconnect and reconnect", "Disconnect, wake with a regular button and repeat after restarting UCL. Confirm the same controller returns without a duplicate or stuck press."),
    ("transport", "USB, Bluetooth and receiver", "Repeat over each available connection. Switch from cable to wireless and back. Check that each press produces one game action."),
    ("mixed", "Second controller", "Connect a different pad. Move both together. Disconnect one, wake it and confirm the other keeps working."),
    ("overnight", "Long idle", "Leave UCL open overnight with the controller asleep. Wake it and play for five minutes. Record any drops or need to re-pair."),
)

BUILDS = {
    "0.2.6.dev6": (
        ("visibility", "Software · test center", "Open Help and Settings > General. In a preview, Tests stays visible. Mark a result, add notes, switch tabs and restart. Verify results persist for this build."),
        ("report", "Software · reporting", "Copy results. Confirm build, case names, statuses and your notes. Verify no automatic submission. Reset only a disposable run."),
        ("cancel", "Software · cancel and backup", "Close the emulator. Use a COPY of its settings. Review a change and cancel. Confirm the copy is unchanged. Apply once and verify a backup appears beside it."),
        ("conflict", "Software · conflict protection", "On a second disposable copy apply a mapping, edit another setting externally, then attempt restore. Expect refusal. Never run this check on live settings."),
        ("dolphin", "Dolphin · GameCube or Wii", "Retarget an existing supported controller device index. Check the selected player's buttons and stick directions, then close Dolphin and check restore."),
        ("cemu", "Cemu · XInput", "Try an existing single XInput controller profile. Verify the new device index, GamePad input and unchanged axis settings. Check restore before launching with a live profile."),
        ("pcsx2", "PCSX2 · port selection", "Retarget one existing SDL or XInput pad. Verify both sticks, buttons and independent player order. Confirm hotkeys and the other port stay unchanged."),
        ("eden", "Eden · DSU", "Use a copy of qt-config.ini. Select Manual output and check local DSU. Apply the current grip. Test A/B, stick direction and tilt per hand. Verify settings after restarting Eden."),
        ("eglantine", "Eglantine · DSU", "Check the config is recognized before applying. Test joined and split layouts separately, motion slots and reconnect. Record the exact build and any unsupported format."),
        ("restore", "Software · restore and redo", "With the emulator closed, restore the untouched backup. Compare it with the original copy byte for byte. Restore the new backup to redo the change."),
        ("grip", "Hardware · grip and wireless", "Test both Joy-Cons wireless and in the USB grip. Check GL/GR, motion, LEDs and rumble per hand. Unplug and verify automatic wireless return."),
        ("direct", "Hardware · Lichii regression", "Test Lichii Direct join/split, optical mouse away from the grip, motion, rumble and Steam Home. Check that manual emulator edits did not change Direct bindings."),
        ("rate", "Hardware · timing", "Compare Auto and a supported manual interval in Tune. Record negotiated timing and gaps during movement. Check manual selection survives reconnect. Return to the previous setting."),
    )
}


def suites(version=__version__):
    result = {}
    if preview(version):
        result["Build checks"] = BUILDS.get(version, ())
    result["New controller"] = CONTROLLER
    return result
