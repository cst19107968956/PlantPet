"""
StateClient - read petData from Flask + subscribe to /api/state/events via SSE.

QThread for SSE so the main UI thread stays responsive. Emits state_updated
on every server-side change.
"""
import json
import logging
import time
import requests
from PySide6.QtCore import QObject, QThread, Signal

logger = logging.getLogger(__name__)


class _SSEThread(QThread):
    """Background thread that holds the SSE long connection."""
    payload = Signal(dict)  # parsed petData (may be None)
    connection_lost = Signal()

    def __init__(self, base_url: str):
        super().__init__()
        self.base_url = base_url.rstrip('/')
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        backoff = 2
        while not self._stop:
            try:
                logger.info(f"[SSE] connecting to {self.base_url}/api/state/events")
                with requests.get(
                    f"{self.base_url}/api/state/events",
                    stream=True,
                    timeout=(5, None),
                ) as r:
                    if r.status_code != 200:
                        logger.warning(f"[SSE] non-200: {r.status_code}")
                        raise RuntimeError(f"status {r.status_code}")
                    backoff = 2  # reset on successful connect
                    for raw in r.iter_lines(decode_unicode=True):
                        if self._stop:
                            return
                        if not raw or raw.startswith(':'):
                            continue
                        if raw.startswith('data:'):
                            data_str = raw[5:].strip()
                            try:
                                obj = json.loads(data_str)
                                self.payload.emit(obj.get('petData') or {})
                            except json.JSONDecodeError as e:
                                logger.warning(f"[SSE] bad payload: {e}")
            except Exception as e:
                if not self._stop:
                    logger.warning(f"[SSE] disconnected ({e}), reconnect in {backoff}s")
                    self.connection_lost.emit()
                    time.sleep(backoff)
                    backoff = min(backoff * 2, 30)


class StateClient(QObject):
    state_updated = Signal(dict)  # full petData
    connection_changed = Signal(bool)  # True=connected, False=dropped

    def __init__(self, base_url: str = 'http://localhost:5010'):
        super().__init__()
        self.base_url = base_url.rstrip('/')
        self._sse: _SSEThread | None = None

    def fetch_initial(self) -> dict | None:
        try:
            r = requests.get(f"{self.base_url}/api/state", timeout=5)
            r.raise_for_status()
            return (r.json() or {}).get('petData')
        except Exception as e:
            logger.warning(f"[StateClient] fetch_initial failed: {e}")
            return None

    def start_subscribe(self):
        if self._sse is not None:
            return
        self._sse = _SSEThread(self.base_url)
        self._sse.payload.connect(self._on_payload)
        self._sse.connection_lost.connect(lambda: self.connection_changed.emit(False))
        self._sse.start()

    def stop(self):
        if self._sse:
            self._sse.stop()
            self._sse.wait(2000)
            self._sse = None

    def _on_payload(self, pet_data: dict):
        self.connection_changed.emit(True)
        if pet_data:
            self.state_updated.emit(pet_data)
