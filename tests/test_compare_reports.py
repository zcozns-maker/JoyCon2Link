from pathlib import Path
import runpy
import pytest

candidates = runpy.run_path(str(Path(__file__).resolve().parents[1]/"tools"/"compare_reports.py"))["candidates"]


def test_skip_counter_and_shared_bits():
    result = candidates({"idle":["02 01","02 02","02 03"],
                         "green":["07 01","07 02","07 03"],
                         "strum":["04 01","04 02","04 03"]})
    assert result["unstable_bits"] == 2 and result["shared_bits"] == 1
    assert result["candidates"]["green"] == [dict(byte=0, mask="0x01", active_low=False)]
    assert result["candidates"]["strum"] == [dict(byte=0, mask="0x02", active_low=True)]


def test_no_guess():
    assert candidates({"idle":["ff"]*3, "same":["ff"]*3})["candidates"]["same"] == []
    for data in ({"idle":["ff"]*3}, {"idle":["ff"]*3,"a":["00ff"]*3},
                 {"idle":["ff"]*3, "a":["00"]}):
        with pytest.raises(ValueError):
            candidates(data)
