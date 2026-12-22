from pathlib import Path
import runpy
import pytest

tools = Path(__file__).resolve().parents[1] / "tools"
replay = runpy.run_path(str(tools / "replay_controls.py"))["replay"]
compare = runpy.run_path(str(tools / "compare_reports.py"))["candidates"]
profile = compare({"idle":["02"]*3, "green":["03"]*3, "strum":["00"]*3})
frames = [dict(hex=h, held=keys) for h,keys in [
    ("02", []), ("03", ["green"]), ("00", ["strum"]), ("01", ["green", "strum"])]]


def test_idle_singles_and_chord():
    assert replay(profile, frames)["passed"]
    assert not replay(profile, frames[:-1])["passed"]
    result = replay(profile, frames+[dict(hex="03", held=[])])
    assert not result["passed"] and result["failures"][0]["unexpected"] == ["green"]


def test_ambiguous_rejected():
    with pytest.raises(ValueError):
        replay(compare({"idle":["00"]*3, "green":["03"]*3}), frames)
