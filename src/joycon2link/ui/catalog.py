"""Local hardware catalog. Device scans do not claim or pair hardware."""
from pathlib import Path
from queue import Queue, Empty
import sqlite3
from threading import Thread
from uuid import uuid4
from PySide6.QtCore import QTimer, Qt, QStandardPaths
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QComboBox, QLineEdit,
    QLabel, QTreeWidget, QTreeWidgetItem, QPushButton, QInputDialog)
from joycon2link.dev_catalog import catalog, scan, connected, database, Device, identity
from joycon2link.protocol.report import Button
from joycon2link.controller_db import FEATURES, devices, mappings, search
from joycon2link.ui.profiles import names_for
from random import sample
from time import monotonic


def _control_labels():
    for key in ("a", "b", "x", "y", "back", "start"):
        yield key, key.capitalize()
    for direction in ("Up", "Right", "Down", "Left"):
        yield "dp" + direction.lower(), "D-pad " + direction
    for side in ("Left", "Right"):
        for key, name in (("x", "stick X"), ("y", "stick Y"), ("stick", "stick click"),
                          ("shoulder", "shoulder"), ("trigger", "trigger")):
            yield side.lower() + key, side + " " + name
    for prefix, count in (("Paddle", 4), ("Misc", 6)):
        for n in range(1, count + 1):
            yield prefix.lower() + str(n), f"{prefix} {n}"


class Catalog(QWidget):
    def __init__(self, owner, dongle=False):
        super().__init__()
        self.owner = owner
        self.dongle = dongle
        self.kind = "Dongles" if dongle else "Controllers"
        self.found = {}
        self.local = {}
        self.queue = Queue()
        root = QVBoxLayout(self)
        note = QLabel("Support applies to the listed features. USB IDs can be shared or imitated. "
                      "A local test does not change official support. No automatic uploads or driver changes.")
        note.setWordWrap(True)
        root.addWidget(note)
        tools = QHBoxLayout()
        self.find = QLineEdit()
        self.find.setPlaceholderText("Search model or hardware ID")
        self.filter = QComboBox()
        self.filter.addItems(["All","Supported","Partial","Untested","Unsupported","Detected","My tests"])
        if not dongle:
            self.filter.addItems(["Community mappings", "Hardware index"])
        self.scan_button = QPushButton("Scan adapters" if dongle else "Scan controllers")
        for w in (self.find,self.filter,self.scan_button):
            tools.addWidget(w)
        root.addLayout(tools)
        selectors = QHBoxLayout()
        self.feature = QComboBox()
        self.feature.setAccessibleName("Mapped controls")
        self.feature.addItems(["All mapped controls", *FEATURES])
        self.feature.insertSeparator(self.feature.count())
        for key, label in _control_labels():
            self.feature.addItem(label, key)
        self.platform = QComboBox()
        self.platform.setAccessibleName("Mapping platform")
        self.platform.addItem("All platforms")
        for selector in (self.feature, self.platform):
            selectors.addWidget(selector)
            selector.currentIndexChanged.connect(self.render)
        root.addLayout(selectors)
        self.table = QTreeWidget()
        self.table.setRootIsDecorated(False)
        self.table.setHeaderLabels(["Model","ID or family","Support","Features / evidence"])
        self.table.setColumnWidth(0,185)
        self.table.setColumnWidth(1,108)
        self.table.setColumnWidth(2,102)
        root.addWidget(self.table,1)
        self.info = QLabel()
        self.info.setTextFormat(Qt.PlainText)
        self.info.setWordWrap(True)
        root.addWidget(self.info)
        row = QHBoxLayout()
        self.challenge = QPushButton("Check live buttons")
        self.challenge.setVisible(not dongle)
        self.challenge.clicked.connect(self.verify)
        self.check_timer = QTimer(self)
        self.check_timer.timeout.connect(self.step)
        self.test = QPushButton("Test selected")
        self.add = QPushButton("Identify new model and test")
        self.review = QPushButton("Open last local test")
        for w in (self.test,self.challenge,self.add,self.review):
            row.addWidget(w)
        root.addLayout(row)
        self.review.clicked.connect(self.resume)
        self.test.clicked.connect(lambda: self.begin(False))
        self.add.clicked.connect(lambda: self.begin(True))
        self.scan_button.clicked.connect(self.start)
        self.filter.currentIndexChanged.connect(self.render)
        self.find.textChanged.connect(self.render)
        self.table.currentItemChanged.connect(self.detail)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.render()

    def records(self, record=None):
        root = Path(QStandardPaths.writableLocation(QStandardPaths.GenericDataLocation)) / "JoyCon2Link"
        root.mkdir(parents=True,exist_ok=True)
        self.local = {k:(n,e,r) for k,n,e,r in database(root/"hardware.sqlite3",self.kind,record)}

    def showEvent(self, event):
        super().showEvent(event)
        try:
            self.records()
        except (OSError,sqlite3.Error) as exc:
            self.info.setText(str(exc))
        if not self.dongle:
            descriptors = {k:v for k,v in self.found.items() if v[1]=="HID descriptor only"}
            self.found = {**descriptors, **connected(self.owner.hub.snapshot().controllers)}
        self.render()

    def start(self):
        self.scan_button.setEnabled(False)
        self.info.setText("Reading device descriptors...")
        def worker(q,dongle):
            try:
                q.put((scan(dongle),""))
            except Exception as exc:
                q.put(({},type(exc).__name__))
        Thread(target=worker,args=(self.queue,self.dongle),daemon=True).start()
        self.timer.start(100)

    def poll(self):
        try:
            self.found, error = self.queue.get_nowait()
        except Empty:
            return
        self.timer.stop()
        self.scan_button.setEnabled(True)
        if not self.dongle:
            self.found.update(connected(self.owner.hub.snapshot().controllers))
        self.find.clear()
        self.filter.setCurrentText("Detected")
        self.render()
        if error:
            self.info.setText("Descriptor scan unavailable ("+error+"). Showing UCL links only.")

    def render(self):
        self.table.clear()
        community = self.filter.currentText() == "Community mappings"
        self.feature.setVisible(community)
        self.platform.setVisible(community)
        self.find.setPlaceholderText("Search model, ID, GUID or control" if community else "Search model or hardware ID")
        if self.filter.currentText() == "Hardware index":
            self.rows = {}
            self.table.setHeaderLabels(["Model", "VID:PID", "Family", "Source"])
            for device in devices(self.find.text()):
                item = QTreeWidgetItem([device.name, device.hardware_id, device.family, device.source])
                item.setToolTip(0, device.name)
                self.table.addTopLevelItem(item)
            self.table.setCurrentItem(self.table.topLevelItem(0))
            self.detail()
            return
        if community:
            self.rows = {}
            if self.platform.count() == 1:
                self.platform.addItems(sorted({row.platform for row in mappings()}))
            self.table.setHeaderLabels(["Model", "VID:PID", "Platform", "Mapped controls"])
            control = self.feature.currentData() or ""
            feature = self.feature.currentText() if self.feature.currentIndex() and not control else ""
            platform = self.platform.currentText() if self.platform.currentIndex() else ""
            for record in search(self.find.text(), platform, feature=feature, control=control):
                summary = ", ".join(record.features) or ", ".join(sorted(record.controls)) or "No complete controls"
                item = QTreeWidgetItem([record.name, record.hardware_id or "Unknown",
                                        record.platform, summary])
                item.setToolTip(0, record.name)
                item.setData(3, Qt.UserRole, record.guid + "   " + ", ".join(sorted(record.controls)))
                item.setToolTip(3, record.line)
                self.table.addTopLevelItem(item)
            self.table.setCurrentItem(self.table.topLevelItem(0))
            self.detail()
            return
        self.table.setHeaderLabels(["Model","ID or family","Support","Features / evidence"])
        self.rows = catalog(self.dongle)
        for k,v in {**self.local,**self.found}.items():
            self.rows.setdefault(k,Device(k,v[0],"Untested","Local candidate"))
        for k,d in sorted(self.rows.items(), key=lambda item:(item[0] not in self.found,item[1].name)):
            if self.find.text().casefold() not in (d.name+" "+k+" "+self.local.get(k,("",))[0]).casefold():
                continue
            mode = self.filter.currentText()
            if mode not in ("All",d.status) and not (mode=="Detected" and k in self.found or mode=="My tests" and k in self.local):
                continue
            detail = self.found[k][1] if k in self.found else d.scope
            item = QTreeWidgetItem([d.name,k,d.status,detail])
            item.setToolTip(3,detail)
            self.table.addTopLevelItem(item)
        self.table.setCurrentItem(self.table.topLevelItem(0))
        self.detail()

    def detail(self):
        item = self.table.currentItem()
        if self.filter.currentText() in ("Community mappings", "Hardware index"):
            self.test.setEnabled(False)
            self.review.setEnabled(False)
            self.challenge.setEnabled(False)
            count = self.table.topLevelItemCount()
            if self.filter.currentText() == "Hardware index":
                self.info.setText(f"{count} hardware references from SDL and community mappings. Search by name, family or ID. "
                                  "Shared IDs may have multiple entries. Use Detected to test a device.")
                return
            selected = "\n" + item.data(3, Qt.UserRole) if item else ""
            self.info.setText(f"{count} SDL GameControllerDB mappings. These bindings do not verify hardware "
                              "features or UCL support. Hover over a mapping for its original bindings." + selected)
            return
        self.test.setEnabled(bool(item))
        key = item.text(1) if item else ""
        self.review.setEnabled(key in self.local)
        if not item:
            self.info.setText("No matches. Scan again or add a model as an unverified suggestion.")
            self.challenge.setEnabled(False)
            return
        self.challenge.setEnabled(True)
        parts = [self.rows[key].scope]
        if key in self.found:
            parts.append("Last scan: " + self.found[key][1])
        if key in self.local:
            parts.append("Local record: " + " / ".join(self.local[key]))
        self.info.setText("  |  ".join(parts))

    def verify(self):
        item = self.table.currentItem()
        if not item:
            return
        self.key = item.text(1)
        rows = [r for r in self.owner.hub.snapshot().controllers if r["connected"]
                and identity(r) == self.key]
        if len(rows) != 1:
            self.info.setText("Connect exactly one matching controller in UCL to run this check.")
            return
        row = rows[0]
        self.address = row["address"]
        keys = ("UP","DOWN","LEFT","RIGHT") if row["model"] == "left" else ("A","B","X","Y")
        self.sequence = sample(keys,3)
        self.names = names_for(self.owner.hub,row)
        self.release = True
        self.deadline = monotonic()+30
        self.check_timer.start(35)
        self.step()

    def step(self):
        r = next((r for r in self.owner.hub.snapshot().controllers
                  if r["address"] == self.address and r["connected"] and identity(r) == self.key),None)
        item = self.table.currentItem()
        if (not self.isVisible() or not item or item.text(1) != self.key or
                not r or monotonic() > self.deadline):
            self.check_timer.stop()
            self.info.setText("Check stopped. Keep one device selected and connected, then retry.")
            return
        bits = r["physical_buttons"]
        if self.release:
            if bits:
                self.info.setText("Release all buttons.")
                return
            self.release = False
        if not self.sequence:
            self.check_timer.stop()
            proof = "3 live controls checked / " + r["source"]
            self.found[self.key] = (r["label"],proof)
            self.info.setText(proof + ". Start Test selected to record this evidence. Model authenticity is unconfirmed.")
            return
        key = self.sequence[0]
        self.info.setText("Press and release "+self.names[key]+" alone. "+str(len(self.sequence))+" remaining.")
        if bits:
            if bits == int(Button[key]):
                self.sequence.pop(0)
            self.release = True

    def begin(self, custom):
        item = self.table.currentItem()
        if not item and not custom:
            return
        key = item.text(1) if item else ""
        name = item.text(0) if item else ""
        if custom:
            attached = key in self.found and self.filter.currentText()=="Detected"
            prompt = ("Name for detected "+key if attached else "Unverified model (scan and select Detected to match hardware)")
            name,ok = QInputDialog.getText(self,"Identify hardware",prompt)
            if not ok or not name.strip():
                return
            name = " ".join(name.split())[:40]
            if not attached:
                key = "local-"+uuid4().hex[:10]
        evidence = self.found.get(key,("", "Self-reported only"))[1]
        run = f"{name[:32]} {key} {uuid4().hex[:8]}"
        try:
            self.records((key,name,evidence,run))
        except (OSError, sqlite3.Error) as exc:
            self.info.setText("Cannot save local test. "+str(exc))
            return
        self.open_run(run)

    def resume(self):
        item = self.table.currentItem()
        if item and item.text(1) in self.local:
            self.open_run(self.local[item.text(1)][2])

    def open_run(self, run):
        self.owner.set_tests_enabled(True)
        page = self.owner.checks
        page.suite.setCurrentText("New dongle" if self.dongle else "New controller")
        if run not in page.runs:
            page.runs[run] = {}
            page.run.addItem(run)
        page.run.setCurrentText(run)
        page.persist()
        self.owner.tabs.setCurrentWidget(page)
