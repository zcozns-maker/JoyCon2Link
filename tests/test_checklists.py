from joycon2link import __version__
from joycon2link.diag.checklists import preview, suites, BUILDS


def test_release_must_have_build_specific_checks():
    if preview(__version__):
        checks = BUILDS[__version__]
        assert len(checks) >= 2
        assert any("hardware" in title.lower() for _,title,_ in checks)
        assert any("software" in title.lower() for _,title,_ in checks)
        assert len({key for key,_,_ in checks}) == len(checks)
        assert all(title and detail for _,title,detail in checks)
    assert list(suites("0.2.6")) == ["New controller", "New dongle"]


def test_local_results_and_stable_visibility(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox
    from PySide6.QtCore import QSettings
    from joycon2link.ui import test_center as tc
    app = QApplication.instance() or QApplication([])
    db = QSettings(str(tmp_path/"runs.ini"), QSettings.IniFormat)
    monkeypatch.setattr(tc, "settings", lambda:db)
    assert not tc.visible("0.2.6")
    assert tc.visible("0.2.6.dev6")
    db.setValue("enabled", True)
    assert tc.visible("0.2.6")
    page = tc.ChecksPage(None, "0.2.6.dev6")
    page.status.setCurrentText("Fail")
    page.notes.setPlainText("test note")
    page.next_check()
    assert page.status.currentText() == "Pending"
    assert page.notes.toPlainText() == ""
    page.suite.setCurrentIndex(1)
    monkeypatch.setattr(QInputDialog, "getText", lambda *a: ("Second", True))
    page.new_run()
    page.status.setCurrentText("Pass")
    other = tc.ChecksPage(None, "0.2.6.dev6")
    other.list.setCurrentRow(0)
    assert other.notes.toPlainText() == "test note"
    assert other.status.currentText() == "Fail"
    other.suite.setCurrentIndex(1)
    assert other.run.currentText() == "Second"
    assert "Pass 1" in other.progress.text()
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.Yes)
    other.reset()
    assert "Pass 0" in other.progress.text()
    other.suite.setCurrentIndex(0)
    assert "Fail 1" in other.progress.text()
    stable = tc.ChecksPage(None, "0.2.6")
    assert stable.suite.count() == 2 and stable.suite.findText("New dongle") == 1 and stable.status.currentText() == "Pending"
    for p in (page,other,stable):
        p.close()
    app.processEvents()
