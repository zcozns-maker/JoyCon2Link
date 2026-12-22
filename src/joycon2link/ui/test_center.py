"""Manual acceptance testing. No writes to devices, emulators or network."""
import json
from PySide6.QtCore import Qt, QSettings
from PySide6.QtWidgets import (QApplication, QWidget, QLabel, QComboBox, QPushButton,
    QVBoxLayout, QHBoxLayout, QPlainTextEdit, QListWidget, QMessageBox, QInputDialog)
from joycon2link import __version__
from joycon2link.diag.checklists import suites, preview

RESULTS = ("Pending", "Pass", "Fail", "Skip")


def settings():
    return QSettings("JoyCon2Link", "TestCenter-v1")


def visible(version=__version__):
    return preview(version) or settings().value("enabled", False, type=bool)


class ChecksPage(QWidget):
    def __init__(self, hub, version=__version__, storage=None):
        super().__init__()
        self.hub, self.version = hub, version
        self.store = settings() if storage is None else storage
        self.catalog = suites(version)
        self.active = None
        box = QVBoxLayout(self)
        title = QLabel(f"UCL {version}   ·   Manual tests")
        title.setObjectName("title")
        box.addWidget(title)
        row = QHBoxLayout()
        self.suite, self.run = QComboBox(), QComboBox()
        self.suite.addItems(self.catalog)
        row.addWidget(self.suite)
        row.addWidget(self.run, 1)
        new = QPushButton("New run")
        new.clicked.connect(self.new_run)
        row.addWidget(new)
        box.addLayout(row)
        self.progress = QLabel()
        box.addWidget(self.progress)
        body = QHBoxLayout()
        self.list = QListWidget()
        self.list.setWordWrap(True)
        body.addWidget(self.list, 4)
        pane = QVBoxLayout()
        self.instructions = QLabel()
        self.instructions.setWordWrap(True)
        self.instructions.setTextFormat(Qt.PlainText)
        pane.addWidget(self.instructions)
        self.status = QComboBox()
        self.status.addItems(RESULTS)
        pane.addWidget(self.status)
        self.notes = QPlainTextEdit()
        self.notes.setPlaceholderText("What happened? Include model, connection, build and steps to reproduce. Avoid personal details.")
        pane.addWidget(self.notes)
        advance = QPushButton("Next check")
        advance.clicked.connect(self.next_check)
        pane.addWidget(advance)
        body.addLayout(pane, 5)
        box.addLayout(body, 1)
        row = QHBoxLayout()
        self.message = QLabel("Saved locally. Copy includes run name and notes. Nothing is sent.")
        self.message.setWordWrap(True)
        row.addWidget(self.message, 1)
        for name, fn in [("Copy results", self.copy), ("Reset run", self.reset)]:
            b = QPushButton(name)
            b.clicked.connect(fn)
            row.addWidget(b)
        box.addLayout(row)
        self.suite.currentIndexChanged.connect(self.load_runs)
        self.run.currentIndexChanged.connect(self.load_cases)
        self.list.currentRowChanged.connect(self.select)
        self.status.currentIndexChanged.connect(self.save)
        self.notes.textChanged.connect(self.save)
        self.load_runs()

    def load_runs(self):
        self.key = self.version + "/" + self.suite.currentText()
        self.cases = self.catalog[self.suite.currentText()] or (
            ("missing", "Missing build checklist", "Report this build number in Reporting. Use New controller for the standard checks."),
        )
        try:
            self.runs = json.loads(self.store.value(self.key, "{}"))
            if not isinstance(self.runs, dict) or not all(isinstance(r, dict) for r in self.runs.values()):
                self.runs = {}
        except (ValueError, TypeError):
            self.runs = {}
        if not self.runs:
            self.runs = {"First run": {}}
        self.run.blockSignals(True)
        self.run.clear()
        self.run.addItems(self.runs)
        self.run.setCurrentText(self.store.value(self.key+"-last", ""))
        self.run.blockSignals(False)
        self.load_cases()

    def new_run(self):
        name, ok = QInputDialog.getText(self, "New test run", "Controller or test name")
        name = name.strip()[:64]
        if ok and name:
            if name not in self.runs:
                self.runs[name] = {}
                self.run.addItem(name)
            self.run.setCurrentText(name)
            self.persist()

    def load_cases(self):
        self.active = None
        self.data = self.runs[self.run.currentText()]
        self.list.clear()
        self.list.addItems([title for _, title, _ in self.cases])
        self.update_progress()
        self.list.setCurrentRow(next((i for i,(key,_,_) in enumerate(self.cases)
                                      if self.value(key)[0] == "Pending"), 0))
        if self.run.currentText() != "First run" or self.store.contains(self.key+"-last"):
            self.store.setValue(self.key+"-last", self.run.currentText())

    def value(self, key):
        value = self.data.get(key)
        if isinstance(value, list) and len(value) == 2 and value[0] in RESULTS and isinstance(value[1], str):
            return value
        return ("Pending", "")

    def select(self, index):
        self.active = None
        if index < 0:
            return
        key, title, detail = self.cases[index]
        self.instructions.setText(title + "\n\n" + detail)
        status, notes = self.value(key)
        self.status.setCurrentText(status)
        self.notes.setPlainText(notes)
        self.active = key

    def persist(self):
        self.store.setValue(self.key, json.dumps(self.runs))
        if self.store.status() != QSettings.NoError:
            self.message.setText("Could not save test results. Copy them before closing.")

    def save(self):
        if self.active:
            self.data[self.active] = [self.status.currentText(), self.notes.toPlainText()]
            self.persist()
            self.update_progress()

    def update_progress(self):
        counts = dict.fromkeys(RESULTS, 0)
        for i,(key,title,_) in enumerate(self.cases):
            state = self.value(key)[0]
            counts[state] += 1
            item = self.list.item(i)
            item.setText(f"{state}   ·   {title}")
            item.setToolTip(title)
        self.progress.setText("     ".join(f"{key} {v}" for key,v in counts.items()))

    def next_check(self):
        self.list.setCurrentRow((self.list.currentRow()+1) % len(self.cases))

    def copy(self):
        text = [f"UCL {self.version} | {self.suite.currentText()} | {self.run.currentText()}",
                self.progress.text()]
        for key,title,_ in self.cases:
            state, notes = self.value(key)
            text.append(f"[{state}] {title}   {notes}".rstrip())
        QApplication.clipboard().setText("\n".join(text))
        self.message.setText("Copied locally. Review before sharing through Reporting.")

    def reset(self):
        if QMessageBox.question(self, "Reset this run?", "Clear this run's results and notes?",
                                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            self.data.clear()
            self.persist()
            self.load_cases()
