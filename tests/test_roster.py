from types import SimpleNamespace
import pytest
from joycon2link.output.roster import Roster


def test_order_reservations():
    kinds = dict(a="left", b="right", c="pro")
    r = Roster().set_player(0, ("a", "b"), kinds).fill(kinds)
    assert r.players[:2] == (("a", "b"), ("c",))
    assert r.status({"c", "a"})[:2] == ("Waiting", "Ready")
    assert r.fill(["c", "d"]).players[2] == ("d",)
    assert r.status(["b", "c", "a"])[0] == "Ready"
    with pytest.raises(ValueError):
        r.set_player(2, ("c",), kinds)
    with pytest.raises(ValueError):
        r.set_player(0, ("a", "c"), kinds)


def test_dialog_refresh():
    from PySide6.QtWidgets import QApplication
    from joycon2link.ui.roster import RosterDialog
    app = QApplication.instance() or QApplication([])
    rows = [dict(address=k, model=k, label=k, connected=True) for k in ("left","right")]
    hub = SimpleNamespace(snapshot=lambda: SimpleNamespace(controllers=rows))
    d = RosterDialog(hub)
    d.first.setCurrentIndex(1)
    d.second.setCurrentIndex(2)
    d.assign()
    assert "Ready" in d.lines[0].text()
    rows[1]["connected"] = False
    d.refresh()
    assert "Waiting" in d.lines[0].text()
    d.clear()
    assert "Open" in d.lines[0].text()
    d.close()
    app.processEvents()
