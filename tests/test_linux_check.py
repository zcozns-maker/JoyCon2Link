import runpy
from pathlib import Path

diagnose = runpy.run_path(str(Path(__file__).resolve().parents[1]/"tools"/"check_linux.py"))["diagnose"]


def test_linux_features_separate():
    result = diagnose("linux", lambda path, _: path != "/.flatpak-info", lambda _: False,
                      lambda name: name == "evdev", lambda _: False)
    assert result["uinput_present"] and not result["uinput_writable"]
    assert result["evdev"] and not result["bleak"]
    assert not result["flatpak_environment"]
    assert diagnose("win32", None, None, None, None)["platform"] == "other"
