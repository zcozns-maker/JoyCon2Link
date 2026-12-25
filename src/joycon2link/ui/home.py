"""Controller-first Home and Players views. All input comes from Hub snapshots."""
from __future__ import annotations

from dataclasses import replace
from time import monotonic

from PySide6.QtCore import QEvent, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import (
    QAbstractButton, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

from ..ble.address import canonical_key
from ..output.players import assign_seats, split_layout
from .depth import Model
from .pad_art import _DESIGN, display_state, model_kind
from .summary import battery_text
from .view_model import IDENTITY, view_state


def _slots(hub, rows):
    """Group dual hands and keep output order. A motion slot is not a player."""
    live = [row for row in rows if row.get("connected")]
    hands = [row for row in live if row["model"] in ("left", "right")]
    layout = hub.cfg.player_layout
    left = next((r for r in hands if r["model"] == "left"), None)
    right = next((r for r in hands if r["model"] == "right"), None)
    editable = (hub.direct is None and len(hands) == 2 and left and right
                and all(r.get("mode") != "single" for r in hands))
    joined = left and right and all(r.get("mode") == "dual" for r in (left, right))
    groups = [(left, right)] if joined else []
    groups.extend((row,) for row in live if not joined or row not in (left, right))
    # Direct sessions reserve slots by address. Unassigned connected devices
    # stay visible without inventing a player number.
    if hub.direct is not None:
        reservations = getattr(hub.direct, "slots", None)
        order = reservations.copy() if isinstance(reservations, dict) else {}
        if hub.direct_source:
            order[hub.direct_source] = 0
        elif joined:
            order[left["address"]] = 0
    else:
        combined, targets = hub.gamepad_targets()
        order = {key: n for n, key in enumerate(targets, start=int(combined is not None))}
        if joined:
            order[left["address"]] = 0
        if split_layout(layout):
            seats = assign_seats(layout, left=left and left["address"], right=right and right["address"])
            for seat in seats:
                order[seat.address] = seat.slot
    slots, others = {}, []
    for group in groups:
        address = group[0]["address"]
        index = order.get(address, order.get(canonical_key(address)))
        if index is None or index in slots:
            others.append((None, group))
        else:
            slots[index] = group
    return slots, others, bool(editable)


def _status(group):
    # The controller protocol may provide millivolts only. Never invent a
    # percentage, especially when the two batteries are at different levels.
    states = []
    for row in group:
        level = battery_text(row.get("battery_mv"), row.get("charging_state")).split()[0]
        if row.get("idle_sleeping"):
            level = "sleeping"
        elif row.get("charging_state") == 0x34:
            level = "charging"
        elif row.get("charging_state") == 0x20:
            level = "full"
        elif not row.get("battery_mv"):
            level = ""
        states.append(level)
    if not any(states):
        return "Connected"
    if len(states) == 1 or states[0] == states[1]:
        return states[0].capitalize()
    return f"L {states[0] or '–'}   R {states[1] or '–'}"


def _state(row, frame=None):
    state = display_state({**row, **frame} if frame else row, row["address"], model_kind(row))
    # Noise within the configured deadzone shouldn't repaint every controller
    # on an idle dashboard. Studio retains its full-resolution samples.
    return replace(state,
                   left=replace(state.left, x=0., y=0.) if state.left.in_deadzone else state.left,
                   right=replace(state.right, x=0., y=0.) if state.right.in_deadzone else state.right)


def _draw_pad(painter, box, row, state, solid, light):
    kind = model_kind(row)
    sideways = kind.startswith("joycon") and row.get("mode") == "sideways"
    w, h = _DESIGN.get(kind, _DESIGN["generic"])
    width, height = (h, w) if sideways else (w, h)
    scale = min(box.width() / width, box.height() / height)
    painter.save()
    painter.translate(box.center())
    painter.scale(scale, scale)
    if sideways:
        painter.rotate(-90 if kind.endswith("-l") else 90)
    painter.translate(-w / 2, -h / 2)
    Model(painter, kind, QRectF(0, 0, w, h), state, IDENTITY, solid, (0, 0), light).render()
    painter.restore()


class _Slot(QAbstractButton):
    def __init__(self, page):
        super().__init__(page.board)
        self.page = page
        self.group = ()
        self.states = ()
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(128, 132)
        self.clicked.connect(self._open)

    def _open(self):
        if self.group:
            self.page.studio_requested.emit(self.group[0]["address"])
        else:
            self.page.pair_requested.emit()

    def set_group(self, number, group):
        self.group = group
        self.number = f"P{number + 1}" if number is not None else ""
        if not group:
            name = "Add player" if self.number else "Connect a controller"
        elif len(group) == 2:
            name = "Joy-Con 2" if all(model_kind(r).startswith("joycon2") for r in group) else "Joy-Con pair"
        else:
            name = group[0]["label"]
        self.title = "   ".join(filter(None, (self.number, name)))
        self.status = _status(group) if group else ""
        self.states = tuple(_state(row) for row in group)
        self.solid = self.page.hub.cfg.depth_view
        self.setAccessibleName(f"{self.title}  {self.status}")
        self.setToolTip(self.accessibleName())
        self.update()

    def _empty_art(self, painter, box):
        """Show a muted sample outline until a controller reports in."""
        painter.save()
        glow = QRadialGradient(box.center(), min(box.height(), box.width()) / 2)
        glow.setColorAt(0, QColor("#407974ff"))
        glow.setColorAt(1, QColor("#007974ff"))
        painter.fillRect(box, glow)
        area = box.adjusted(box.width() * .13, box.height() * .1, -box.width() * .13, -box.height() * .1)
        painter.setOpacity(.7)
        _draw_pad(painter, area, {"product": 0x0ce6}, view_state({}), False, self.page.light)
        painter.restore()

    def tick(self):
        if not self.group or self.visibleRegion().isEmpty():
            return
        states = []
        for row in self.group:
            frame = self.page.hub.viewer_frame(row["address"])
            states.append(_state(row, frame))
        if tuple(states) != self.states:
            self.states = tuple(states)
            self.update()

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            rect = QRectF(self.rect()).adjusted(2, 2, -2, -2)
            hot = self.hasFocus() or self.underMouse()
            page = self.page
            pen = QPen(QColor(page.accent if hot else page.edge), 2 if hot else 1)
            if not self.group and not hot:
                pen.setStyle(Qt.DashLine)
            p.setPen(pen)
            p.setBrush(QColor(page.hover if hot else page.card))
            p.drawRoundedRect(rect, 18, 18)
            size = min(26, max(14, int(min(rect.height() / 11, rect.width() / 13))))
            caption = rect.adjusted(8, rect.height() - size * 3.7, -8, -5)
            font = QFont(self.font())
            font.setWeight(QFont.DemiBold)
            font.setPixelSize(size)
            p.setFont(font)
            p.setPen(QColor(page.ink))
            title = p.fontMetrics().elidedText(self.title, Qt.ElideRight, int(caption.width()))
            p.drawText(caption, Qt.AlignHCenter | Qt.AlignTop, title)
            box = rect.adjusted(8, 10, -8, -size * 4)
            if not self.group and not self.number:
                self._empty_art(p, box)
                font.setPixelSize(max(12, int(size * .70)))
                font.setWeight(QFont.Normal)
                p.setFont(font)
                p.setPen(QColor(page.subtle))
                note = "Wake a paired controller or pair a new one."
                if p.fontMetrics().horizontalAdvance(note) <= caption.width():
                    p.drawText(caption.adjusted(0, 0, 0, -size * .8), Qt.AlignHCenter | Qt.AlignBottom, note)
                return
            if not self.group:
                p.setPen(QPen(QColor(page.accent), 4, Qt.SolidLine, Qt.RoundCap))
                length = min(21., box.height() * .25)
                x, y = box.center().x(), box.center().y()
                p.drawLine(int(x - length), int(y), int(x + length), int(y))
                p.drawLine(int(x), int(y - length), int(x), int(y + length))
                return
            for i, row in enumerate(self.group):
                part = QRectF(box)
                if len(self.group) == 2:
                    part.setWidth(box.width() / 2)
                    part.translate(i * part.width(), 0)
                    inset = max(0., (part.width() - part.height() * .48) / 2)
                    part.translate(inset if not i else -inset, 0)
                _draw_pad(p, part, row, self.states[i], self.solid, page.light)
            font.setPixelSize(max(12, size - 3))
            p.setFont(font)
            label = self.status
            battery = label not in ("Connected", "Sleeping")
            icon = 26 if battery else 13
            label = p.fontMetrics().elidedText(label, Qt.ElideRight, int(caption.width()) - icon)
            x = caption.center().x() - (p.fontMetrics().horizontalAdvance(label) + icon) / 2
            y = caption.top() + size * 2.4
            p.setPen(QColor(page.subtle))
            p.drawText(QRectF(x + icon, y - size, caption.width(), size * 2), Qt.AlignVCenter, label)
            p.setPen(QPen(QColor(page.accent), 2))
            if battery:
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(QRectF(x, y - 5, 16, 10), 2, 2)
                p.drawLine(int(x + 19), int(y - 2), int(x + 19), int(y + 2))
                fill = {"Full": 12, "High": 11, "Good": 9, "Ok": 6, "Low": 4, "Critical": 2}.get(self.status)
                if fill:
                    p.fillRect(QRectF(x + 2, y - 3, fill, 6), QColor(page.accent))
            else:
                p.setBrush(QColor(page.accent))
                p.drawEllipse(QRectF(x, y - 3, 6, 6))

_ICONS = {
    "players": "M2 7L12 2l10 5-10 5z M2 12l10 5 10-5 M2 17l10 5 10-5",
    "pair": "M9 9L14 4Q20 -1 22 7Q22 9 20 11L16 15 M15 15L10 20Q4 25 2 17Q2 15 4 13L8 9 M8 16L16 8",
    "help": "M2 12a10 10 0 1 0 20 0a10 10 0 1 0 -20 0 M9 9a3 3 0 1 1 4 3Q12 12 12 14 M12 17v.2",
    "test": "M2 13H6L10 3 14 21 18 13H22",
    "sun": "M8 12a4 4 0 1 0 8 0a4 4 0 1 0 -8 0 M12 2v2 M12 20v2 M2 12h2 M20 12h2 M5 5l1 1 M18 18l1 1 M5 19l1 -1 M18 6l1 -1",
    "moon": "M20 15A9 9 0 1 1 9 3Q7 16 20 15Z",
    "gear": "M9 12a3 3 0 1 0 6 0a3 3 0 1 0 -6 0 M10 2h4l1 3 2 1 3-1 2 4-2 2v2l2 2-2 4-3-1-2 1-1 3h-4l-1-3-2-1-3 1-2-4 2-2v-2l-2-2 2-4 3 1 2-1z",
}


def _icon(shape, color):
    from PySide6.QtSvg import QSvgRenderer
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
           f'<path d="{_ICONS[shape]}" fill="none" stroke="{color}" stroke-width="1.9" '
           'stroke-linejoin="round" stroke-linecap="round"/></svg>')
    pixmap = QPixmap(72, 72)
    pixmap.fill(Qt.transparent)
    with QPainter(pixmap) as painter:
        QSvgRenderer(svg.encode()).render(painter)
    return QIcon(pixmap)


class BasicHome(QWidget):
    """Home and Players share one live grid so only one viewer consumes input."""

    pair_requested = Signal()
    studio_requested = Signal(str)
    inputs_requested = Signal()
    details_requested = Signal()
    help_requested = Signal()
    theme_requested = Signal()

    def __init__(self, owner):
        super().__init__(owner)
        self.hub = owner.hub
        self.players = False
        self.light = False
        self._key = None
        self._columns = 0
        self._compact = None
        self._next_frame = 0.
        self.cards = []
        self.setObjectName("basicHome")
        self.setAttribute(Qt.WA_StyledBackground)
        self.root = QVBoxLayout(self)
        self.nav = QHBoxLayout()
        self.root.addLayout(self.nav)
        self.brand = QLabel("UCL")
        self.brand.setObjectName("brand")
        self.logo = QLabel()
        self.logo.setPixmap(owner.windowIcon().pixmap(56, 56))
        self.logo.setScaledContents(True)
        self.nav.addWidget(self.logo)
        self.nav.addWidget(self.brand)
        self.nav.addSpacing(12)
        self.home = self._action(self.nav, "Home", self.show_home, "nav")
        self.devices = self._action(self.nav, "Devices", lambda: self.studio_requested.emit(""), "nav")
        for tab in (self.home, self.devices):
            tab.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Preferred)
            tab.setMinimumWidth(72)
        self.nav.addStretch()
        self.theme = self._action(self.nav, "", self.theme_requested.emit, "nav")
        self.settings = self._action(self.nav, "", self.details_requested.emit, "nav")
        self.settings.setAccessibleName("Advanced controls and settings")
        self.settings.setToolTip(self.settings.accessibleName())
        self.notice = QPushButton()
        self.notice.clicked.connect(self.details_requested.emit)
        self.notice.setObjectName("notice")
        self.notice.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.root.addWidget(self.notice)

        self.body = QHBoxLayout()
        self.root.addLayout(self.body, 1)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.board = QWidget()
        self.grid = QGridLayout(self.board)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.scroll.setWidget(self.board)
        self.body.addWidget(self.scroll, 1)
        self.panel = QWidget()
        # Let a running window shrink before recalculating the action heights.
        self.panel.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Ignored)
        self.actions = QVBoxLayout(self.panel)
        self.actions.setContentsMargins(0, 0, 0, 0)
        self.body.addWidget(self.panel)
        self.actions.addStretch()
        self.order = self._action(self.actions, " Players", self.show_players, "primaryHome")
        self.pair = self._action(self.actions, " Pair controller", self.pair_requested.emit)
        self.test = self._action(self.actions, " Test inputs", self.inputs_requested.emit)
        self.help = self._action(self.actions, " Troubleshoot", self.help_requested.emit)
        self.actions.addStretch()
        self.footer = QWidget()
        self.footer.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        commands = QHBoxLayout(self.footer)
        commands.setContentsMargins(0, 0, 0, 0)
        self.back = self._action(commands, "Back", self.show_home)
        self.join = self._action(commands, "Split Joy-Con", self._toggle_join, "primaryHome")
        self.swap = self._action(commands, "Swap players", self._swap)
        self.inspect = self._action(commands, "Test inputs", self.inputs_requested.emit)
        self.root.addWidget(self.footer)
        self.footer.hide()
        self._resize_layout()
        self.refresh(self.hub.snapshot())

    def _action(self, layout, text, callback, name="homeAction"):
        button = QPushButton(text)
        button.setObjectName(name)
        button.setCursor(Qt.PointingHandCursor)
        button.clicked.connect(callback)
        button.installEventFilter(self)
        layout.addWidget(button)
        return button

    def set_light(self, light):
        self.light = light
        self.ink, self.subtle, self.accent, self.card, self.edge, self.hover, bg = (
            ("#241343", "#443067", "#0077c7", "#e9e5ff", "#c6bbef", "#dad2ff", "#f7f6ff") if light else
            ("#f9f7ff", "#c9c4fb", "#5cd7ff", "#261638", "#513864", "#392352", "#160924")
        )
        compact = self._compact
        self.setStyleSheet(f"""
            QWidget#basicHome {{ background: {bg}; }}
            #basicHome QWidget {{ background: transparent; color: {self.ink}; }}
            #basicHome QLabel#brand {{ font-size: {23 if compact else 31}px; font-weight: 800; }}
            #basicHome QPushButton {{
                font-size: {15 if compact else 19}px; font-weight: 600;
                border: 2px solid {self.edge}; border-radius: 13px;
                background: {self.card}; padding: 4px 8px;
            }}
            #basicHome QPushButton#notice {{ font-size: 14px; }}
            #basicHome QPushButton#nav {{
                border: 2px solid transparent; border-radius: 8px; background: transparent;
            }}
            #basicHome QPushButton#nav:checked {{ border-bottom: 3px solid {self.accent}; }}
            #basicHome QPushButton:hover, #basicHome QPushButton#nav:hover {{ background: {self.hover}; }}
            #basicHome QPushButton#primaryHome {{ background: #6735c8; color: white; border-color: #5bcfff; }}
            #basicHome QPushButton#primaryHome:hover {{ background: #7843db; }}
            #basicHome QPushButton:focus, #basicHome QPushButton#nav:focus {{ border-color: {self.accent}; }}
            #basicHome QPushButton:pressed {{ background: #5332aa; color: white; }}
            #basicHome QScrollBar:vertical {{ width: 9px; }}
            #basicHome QScrollBar::handle:vertical {{ background: {self.edge}; border-radius: 4px; min-height: 20px; }}
        """)
        self.theme.setAccessibleName("Use dark theme" if light else "Use light theme")
        self.theme.setToolTip(self.theme.accessibleName())
        for button, shape in ((self.theme, "moon" if light else "sun"), (self.settings, "gear"),
                              (self.order, "players"), (self.pair, "pair"), (self.test, "test"),
                              (self.help, "help")):
            button.setIcon(_icon(shape, "#ffffff" if button is self.order else self.ink))
            button.setIconSize(QSize(20, 20) if compact else QSize(26, 26))
        for card in self.cards:
            card.update()

    def show_players(self):
        self._switch(True)

    def show_home(self):
        self._switch(False)

    def _switch(self, players):
        self.players = players
        self.panel.setVisible(not players)
        self.footer.setVisible(players)
        self.refresh(self.hub.snapshot())
        (self.back if players else self.order).setFocus()

    def _toggle_join(self):
        self._apply("dual" if split_layout(self.hub.cfg.player_layout) else "l_p1")

    def _swap(self):
        self._apply("l_p1" if self.hub.cfg.player_layout == "r_p1" else "r_p1")

    def _apply(self, layout):
        # Only change a pair that is still connected in manual mode.
        if _slots(self.hub, self.hub.snapshot().controllers)[2]:
            self.hub.set_player_layout(layout)
        self.refresh(self.hub.snapshot())

    def refresh(self, snap):
        slots, others, editable = _slots(self.hub, snap.controllers)
        groups = [(n, slots.get(n, ())) for n in sorted(set(slots) | (set(range(4)) if self.players else set()))]
        groups.extend(others)
        if not groups:
            groups = [(None, ())]
        split = split_layout(self.hub.cfg.player_layout)
        key = (self.players, self.hub.cfg.depth_view, split, editable, snap.notice,
               tuple((n, tuple((r["address"], r["label"], r["mode"], model_kind(r)) for r in group),
                      _status(group) if group else "") for n, group in groups))
        if self._key == key:
            return
        self._key = key
        self.home.setCheckable(True)
        self.home.setChecked(not self.players)
        self.order.setText(" Change order" if editable else " Players")
        self.help.setVisible(not slots and not others)
        self.test.setVisible(bool(slots or others))
        self.join.setVisible(editable)
        self.join.setText("Join Joy-Con" if split else "Split Joy-Con")
        self.swap.setVisible(editable and split)
        self.notice.setVisible(bool(snap.notice))
        self.notice.setToolTip(snap.notice or "")
        self._fit_notice()
        while len(self.cards) > len(groups):
            old = self.cards.pop()
            self.grid.removeWidget(old)
            old.hide()
            old.deleteLater()
        for index, (number, group) in enumerate(groups):
            if index == len(self.cards):
                card = _Slot(self)
                card.installEventFilter(self)
                self.cards.append(card)
            self.cards[index].set_group(number, group)
        self._flow(force=True)

    def frame_tick(self):
        # Hub retains rising edges for 150ms. Only limit dashboard paints,
        # leaving controller sampling, game output and Studio untouched.
        now = monotonic()
        if not self.isVisible() or now < self._next_frame:
            return
        self._next_frame = now + 1 / 30
        for card in self.cards:
            card.tick()

    def _fit_notice(self):
        text = self.notice.toolTip().replace("\n", " ")
        self.notice.setText(self.notice.fontMetrics().elidedText(text, Qt.ElideRight, max(1, self.width() - 96)))

    def _flow(self, force=False):
        count = len(self.cards)
        if not count:
            return
        width = self.width() - self.root.contentsMargins().left() * 2 - 12
        if not self.players:
            width -= self.panel.width() + self.body.spacing()
        columns = min(count, max(1, width // 150), 4 if self.players else (2 if count == 4 else 3))
        if not force and self._columns == columns:
            return
        self._columns = columns
        for i, card in enumerate(self.cards):
            self.grid.addWidget(card, i // columns, i % columns)
            card.show()

    def _resize_layout(self):
        compact = self.width() < 890 or self.height() < 480
        if compact != self._compact:
            self._compact = compact
            self.set_light(self.light)
        margin = 12 if compact else 25
        self.root.setContentsMargins(margin, margin, margin, margin)
        self.root.setSpacing(margin)
        self.grid.setSpacing(8 if compact else 14)
        self.body.setSpacing(margin)
        self.actions.setSpacing(margin)
        mark = 38 if compact else 50
        self.logo.setFixedSize(mark, mark)
        self.theme.setFixedSize(mark, mark)
        self.settings.setFixedSize(mark, mark)
        self.panel.setFixedWidth(max(186 if compact else 238, self.width() * 28 // 100))
        for button in (self.order, self.pair, self.test, self.help):
            button.setFixedHeight(max(48, min(92, self.height() // 8)))
        for button in (self.back, self.join, self.swap, self.inspect):
            button.setMinimumHeight(42 if compact else 56)
        self._fit_notice()
        self._flow()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._resize_layout()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.KeyPress:
            key = event.key()
            if self.players and key == Qt.Key_Escape:
                self.show_home()
                return True
            if key in (Qt.Key_Return, Qt.Key_Enter):
                obj.click()
                return True
            if key in (Qt.Key_Right, Qt.Key_Left, Qt.Key_Down, Qt.Key_Up):
                self.focusNextPrevChild(key in (Qt.Key_Right, Qt.Key_Down))
                return True
        if event.type() == QEvent.FocusIn and isinstance(obj, _Slot):
            self.scroll.ensureWidgetVisible(obj)
        return super().eventFilter(obj, event)
