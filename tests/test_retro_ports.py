import pytest
from joycon2link.setup.retro_ports import commit, preview, restore_preview

BASE = b'\xef\xbb\xbfinput_player1_joypad_index = "0" # first\r\ninput_player2_joypad_index=1\r\nkeep = "value"\r\n'


def test_roundtrip_and_redo(tmp_path):
    file = tmp_path / "retroarch.cfg"
    file.write_bytes(BASE)
    change = preview(file, [1, 0])
    assert len(change.summary) == 2 and file.read_bytes() == BASE
    backup = commit(change)
    assert backup.read_bytes() == BASE
    assert file.read_bytes() == BASE.replace(b'"0"', b'"1"').replace(b'=1', b'=0')
    redo = commit(restore_preview(file, backup))
    assert file.read_bytes() == BASE
    commit(restore_preview(file, redo))
    assert file.read_bytes() == change.after


def test_no_clobber(tmp_path):
    file = tmp_path / "retroarch.cfg"
    file.write_bytes(BASE)
    change = preview(file, [2])
    file.write_bytes(BASE+b"changed")
    with pytest.raises(ValueError):
        commit(change)
    file.write_bytes(BASE)
    backup = commit(change)
    file.write_bytes(change.after+b"other")
    with pytest.raises(ValueError):
        restore_preview(file, backup)
    file.write_bytes(change.after)
    backup.write_bytes(b"broken")
    with pytest.raises(ValueError):
        restore_preview(file, backup)


@pytest.mark.parametrize("extra,ports", [(b"", [1, 1]), (b"", [1, 2, 3]),
    (b"input_player1_joypad_index=0", [2]), (b'#include "other"', [1]), (b"", [-1])])
def test_refuse_ambiguous(tmp_path, extra, ports):
    file = tmp_path / "retroarch.cfg"
    file.write_bytes(BASE+extra)
    with pytest.raises(ValueError):
        preview(file, ports)
    assert file.read_bytes() == BASE+extra
