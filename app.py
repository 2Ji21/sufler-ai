import argparse
from collections import deque
from ctypes import byref, c_uint, sizeof, windll
from datetime import datetime
from math import sin
from pathlib import Path
from queue import Empty, Queue
import sys
from threading import Thread

ROOT = Path(__file__).resolve().parent
if (ROOT / ".qt").is_dir():
    sys.path.insert(0, str(ROOT / ".qt"))

from PySide6.QtCore import QByteArray, QEvent, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QComboBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QLineEdit, QMainWindow, QPushButton, QScrollArea, QSizePolicy,
    QSplitter, QStackedWidget, QVBoxLayout, QWidget,
)

from listen import Ear
from scenarios import FACTS, REPLIES, RULES, STAGES, TARIFFS
from session import Session
from audio import VoiceQueue, demo_sink, play_default
from audio_cable import play_to_cable
from demo_controller import DemoCall
from dialogue import EXAMPLES
from lmstudio import LMStudio
from test_results import TestResults


def frame(name, layout_type=QVBoxLayout, margins=(0, 0, 0, 0), gap=0):
    widget = QFrame()
    widget.setObjectName(name)
    layout = layout_type(widget)
    layout.setContentsMargins(*margins)
    layout.setSpacing(gap)
    return widget, layout


def label(text="", name="", wrap=False):
    widget = QLabel(text)
    widget.setObjectName(name)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setWordWrap(wrap)
    if wrap:
        widget.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    return widget


def button(text, action, name="secondary"):
    widget = QPushButton(text)
    widget.setObjectName(name)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    widget.clicked.connect(action)
    return widget


ICON_PATHS = {
    "chat": '<path d="M21 11.5a8.5 8.5 0 0 1-8.5 8.5H4l1.5-4A8.5 8.5 0 1 1 21 11.5Z"/>',
    "script": '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M8 8h8m-8 4h8m-8 4h5"/>',
    "book": '<path d="M12 5C9 3 6 3 3 4v15c3-1 6-1 9 1 3-2 6-2 9-1V4c-3-1-6-1-9 1v15"/>',
    "settings": '<path d="m10 3-.8 2.4-2 .9-2.4-.8-2 3.5 1.8 1.7v2.6L2.8 15l2 3.5 2.4-.8 2 .9.8 2.4h4l.8-2.4 2-.9 2.4.8 2-3.5-1.8-1.7v-2.6L21.2 9l-2-3.5-2.4.8-2-.9L14 3Z"/><circle cx="12" cy="12" r="3"/>',
    "mic": '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 10v1a7 7 0 0 0 14 0v-1m-7 8v3m-3 0h6"/>',
    "copy": '<rect x="8" y="4" width="12" height="13" rx="2"/><path d="M16 20H6a2 2 0 0 1-2-2V8"/>',
    "user": '<circle cx="12" cy="7" r="4"/><path d="M4 20v-1a8 7 0 0 1 16 0v1Z"/>',
    "layers": '<path d="m12 3 9 5-9 5-9-5zm-9 9 9 5 9-5m-18 4 9 5 9-5"/>',
    "done": '<circle cx="12" cy="12" r="10" fill="#66e576" stroke="none"/><path d="m7.5 12 3 3 6-6" stroke="#102039"/>',
    "active": '<circle cx="12" cy="12" r="9" fill="#0964ff" stroke="#e9f2ff"/>',
    "pending": '<circle cx="12" cy="12" r="9"/>',
}


def icon(name, color, size=22):
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
           f'stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
           f'{ICON_PATHS[name]}</svg>')
    picture = QPixmap(size * 2, size * 2)
    picture.fill(Qt.GlobalColor.transparent)
    picture.setDevicePixelRatio(2)
    painter = QPainter(picture)
    QSvgRenderer(QByteArray(svg.encode())).render(painter, QRectF(0, 0, size, size))
    painter.end()
    return picture


def set_icon(widget, name, color, size=22):
    widget.setIcon(QIcon(icon(name, color, size)))
    widget.setIconSize(QSize(size, size))


def scroll(content):
    widget = QScrollArea()
    widget.setWidgetResizable(True)
    widget.setFrameShape(QFrame.Shape.NoFrame)
    widget.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    widget.setWidget(content)
    return widget


class Waveform(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(53)
        self.samples = deque([0.0] * 54, maxlen=54)
        self.phase = 0

    def sample(self, level, demo=False):
        self.phase += 1
        if demo:
            level = (0.27 + 0.64 * abs(sin(self.phase * .11))) * abs(sin(self.phase * 1.41))
        self.samples.append(min(1.0, level))
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        spacing = self.width() / len(self.samples)
        middle = self.height() / 2
        for index, value in enumerate(self.samples):
            color = QColor("#0963ff")
            color.setAlpha(70 + int(185 * min(1.0, value * 2)))
            painter.setPen(QPen(color, min(4.0, spacing * .55), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            half = 1.3 + value * (middle - 4)
            x = (index + .5) * spacing
            painter.drawLine(QRectF(x, middle - half, 0, half * 2).topLeft(),
                             QRectF(x, middle - half, 0, half * 2).bottomLeft())


class AlternativeCard(QFrame):
    def __init__(self, action):
        super().__init__()
        self.action = action
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.action()
        super().mouseReleaseEvent(event)


class Sufler(QMainWindow):
    def __init__(self, model, results=None, voice_factory=VoiceQueue, demo_output=demo_sink, lm=None):
        super().__init__()
        self.model, self.ear, self.events = model, None, Queue()
        self.session = Session()
        self.work_mode = "manual"
        self.voice = voice_factory(self.events)
        self.voice_token = 0
        self.lm = lm or LMStudio()
        self.draft_token = 0
        self.draft_busy = False
        self.results = results or TestResults(ROOT / "demo-results.sqlite3")
        self.demo_call = None
        self.demo_output = demo_output
        self.call_label = "Линия свободна"
        self.mode = "idle"
        self.setWindowTitle("Суфлёр AI — помощник оператора")
        self.resize(1440, 900)
        self.setMinimumSize(840, 620)
        self.build()
        self.demo_timer = QTimer(self, interval=400, singleShot=True)
        self.demo_timer.timeout.connect(self.advance_demo)
        self.poll_timer = QTimer(self, interval=55)
        self.poll_timer.timeout.connect(self.pump)
        self.poll_timer.start()
        self.refresh()
        self.update_controls()
        QApplication.instance().installEventFilter(self)

    def build(self):
        root, outer = frame("root")
        self.setCentralWidget(root)
        body, columns = frame("body", QHBoxLayout)
        outer.addWidget(body, 1)

        sidebar, left = frame("sidebar", margins=(16, 34, 14, 14), gap=7)
        sidebar.setMinimumWidth(176)
        sidebar.setMaximumWidth(360)
        columns.addWidget(sidebar)
        self.nav = []
        for i, (caption, glyph) in enumerate((("Диалог", "chat"), ("Сценарии", "script"),
                                              ("База знаний", "book"), ("Настройки", "settings"))):
            item = button("  " + caption, lambda checked=False, index=i: self.open_page(index), "nav")
            set_icon(item, glyph, "#f5f8ff")
            item.setCheckable(True)
            self.nav.append(item)
            left.addWidget(item)
        left.addSpacing(15)
        rule = QFrame()
        rule.setObjectName("rule")
        rule.setFixedHeight(1)
        left.addWidget(rule)
        left.addSpacing(9)
        left.addWidget(label("Этапы разговора", "sidebarHeading"))
        left.addSpacing(8)
        self.stage_buttons = []
        for i, caption in enumerate(("Приветствие", "Уточнение запроса", "Предложение", "Возражения", "Завершение")):
            item = button("  " + caption, lambda checked=False, index=i: self.ui_stage(index), "stage")
            item.setCheckable(True)
            self.stage_buttons.append((item, caption))
            left.addWidget(item)
        left.addStretch()
        self.new_button = button("＋  Новый звонок", self.new_call, "nav")
        left.addWidget(self.new_button)
        self.sidebar = sidebar

        work, work_layout = frame("work", margins=(13, 11, 10, 10), gap=13)
        columns.addWidget(work, 1)
        top, top_layout = frame("top", QHBoxLayout, (6, 0, 10, 0), 12)
        top.setMinimumHeight(51)
        top_layout.addWidget(label("Рабочее место оператора", "title"), 1)
        self.model_status = label(name="modelStatus")
        top_layout.addWidget(self.model_status)
        self.mic_button = button("", self.toggle_listen, "mic")
        set_icon(self.mic_button, "mic", "#102039", 25)
        top_layout.addWidget(self.mic_button)
        work_layout.addWidget(top)
        self.mode_bar, mode_grid = frame("modeBar", QGridLayout, (6, 4, 6, 4), 4)
        mode_choices, mode_row = frame("modeChoices", QHBoxLayout, gap=4)
        mode_grid.addWidget(mode_choices, 0, 0)
        mode_grid.setColumnStretch(1, 1)
        self.modes = QButtonGroup(self)
        for key, title in (("manual", "Ручной"), ("smart", "Интеллектуальный"), ("auto", "Автономное демо")):
            control = button(title, lambda checked=False, mode=key: self.switch_mode(mode), "modeChoice")
            control.setCheckable(True)
            control.setProperty("modeKey", key)
            self.modes.addButton(control)
            mode_row.addWidget(control)
            control.setChecked(key == self.work_mode)
        self.phone_row, phone_layout = frame("phoneRow", QHBoxLayout, gap=8)
        self.phone_label = label(name="phoneState", wrap=True)
        self.phone_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        phone_layout.addWidget(self.phone_label, 1)
        self.example_picker = QComboBox()
        self.example_picker.addItems(EXAMPLES)
        phone_layout.addWidget(self.example_picker)
        self.mode_grid = mode_grid
        self.compact_mode_bar = None
        work_layout.addWidget(self.mode_bar)
        self.pages = QStackedWidget()
        work_layout.addWidget(self.pages, 1)

        self.dialog = QSplitter(Qt.Orientation.Horizontal)
        self.dialog.setChildrenCollapsible(False)
        self.dialog.setHandleWidth(10)
        self.dialog.addWidget(self.customer_panel())
        self.dialog.addWidget(self.replies_panel())
        self.dialog.setStretchFactor(0, 46)
        self.dialog.setStretchFactor(1, 54)
        self.pages.addWidget(self.dialog)
        self.pages.addWidget(self.scenario_page())
        self.pages.addWidget(self.knowledge_page())
        self.pages.addWidget(self.settings_page())
        self.open_page(0)

        footer, footer_layout = frame("footer", QHBoxLayout, (20, 0, 18, 0), 16)
        footer.setMinimumHeight(41)
        footer_layout.addWidget(label("●  Whisper · локально", "footerEngine"))
        divider = QFrame(objectName="footerDivider")
        divider.setFixedSize(1, 25)
        footer_layout.addWidget(divider)
        self.mode_label = label()
        footer_layout.addWidget(self.mode_label)
        self.status = label("Введите реплику или включите прослушивание.", "footerStatus", True)
        footer_layout.addWidget(self.status, 1)
        self.demo_button = button("Тестовый звонок", self.demo, "small")
        footer_layout.addWidget(self.demo_button)
        outer.addWidget(footer)

    def panel(self, caption):
        panel, layout = frame("panel")
        header, header_layout = frame("panelHeader", QHBoxLayout, (15, 0, 14, 0), 6)
        header.setMinimumHeight(53)
        header_layout.addWidget(label(caption, "panelTitle", True), 1)
        layout.addWidget(header)
        return panel, layout, header_layout

    def customer_panel(self):
        panel, layout, header = self.panel("Речь клиента")
        panel.setMinimumWidth(302)
        self.recognition = label(name="recognition")
        header.addWidget(self.recognition, alignment=Qt.AlignmentFlag.AlignVCenter)
        self.transcript, self.transcript_layout = frame("transcript", margins=(15, 13, 15, 12), gap=18)
        self.transcript_layout.addStretch()
        self.transcript_scroll = scroll(self.transcript)
        transcript_bar = self.transcript_scroll.verticalScrollBar()
        transcript_bar.rangeChanged.connect(lambda low, high: transcript_bar.setValue(high))
        layout.addWidget(self.transcript_scroll, 1)

        lower, lower_layout = frame("customerControls", margins=(15, 2, 13, 11), gap=9)
        entry, entry_layout = frame("entry", QHBoxLayout, gap=8)
        self.heard = QLineEdit(placeholderText="Введите реплику клиента")
        self.heard.returnPressed.connect(self.submit)
        entry_layout.addWidget(self.heard, 1)
        entry_layout.addWidget(button("Ок", self.submit, "small"))
        self.entry_row = entry
        lower_layout.addWidget(entry)

        audio, audio_layout = frame("audio", margins=(15, 6, 15, 10), gap=5)
        signal, signal_layout = frame("signal", QHBoxLayout, gap=10)
        signal_icon = label(name="signalIcon")
        signal_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        signal_icon.setPixmap(icon("mic", "#102039", 24))
        signal_layout.addWidget(signal_icon, alignment=Qt.AlignmentFlag.AlignVCenter)
        self.waveform = Waveform()
        signal_layout.addWidget(self.waveform, 1)
        audio_layout.addWidget(signal)
        controls, controls_layout = frame("controls", QHBoxLayout, gap=13)
        self.pause_button = button("Ⅱ   Пауза", self.pause)
        self.listen_button = button("▶   Слушать звонок", self.toggle_listen, "primary")
        controls_layout.addWidget(self.pause_button, 1)
        controls_layout.addWidget(self.listen_button, 1)
        audio_layout.addWidget(controls)
        lower_layout.addWidget(audio)
        layout.addWidget(lower)
        return panel

    def replies_panel(self):
        panel, layout, _ = self.panel("Подсказки оператору")
        panel.setMinimumWidth(320)
        contents, stack = frame("repliesBody", margins=(15, 13, 14, 12), gap=12)
        self.answer_card, answer = frame("answer", margins=(17, 12, 16, 11), gap=9)
        badge = label("✧  Рекомендуемый ответ", "answerBadge")
        answer.addWidget(badge, alignment=Qt.AlignmentFlag.AlignLeft)
        self.answer_text = label(name="answerText", wrap=True)
        self.answer_text.setMinimumHeight(95)
        self.answer_text.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.answer_text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        answer.addWidget(self.answer_text)
        answer_bottom, bottom = frame("answerBottom", QHBoxLayout, gap=8)
        self.price = label(name="price", wrap=True)
        bottom.addWidget(self.price, 1)
        self.speak_button = button("Озвучить", self.speak_answer, "small")
        bottom.addWidget(self.speak_button)
        copy = button(" Копировать", self.copy_answer, "copy")
        set_icon(copy, "copy", "#073e9d", 17)
        bottom.addWidget(copy)
        answer.addWidget(answer_bottom)
        stack.addWidget(self.answer_card)
        self.draft_card, drafts = frame("alternative", margins=(13, 9, 13, 9), gap=5)
        drafts.addWidget(label("Черновик LM Studio", "altTitle"))
        self.draft_text = label("Введите реплику клиента, чтобы подготовить черновик.", "altText", True)
        drafts.addWidget(self.draft_text)
        self.draft_speak = button("Озвучить черновик", lambda: self.speak_answer(self.draft_text.text()), "small")
        self.draft_speak.setEnabled(False)
        drafts.addWidget(self.draft_speak, alignment=Qt.AlignmentFlag.AlignLeft)
        stack.addWidget(self.draft_card)
        self.alternative_heading = label("Другие варианты", "sectionTitle")
        stack.addWidget(self.alternative_heading)
        self.alternatives = []
        self.alternative_cards = []
        for glyph in ("user", "layers"):
            index = len(self.alternatives)
            alternative = AlternativeCard(lambda item=index: self.choose_alternative(item))
            alternative.setObjectName("alternative")
            row = QHBoxLayout(alternative)
            row.setContentsMargins(12, 9, 11, 9)
            row.setSpacing(12)
            alternative.setMinimumHeight(78)
            symbol = label(name="altIcon")
            symbol.setPixmap(icon(glyph, "#075dfa"))
            row.addWidget(symbol, alignment=Qt.AlignmentFlag.AlignVCenter)
            info, info_layout = frame("alternativeInfo", gap=3)
            alt_title = label(name="altTitle", wrap=True)
            alt_text = label(name="altText", wrap=True)
            info_layout.addWidget(alt_title)
            info_layout.addWidget(alt_text)
            row.addWidget(info, 1)
            action = button("›", lambda checked=False, item=index: self.choose_alternative(item), "chevron")
            row.addWidget(action)
            stack.addWidget(alternative)
            self.alternative_cards.append(alternative)
            self.alternatives.append((alt_title, alt_text, action))
        stack.addStretch()
        layout.addWidget(scroll(contents), 1)
        current, current_layout = frame("current", margins=(16, 13, 12, 16), gap=14)
        current_layout.addWidget(label("Текущий сценарий", "sectionTitle"))
        self.scenario_tag = label(name="scenarioTag", wrap=True)
        self.scenario_tag.setMinimumWidth(75)
        nav, nav_layout = frame("scenarioNav", QGridLayout, gap=8)
        nav_layout.addWidget(self.scenario_tag, 0, 0)
        self.back_button = button("К этапу", self.return_to_stage, "small")
        nav_layout.addWidget(self.back_button, 1, 0, alignment=Qt.AlignmentFlag.AlignLeft)
        self.prev_button = button("←  Назад", self.prev)
        self.next_button = button("Далее  →", self.next, "primary")
        nav_layout.addWidget(self.prev_button, 0, 1)
        nav_layout.addWidget(self.next_button, 0, 2)
        nav_layout.setColumnStretch(0, 1)
        current_layout.addWidget(nav)
        layout.addWidget(current)
        return panel

    def scenario_page(self):
        panel, layout, _ = self.panel("Сценарии разговора")
        content, rows = frame("pageContent", margins=(18, 16, 18, 16), gap=9)
        rows.addWidget(label("Этапы", "sectionTitle"))
        for index, (_, title, _) in enumerate(STAGES):
            rows.addWidget(button(title, lambda checked=False, stage=index: self.goto(stage), "listButton"))
        rows.addWidget(label("Условия и подключение", "sectionTitle"))
        for index, (key, reply) in enumerate(REPLIES.items()):
            if index == 9:
                rows.addWidget(label("Возражения и вопросы", "sectionTitle"))
            rows.addWidget(button(reply["title"], lambda checked=False, item=key: self.open_reply(item), "listButton"))
        layout.addWidget(scroll(content), 1)
        return panel

    def knowledge_page(self):
        panel, layout, _ = self.panel("База знаний")
        content, rows = frame("pageContent", margins=(18, 16, 18, 16), gap=10)
        for title, lines in (("Шпаргалка", FACTS), ("Правила", RULES)):
            rows.addWidget(button(title, lambda checked=False, name=title, items=lines: self.open_reference(name, items), "listButton"))
            for line in lines:
                rows.addWidget(label("•  " + self.session.format_text(line), "knowledgeText", True))
        rows.addStretch()
        layout.addWidget(scroll(content), 1)
        return panel

    def settings_page(self):
        panel, layout, _ = self.panel("Настройки")
        content, settings = frame("pageContent", QGridLayout, (18, 16, 18, 16), 12)
        self.name_input = QLineEdit(self.session.name)
        self.name_input.textChanged.connect(self.change_name)
        self.tariffs = QComboBox()
        for key, tariff in TARIFFS.items():
            self.tariffs.addItem(tariff["title"], key)
        self.tariffs.currentIndexChanged.connect(self.change_tariff)
        self.model_path = QLineEdit(str(self.model))
        self.model_path.editingFinished.connect(self.change_model)
        self.topmost = QCheckBox("Поверх других окон")
        self.topmost.setChecked(True)
        self.topmost.toggled.connect(self.change_topmost)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        for index, (text, control) in enumerate((("Имя в скрипте", self.name_input), ("Тариф", self.tariffs),
                                                  ("Локальная модель Whisper", self.model_path))):
            settings.addWidget(label(text), index, 0)
            settings.addWidget(control, index, 1)
        settings.addWidget(button("Выбрать папку", self.browse_model), 2, 2)
        settings.addWidget(self.topmost, 3, 1)
        self.audio_target = QComboBox()
        self.audio_target.addItems(["Системный выход", "VB-CABLE · CABLE Input"])
        settings.addWidget(label("Вывод голосовых ответов"), 4, 0)
        settings.addWidget(self.audio_target, 4, 1)
        settings.setColumnStretch(1, 1)
        settings.setRowStretch(5, 1)
        layout.addWidget(scroll(content), 1)
        return panel

    def switch_mode(self, mode):
        if mode == self.work_mode:
            return
        if self.ear or self.demo_call:
            for control in self.modes.buttons():
                control.setChecked(control.property("modeKey") == self.work_mode)
            self.set_status("Остановите текущий сеанс перед сменой режима.")
            return
        self.work_mode = mode
        for control in self.modes.buttons():
            control.setChecked(control.property("modeKey") == mode)
        self.new_call()

    def speak_answer(self, text=None):
        if self.work_mode == "auto":
            return
        if self.speak_button.text() == "Стоп":
            self.stop_voice()
            self.set_status("Озвучивание остановлено.")
            return
        if self.ear and self.mode == "listening":
            self.pause()
        self.say(text if isinstance(text, str) else self.answer_text.text(),
                 play_to_cable if self.audio_target.currentIndex() else play_default)

    def say(self, text, output):
        self.voice_token += 1
        self.speak_button.setText("Стоп")
        self.voice.submit(self.voice_token, text, output)

    def stop_voice(self):
        self.voice_token += 1
        self.voice.cancel()
        self.speak_button.setText("Озвучить")

    def request_draft(self, words, suggestion):
        self.draft_token += 1
        token = self.draft_token
        self.draft_busy = True
        self.draft_speak.setEnabled(False)
        self.draft_text.setText("Готовлю черновик…")

        def worker():
            try:
                message = self.lm.draft(words, suggestion)
                ok = True
            except Exception:
                message = "Черновик недоступен. Используйте сценарную подсказку."
                ok = False
            self.events.put(("draft", (token, message, ok)))

        Thread(target=worker, daemon=True).start()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.sidebar.setFixedWidth(max(204, min(360, round(self.width() * .196))))
        compact = self.width() < 1080
        if compact != self.compact_mode_bar:
            self.compact_mode_bar = compact
            self.mode_grid.removeWidget(self.phone_row)
            if compact:
                self.mode_grid.addWidget(self.phone_row, 1, 0, 1, 2)
            else:
                self.mode_grid.addWidget(self.phone_row, 0, 1)
        self.sidebar.setProperty("compact", self.width() < 1080)
        for control in self.sidebar.findChildren(QPushButton):
            control.style().unpolish(control)
            control.style().polish(control)
        for item, caption in self.stage_buttons:
            short = "Уточнение" if caption == "Уточнение запроса" and self.width() < 1080 else caption
            item.setText("  " + short)
            item.setToolTip(caption)
        if event.oldSize().width() < 0:
            self.dialog.setSizes([515, 600])

    def showEvent(self, event):
        super().showEvent(event)
        hwnd = int(self.winId())
        caption, foreground = c_uint(0x321B10), c_uint(0xFFF8F5)
        windll.dwmapi.DwmSetWindowAttribute(hwnd, 35, byref(caption), sizeof(caption))
        windll.dwmapi.DwmSetWindowAttribute(hwnd, 36, byref(foreground), sizeof(foreground))

    def open_page(self, index):
        self.pages.setCurrentIndex(index)
        for i, nav in enumerate(self.nav):
            nav.setChecked(i == index)

    def ui_stage(self, index):
        if index == 3:
            self.open_page(1)
            return
        self.goto((0, 1, 2, None, 3)[index])

    def goto(self, stage):
        self.session.goto(stage)
        self.open_page(0)
        self.refresh()

    def open_reference(self, title, lines):
        self.session.reference = title, lines
        self.open_page(0)
        self.refresh()

    def open_reply(self, key):
        message = self.session.open_reply(key)
        if message:
            self.set_status(message)
        self.open_page(0)
        self.refresh()

    def return_to_stage(self):
        self.session.back()
        self.refresh()

    def next(self):
        self.session.next()
        self.refresh()

    def prev(self):
        self.session.prev()
        self.refresh()

    def eventFilter(self, watched, event):
        if (event.type() == QEvent.Type.KeyPress and isinstance(watched, QWidget)
                and watched.window() is self):
            key = event.key()
            actions = {Qt.Key.Key_F5: self.new_call, Qt.Key.Key_F8: self.pause}
            if self.work_mode != "auto" and self.pages.currentIndex() == 0 and not isinstance(watched, QLineEdit):
                actions.update({Qt.Key.Key_Left: self.prev, Qt.Key.Key_Right: self.next, Qt.Key.Key_Down: self.next})
            if key in actions:
                actions[key]()
                return True
        return super().eventFilter(watched, event)

    def change_name(self, value):
        self.session.name = value
        self.refresh()

    def change_tariff(self):
        self.session.select_tariff(self.tariffs.currentData())
        self.refresh()

    def change_model(self):
        self.model = Path(self.model_path.text().strip()).expanduser()
        self.update_controls()

    def browse_model(self):
        path = QFileDialog.getExistingDirectory(self, "Папка локальной модели Whisper", str(self.model))
        if path:
            self.model_path.setText(path)
            self.change_model()

    def change_topmost(self, enabled):
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, enabled)
        self.show()

    def set_status(self, message):
        self.status.setText(message)
        self.status.setToolTip(message)

    def copy_answer(self):
        QApplication.clipboard().setText(self.answer_text.text())
        self.set_status("Ответ скопирован.")

    def refresh(self):
        title, detail, text = self.session.recommendation()
        if not self.demo_call:
            self.answer_text.setText(text)
        self.price.setText(self.session.price)
        self.scenario_tag.setText("◇  " + title + ("  ·  " + detail if detail and detail != title else ""))
        self.back_button.setVisible(bool(self.session.reply or self.session.reference))
        self.tariffs.blockSignals(True)
        self.tariffs.setCurrentIndex(self.tariffs.findData(self.session.tariff))
        self.tariffs.blockSignals(False)
        current = 3 if self.session.reply else (0, 1, 2, 4, 4)[self.session.stage]
        if self.work_mode != "auto":
            self.mark_stage(current)
        if self.session.reply:
            candidates = [("continue", "Вернуться к этапу",
                           self.session.format_text(STAGES[self.session.stage][2][self.session.step]["text"])),
                          ("expensive" if self.session.reply != "expensive" else "think", "", "")]
        else:
            candidates = [("stage", "Уточнить потребности", STAGES[1][2][0]["text"]),
                          ("expensive" if self.session.tariff == "plus" else "think", "", "")]
        self.alternative_actions = []
        for (alt_title, alt_text, action), (key, caption, line) in zip(self.alternatives, candidates):
            if key in REPLIES:
                reply = REPLIES[key]
                caption, line = reply["title"], self.session.format_text(reply["steps"][0])
                if key == "expensive" and self.session.tariff == "plus":
                    caption = "Предложить базовый тариф"
                    base = TARIFFS["base"]
                    line = f"В «{base['title']}» доступно {base['minutes']} минут и {base['data']} гигабайт."
            alt_title.setText(caption)
            alt_text.setText(line)
            action.setAccessibleName(caption)
            self.alternative_actions.append(key)

    def choose_alternative(self, index):
        key = self.alternative_actions[index]
        if key == "stage":
            self.goto(1)
        elif key == "continue":
            self.return_to_stage()
        else:
            self.open_reply(key)

    def submit(self):
        if self.work_mode == "auto":
            return
        text = self.heard.text().strip()
        if text:
            self.apply_heard(text)
            self.heard.clear()

    def apply_heard(self, text):
        self.append_message("Клиент", text)
        if self.work_mode == "manual":
            self.session.heard = text
            self.session.update_region(text)
            self.set_status("Реплика записана. Выберите ответ или этап.")
        else:
            self.set_status(self.session.apply_heard(text))
        self.refresh()
        if self.work_mode == "smart":
            if not self.draft_busy:
                self.request_draft(text, self.answer_text.text())
            else:
                self.pending_draft = (text, self.answer_text.text())

    def append_message(self, speaker, text):
        item, rows = frame("utterance", gap=5)
        meta, meta_layout = frame("messageMeta", QHBoxLayout, gap=10)
        meta_layout.addWidget(label(speaker, "speaker"))
        meta_layout.addWidget(label(datetime.now().strftime("%H:%M:%S"), "timestamp"))
        meta_layout.addStretch()
        rows.addWidget(meta)
        rows.addWidget(label(text, "bubble", True))
        self.transcript_layout.insertWidget(self.transcript_layout.count() - 1, item)
        QTimer.singleShot(0, self.scroll_latest)

    def scroll_latest(self):
        bar = self.transcript_scroll.verticalScrollBar()
        bar.setValue(bar.maximum())

    def new_call(self):
        if self.demo_call:
            self.finish_demo("Отмена")
            if self.demo_call:
                return
        self.stop_voice()
        self.draft_token += 1
        self.pending_draft = None
        self.draft_text.setText("Введите реплику клиента, чтобы подготовить черновик.")
        self.draft_speak.setEnabled(False)
        self.call_label = "Линия свободна"
        while self.transcript_layout.count() > 1:
            widget = self.transcript_layout.takeAt(0).widget()
            widget.deleteLater()
        self.heard.clear()
        self.session.reset()
        self.open_page(0)
        self.set_status("Новый звонок")
        self.refresh()
        self.update_controls()

    def demo(self):
        if self.ear or self.demo_call or self.work_mode != "auto":
            return
        self.new_call()
        self.demo_call = DemoCall(self.example_picker.currentText(), self.results)
        self.call_label = "Входящий тестовый звонок"
        self.mark_stage(0)
        self.demo_timer.start()
        self.update_controls()

    def advance_demo(self):
        call = self.demo_call
        if call is None:
            return
        if call.phone.state == "incoming":
            self.call_label = "Тестовый звонок соединён"
            self.demo_reply(call.accept())
        elif call.rules.result:
            self.finish_demo(call.rules.result)
        else:
            words, reply = call.advance()
            self.append_message("Клиент", words or "(тишина)")
            self.demo_reply(reply)

    def demo_reply(self, reply):
        self.answer_text.setText(reply)
        stage = 4 if self.demo_call.rules.result else 1 if self.demo_call.rules.stage == "region" else 2
        self.mark_stage(stage)
        self.scenario_tag.setText("◇  " + ("Завершение" if self.demo_call.rules.result else
                                          "Регион" if self.demo_call.rules.stage == "region" else "Предложение"))
        self.price.setText(self.demo_call.rules.session.price)
        self.append_message("Суфлёр AI", reply)
        self.say(reply, self.demo_output)
        self.update_controls()

    def mark_stage(self, current):
        for index, (item, _) in enumerate(self.stage_buttons):
            item.setChecked(index == current)
            set_icon(item, "done" if index < current else "active" if index == current else "pending", "#9dacc2")

    def finish_demo(self, result):
        self.demo_timer.stop()
        self.stop_voice()
        try:
            self.demo_call.finish(result)
        except Exception as exc:
            self.call_label = "Ошибка сохранения · повторите остановку"
            self.set_status(f"Результат не сохранён. {exc}")
        else:
            self.call_label = "Завершён · " + self.demo_call.final_result
            self.set_status("Результат сохранён в локальной тестовой базе.")
            self.demo_call = None
        self.update_controls()

    def update_controls(self):
        auto = self.work_mode == "auto"
        demo_running = self.demo_call is not None
        self.mode_label.setText({"manual": "Ручной режим", "smart": "Интеллектуальный режим",
                                 "auto": "Демонстрационный режим"}[self.work_mode])
        self.phone_label.setText(self.call_label)
        self.phone_label.setToolTip(self.call_label)
        self.phone_row.setVisible(auto)
        self.example_picker.setEnabled(not demo_running)
        self.draft_card.setVisible(self.work_mode == "smart")
        self.entry_row.setVisible(not auto)
        self.speak_button.setVisible(not auto)
        self.alternative_heading.setVisible(not auto)
        for card in self.alternative_cards:
            card.setVisible(not auto)
        self.prev_button.setVisible(not auto)
        self.next_button.setVisible(not auto)
        self.pause_button.setVisible(not auto)
        for stage, _ in self.stage_buttons:
            stage.setEnabled(not auto)
        self.model_status.setText({"loading": "◌  Локальная модель загружается",
                                   "listening": "●  Локальная модель активна",
                                   "paused": "●  Локальная модель на паузе",
                                   "stopping": "◌  Остановка распознавания"}.get(
            self.mode, "●  Симулятор телефонии" if auto else
            ("◌  Локальная модель готова к запуску" if (self.model / "model.bin").is_file() else
             "◌  Локальная модель не загружена")))
        active = self.mode == "listening" or demo_running
        self.recognition.setText("●  Распознавание" if self.mode == "listening" else
                                 "●  Демо" if active else "Ⅱ  Пауза" if
                                 (self.mode == "paused" or demo_running) else "○  Ожидание")
        self.listen_button.setText("■   Остановить" if self.ear or demo_running else
                                   "▶   Тестовый звонок" if auto else "▶   Слушать")
        self.pause_button.setEnabled(self.mode in ("listening", "paused"))
        self.pause_button.setText("▶   Продолжить" if self.mode == "paused" else "Ⅱ   Пауза")
        self.demo_button.setVisible(auto)
        self.demo_button.setEnabled(not demo_running)
        for control in self.modes.buttons():
            control.setEnabled(not (demo_running or self.ear))
        self.mic_button.setToolTip(self.listen_button.text())
        self.mic_button.setAccessibleName(self.listen_button.text())

    def toggle_listen(self):
        if self.work_mode == "auto":
            if self.demo_call:
                self.finish_demo("Отмена")
            else:
                self.demo()
        elif self.ear:
            self.ear.stop_event.set()
            self.mode = "stopping"
            self.set_status("Останавливаю прослушивание…")
        elif not (self.model / "model.bin").is_file():
            self.set_status("Укажите папку локальной модели Whisper в настройках.")
            self.open_page(3)
        else:
            self.ear = Ear(self.events, self.model)
            self.mode = "loading"
            self.set_status("Загружаю локальное распознавание…")
            self.ear.start()
        self.update_controls()

    def pause(self):
        if self.mode == "listening":
            self.ear.paused.set()
            self.mode = "paused"
            self.set_status("Пауза")
        elif self.mode == "paused":
            self.ear.paused.clear()
            self.mode = "listening"
            self.set_status("Снова слушаю")
        self.update_controls()

    def pump(self):
        while True:
            try:
                kind, value = self.events.get_nowait()
            except Empty:
                break
            if kind == "heard" and self.mode == "listening":
                self.apply_heard(value)
            elif kind == "voice":
                token, done, error = value
                if token == self.voice_token:
                    self.speak_button.setText("Озвучить")
                    if self.demo_call and done:
                        self.demo_timer.start()
                    elif self.demo_call:
                        self.finish_demo("Ошибка аудио")
                        self.set_status(error or "Озвучивание не выполнено.")
                    else:
                        self.set_status(error or ("Ответ озвучен." if done else "Озвучивание отменено."))
            elif kind == "draft":
                token, message, ok = value
                self.draft_busy = False
                if self.work_mode == "smart" and self.pending_draft:
                    pending, self.pending_draft = self.pending_draft, None
                    self.request_draft(*pending)
                elif token == self.draft_token:
                    self.draft_text.setText(message)
                    self.draft_speak.setEnabled(ok)
            elif kind == "status":
                if value == "Слушаю звук Windows" and self.mode == "loading":
                    self.mode = "listening"
                if self.mode != "stopping":
                    self.set_status(value)
                self.update_controls()
            elif kind == "done":
                if self.mode == "stopping":
                    self.set_status("Прослушивание остановлено.")
                self.ear, self.mode = None, "idle"
                self.update_controls()
        signal = self.ear.level * 12 if self.mode == "listening" else 0
        self.waveform.sample(signal, bool(self.demo_call))

    def closeEvent(self, event):
        self.poll_timer.stop()
        self.demo_timer.stop()
        if self.demo_call:
            self.finish_demo("Отмена")
            if self.demo_call:
                self.poll_timer.start()
                event.ignore()
                return
        self.voice.close()
        if self.ear:
            self.ear.stop_event.set()
        QApplication.instance().removeEventFilter(self)
        super().closeEvent(event)


def main():
    parser = argparse.ArgumentParser(description="Суфлёр для оператора")
    default_model = ROOT / "whisper-small"
    parser.add_argument("--model", type=Path, default=default_model)
    parser.add_argument("--lm-port", type=int, default=1234, help="Local LM Studio API port")
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--demo-audio", action="store_true",
                        help="Play synthetic demo speech on the Windows default output in an isolated session")
    args = parser.parse_args()
    app = QApplication([sys.argv[0]])
    app.setFont(QFont("Segoe UI", 11))
    app.setStyleSheet((ROOT / "style.qss").read_text(encoding="utf-8"))
    window = Sufler(args.model, demo_output=play_default if args.demo_audio else demo_sink,
                    lm=LMStudio(port=args.lm_port))
    window.show()
    if args.demo:
        window.switch_mode("auto")
        window.demo()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
