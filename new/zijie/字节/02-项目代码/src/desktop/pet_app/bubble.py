"""
Bubble - floating speech bubble shown above the pet.
- Translucent rounded background, soft border
- Fade in / fade out via QGraphicsOpacityEffect
- Auto-hides after duration_ms
- Click-through (WindowTransparentForInput) so it doesn't steal mouse from pet
- Repositions automatically to follow the pet window
"""
import logging
import os
import sys
from PySide6.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QWidget, QLabel, QVBoxLayout, QGraphicsOpacityEffect

_APP_DIR = os.path.dirname(os.path.abspath(__file__))
_PARENT_DIR = os.path.dirname(_APP_DIR)
if _PARENT_DIR not in sys.path:
    sys.path.insert(0, _PARENT_DIR)

import settings_loader as cfg

logger = logging.getLogger(__name__)


class Bubble(QWidget):
    MAX_WIDTH = cfg.get('bubble.max_width', 240)
    FADE_DURATION = cfg.get('bubble.fade_duration_ms', 300)
    FONT_SIZE = cfg.get('bubble.font_size', 11)
    PET_GAP = cfg.get('bubble.pet_gap', 6)

    def __init__(self, pet_window):
        # Parent to pet_window so the bubble shares the pet's z-order behavior:
        # if the pet gets covered by another app, the bubble is covered too.
        # Tool + Frameless keep it a top-level borderless window; no StaysOnTop.
        super().__init__(
            pet_window,
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput,
        )
        self._pet = pet_window
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

        self.label = QLabel(self)
        self.label.setStyleSheet(
            "QLabel {"
            "  color: #2a3e2a;"
            "  background: rgba(255, 255, 255, 235);"
            "  border-radius: 14px;"
            "  padding: 10px 14px;"
            "  border: 2px solid rgba(150, 200, 150, 220);"
            "}"
        )
        f = QFont()
        f.setPointSize(self.FONT_SIZE)
        self.label.setFont(f)
        self.label.setWordWrap(True)
        self.label.setMaximumWidth(self.MAX_WIDTH)
        self.label.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.label)

        self._opacity_effect = QGraphicsOpacityEffect(self.label)
        self.label.setGraphicsEffect(self._opacity_effect)
        self._opacity_effect.setOpacity(0.0)

        self._fade = QPropertyAnimation(self._opacity_effect, b'opacity', self)
        self._fade.setDuration(self.FADE_DURATION)
        self._fade.setEasingCurve(QEasingCurve.Type.InOutQuad)
        self._fade.finished.connect(self._on_fade_finished)
        self._fading_out = False  # tracks current fade direction

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._fade_out)

        # Track pet move/resize to reposition
        if pet_window is not None:
            pet_window.installEventFilter(self)

    def show_text(self, text: str, duration_ms: int = 3500):
        if not text:
            return
        # Don't pop a bubble when the pet itself is hidden
        if self._pet is not None and not self._pet.isVisible():
            logger.debug("[Bubble] skipped: pet is hidden")
            return
        logger.info(f"[Bubble] show_text({duration_ms}ms): {text!r}")
        self.label.setText(text)
        self.label.adjustSize()
        self.adjustSize()
        self._reposition()
        self.show()
        self.raise_()

        self._fading_out = False
        self._fade.stop()
        self._fade.setStartValue(self._opacity_effect.opacity())
        self._fade.setEndValue(1.0)
        self._fade.start()

        self._hide_timer.start(duration_ms)

    def hide_now(self):
        self._hide_timer.stop()
        self._fade_out()

    def _fade_out(self):
        self._fading_out = True
        self._fade.stop()
        self._fade.setStartValue(self._opacity_effect.opacity())
        self._fade.setEndValue(0.0)
        self._fade.start()

    def _on_fade_finished(self):
        # Called for both fade-in and fade-out; only hide when fading out
        if self._fading_out:
            self.hide()
            self._fading_out = False

    def _reposition(self):
        if not self._pet:
            return
        pg = self._pet.geometry()
        x = pg.x() + pg.width() // 2 - self.width() // 2
        y = pg.y() - self.height() - self.PET_GAP
        # Avoid going off the top of the screen
        screen = self._pet.screen().availableGeometry()
        if y < screen.top():
            y = pg.y() + pg.height() + self.PET_GAP
        if x < screen.left():
            x = screen.left() + 4
        if x + self.width() > screen.right():
            x = screen.right() - self.width() - 4
        self.move(x, y)

    def eventFilter(self, obj, event):
        # When pet moves/resizes, follow it
        if obj is self._pet and self.isVisible():
            from PySide6.QtCore import QEvent
            if event.type() in (QEvent.Type.Move, QEvent.Type.Resize):
                self._reposition()
        return False
