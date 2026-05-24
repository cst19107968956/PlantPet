"""
BehaviorTimer - schedules random auto-bubble lines on the desktop.
Pure local: picks lines from THOUGHT_TEMPLATES based on current pet state.
Does NOT call LLM. Does NOT mutate state (status drift is the server's job).
"""
import logging
import random
from PySide6.QtCore import QObject, QTimer, Signal

from .thought_templates import pick, pick_anonymous

logger = logging.getLogger(__name__)


class BehaviorTimer(QObject):
    speak = Signal(str)

    def __init__(self, min_interval_s: int = 300, max_interval_s: int = 900, parent=None):
        super().__init__(parent)
        self.min_s = min_interval_s
        self.max_s = max_interval_s
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._tick)
        self._pet_data: dict | None = None
        self._running = False

    def update_pet(self, pet_data: dict | None):
        self._pet_data = pet_data

    def start(self):
        if self._running:
            return
        self._running = True
        self._schedule_next()
        logger.info(f"[BehaviorTimer] started (interval {self.min_s}-{self.max_s}s)")

    def stop(self):
        self._running = False
        self._timer.stop()

    def _schedule_next(self):
        delay_s = random.randint(self.min_s, self.max_s)
        self._timer.start(delay_s * 1000)
        logger.debug(f"[BehaviorTimer] next bubble in {delay_s}s")

    def _tick(self):
        text = self._choose_line()
        logger.info(f"[BehaviorTimer] tick -> {text!r}")
        if text:
            self.speak.emit(text)
        if self._running:
            self._schedule_next()

    def _choose_line(self) -> str | None:
        if not self._pet_data or not self._pet_data.get('petName'):
            return pick_anonymous()
        personality = self._pet_data.get('personality')
        status = self._pet_data.get('lastStatus')
        return pick(personality, status)
