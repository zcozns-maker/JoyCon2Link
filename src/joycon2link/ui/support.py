"""Short in-app instructions and user-reviewed public issue drafts."""
from urllib.parse import urlencode, quote

from PySide6.QtCore import QUrl, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFormLayout, QFrame, QHBoxLayout, QLabel,
    QLineEdit, QPlainTextEdit, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from joycon2link import __version__, product_name
from joycon2link.ble.dongles import ADAPTERS, TESTED_ID

ISSUES = "https://github.com/zcozns-maker/JoyCon2Link/issues/new"
KINDS = ("Bug", "Dongle works", "Dongle does not work")


def draft_url(title, body):
    return ISSUES + "?" + urlencode({"title": title, "body": body}, quote_via=quote)


def label(text, style=""):
    item = QLabel(text)
    item.setTextFormat(Qt.TextFormat.PlainText)
    item.setWordWrap(True)
    item.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    item.setObjectName(style)
    return item


class Page(QScrollArea):
    def __init__(self, title, subtitle):
        super().__init__()
        self.setWidgetResizable(True)
        host = QWidget()
        self.setWidget(host)
        self.stack = QVBoxLayout(host)
        self.stack.setContentsMargins(24, 20, 24, 20)
        self.stack.setSpacing(12)
        self.stack.addWidget(label(title, "title"))
        self.stack.addWidget(label(subtitle))

    def card(self, heading):
        frame = QFrame()
        frame.setObjectName("card")
        self.stack.addWidget(frame)
        box = QVBoxLayout(frame)
        box.setContentsMargins(16, 12, 16, 14)
        box.setSpacing(8)
        box.addWidget(label(heading, "live"))
        return box


class HelpPage(Page):
    def __init__(self, setup):
        super().__init__("Quick help", "Start with Auto. You can change connections later.")
        direct = self.card("Direct input")
        direct.addWidget(label("In Emulators select Lichii, Eden or Eglantine. Direct input chooses Joy-Con hands "
            "or a single connected full pad for this session. For Eden and Eglantine use Auto-switch output "
            "and Direct only with the experimental source patch. Select UCL Direct Dual in the emulator. "
            "Use Universal to return to the usual virtual controller and DSU setup."))
        devices = self.card("Controller and dongle support")
        devices.addWidget(label("Devices > Supported controllers or Dongles lists support by feature. "
                                "Scan, select a detected model and choose Test selected. For an unknown model "
                                "choose Identify new model and test. Local results never certify hardware. "
                                "Use My tests to reopen a run. Settings > Controllers chooses Windows virtual "
                                "output by family. Enable label sharing only for a compatible local plugin."))
        testing = self.card("Test a controller")
        testing.addWidget(label("Previews always show Tests with checks for that build. On stable, enable "
                                "Settings > General > Show Tests tab. Choose New controller and New run "
                                "for each pad. Mark Pass, Fail or Skip and add notes. Results stay local. "
                                "Use Copy results and review them before sharing through Reporting."))
        quick = self.card("Connect and play")
        quick.addWidget(label("1. Open Connection setup and choose Auto or Windows Bluetooth.\n"
                              "2. Hold SYNC until the lights move. Check each controller card for input.\n"
                              "3. Next time, press a normal button to wake each paired Joy-Con."))
        button = QPushButton("Connection setup")
        button.clicked.connect(setup)
        quick.addWidget(button, alignment=Qt.AlignmentFlag.AlignLeft)
        mapping = self.card("Configure an emulator")
        mapping.addWidget(label("Windows - In Emulators, turn on Auto-switch output to follow recognized running apps. "
                                "Choose the rule for each emulator in its guide. Automatic uses Direct for Lichii and "
                                "Manual for others. Set up virtual pads and DSU first. Focus one emulator if several "
                                "are open. Close all recognized emulators to restore your previous output."))
        mapping.addWidget(label("Close the emulator and make a disposable settings copy first. In Emulators, "
                                "choose your system and emulator, then Configure or restore. Eden and Eglantine "
                                "start with motion only. Confirm the preview only if the file and players match. "
                                "Restore uses the adjacent UCL backup and stops if later edits are detected."))
        play = self.card("Choose your controls")
        play.addWidget(label("Lichii Direct   Enable Direct in both apps, restart, then select the Direct device in Lichii. "
                             "Join or split there. For supported games, choose Game and Automatic in Settings > Mouse."))
        play.addWidget(label("Manual   Choose your grip in Home. Use Emulator setup for virtual gamepads and DSU motion."))
        play.addWidget(label("Steam overlay with Lichii Direct   With Joy-Con hands and Hand off by focused window "
                             "enabled, tap Home for Steam or Capture + Home for Lichii. If Home fails, try Shift+Tab "
                             "at the game menu. If only the keyboard works, try running Steam, UCL and Lichii "
                             "normally without administrator privileges."))
        recover = self.card("Missing a controller?")
        recover.addWidget(label("Check charge. Press a button, then try Pair and hold SYNC. "
                                "If a card is stuck, use Disconnect on that card and wake it again. "
                                "Sleep keeps the card. Disconnect clears its session. Both keep pairing."))
        hardware = self.card("Dedicated USB adapters")
        hardware.addWidget(label("Confirmed at 7.5 ms", "live"))
        hardware.addWidget(label(ADAPTERS[TESTED_ID] + "  (" + TESTED_ID + ")"))
        hardware.addWidget(label("Suggested options · unconfirmed", "warn"))
        hardware.addWidget(label("\n".join(f"{name}  ({usb})" for usb, name in ADAPTERS.items() if usb != TESTED_ID)))
        hardware.addWidget(label("Match the USB ID in Device Manager > Properties > Details > Hardware Ids. "
                                 "Revisions vary. These candidates share a driver family. Timing and reconnect are unverified."))
        hardware.addWidget(label("Avoid Archer T2UB Nano (RTL8821CU). It dropped links in testing. "
                                 "WinUSB takes the chosen adapter away from Windows Bluetooth. Use a spare Bluetooth-only adapter."))
        self.stack.addStretch()


class ReportingPage(Page):
    def __init__(self, hub):
        super().__init__("Reporting", "Report a problem or share your USB adapter results.")
        self.hub = hub
        box = self.card("Your report")
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        form.setVerticalSpacing(10)
        self.kind = QComboBox()
        self.kind.addItems(KINDS)
        self.summary = QLineEdit()
        self.summary.setMaxLength(100)
        self.adapter = QLineEdit()
        self.adapter.setMaxLength(100)
        self.adapter.setPlaceholderText("Model, revision and USB ID if known")
        self.details = QPlainTextEdit()
        self.details.setMinimumHeight(100)
        form.addRow("Report type", self.kind)
        form.addRow("Summary", self.summary)
        form.addRow("Adapter", self.adapter)
        form.addRow("Details", self.details)
        box.addLayout(form)
        box.addWidget(label("GitHub issues are public. Leave out names, paths and Bluetooth addresses. "
                            "Review on GitHub sends this text to GitHub and opens a draft in your browser. "
                            "Only you can submit it. No logs are attached."))
        row = QHBoxLayout()
        self.open_button = QPushButton("Review on GitHub")
        self.copy_button = QPushButton("Copy report")
        row.addWidget(self.open_button)
        row.addWidget(self.copy_button)
        row.addStretch()
        box.addLayout(row)
        self.status = label("", "warn")
        box.addWidget(self.status)
        self.blank_issue = QPushButton("Open blank GitHub issue")
        self.blank_issue.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(ISSUES)))
        self.blank_issue.hide()
        box.addWidget(self.blank_issue, alignment=Qt.AlignmentFlag.AlignLeft)
        self.stack.addStretch()
        self.kind.currentIndexChanged.connect(self.update_hint)
        self.open_button.clicked.connect(self.open_draft)
        self.copy_button.clicked.connect(self.copy_report)
        self.update_hint()

    def update_hint(self):
        bug = self.kind.currentIndex() == 0
        self.summary.setPlaceholderText("What went wrong?" if bug else "Optional test summary")
        self.details.setPlaceholderText(
            "Steps, expected result and what happened. Include your Windows version." if bug else
            "Windows version, driver, number of controllers, timing and wake results.")
        self.status.clear()
        self.blank_issue.hide()

    def draft(self):
        kind = self.kind.currentText()
        summary = self.summary.text().strip()
        adapter = self.adapter.text().strip()
        details = self.details.toPlainText().strip()
        if not details or (kind == KINDS[0] and not summary) or (kind != KINDS[0] and not adapter):
            self.status.setText("Add details and " + ("a short summary." if kind == KINDS[0] else "your adapter model."))
            return None
        direct = self.hub.direct
        mode = "Manual"
        if direct is not None:
            source = "full controller" if self.hub.direct_source else "Joy-Con hands"
            mode = f"{direct.target} Direct ({source})"
        body = f"{product_name()} | {mode} | Connection setting: {self.hub.cfg.backend}\n"
        if adapter:
            body += f"Adapter: {adapter}\n"
        return f"[{kind}] {summary or adapter}", body + "\n" + details

    def copy_report(self):
        draft = self.draft()
        if draft:
            QApplication.clipboard().setText("\n\n".join(draft))
            self.status.setText("Copied. Nothing was sent.")

    def open_draft(self):
        draft = self.draft()
        if not draft:
            return
        url = draft_url(*draft)
        if len(url) > 1900:
            self.status.setText("This draft is too long for a link. Copy the report and paste it into a blank issue.")
            self.blank_issue.show()
            return
        self.blank_issue.hide()
        opened = QDesktopServices.openUrl(QUrl.fromEncoded(url.encode("ascii")))
        self.status.setText("Review the draft in your browser before submitting." if opened else
                            "Could not open the browser. Copy the report instead.")
