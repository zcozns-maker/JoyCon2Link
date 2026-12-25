from pathlib import Path
import runpy

from joycon2link.protocol import native, rumble
from joycon2link.controller_db import hardware_index


def test_replay():
    lab = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/controller_lab.py"))
    assert lab["run"](64)["late"] == 64


def test_codec_fallback(monkeypatch, tmp_path):
    assert native.load_encoder(Path("relative.dll")) is None
    assert native.load_encoder(tmp_path / "missing.dll") is None
    monkeypatch.setattr(rumble, "_NATIVE", None)
    expected = rumble.encode_band_packet(2, 4, 6)
    monkeypatch.setattr(rumble, "_NATIVE", lambda *args: None)
    assert rumble.encode_band_packet(2, 4, 6) == expected
    monkeypatch.setattr(rumble, "_NATIVE", lambda *args: b"!" * 17)
    assert rumble.encode_band_packet(2, 4, 6) == b"!" * 17


def test_hardware_index():
    records = hardware_index()
    assert len(records) > 1000
    assert records == hardware_index()

    assert any(r.hardware_id == "1430:070b" and "Guitar Hero Live" in r.name for r in records)
    assert any(r.hardware_id == "1430:1705" and "DJ Hero" in r.name for r in records)
