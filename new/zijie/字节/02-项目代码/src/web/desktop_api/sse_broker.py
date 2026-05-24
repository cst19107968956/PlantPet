"""
SSEBroker - Server-Sent Events 广播
- 每个 HTTP 连接维护一个独立 Queue
- publish() 将消息推送给所有在线客户端
- stream() 提供 SSE 流，自动 keepalive 防止断开
"""
import json
import queue
import threading
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class SSEBroker:
    def __init__(self, keepalive_interval: int = 15, queue_maxsize: int = 100):
        self.keepalive_interval = keepalive_interval
        self.queue_maxsize = queue_maxsize
        self._subscribers: list[queue.Queue] = []
        self._lock = threading.Lock()

    def subscribe(self) -> queue.Queue:
        q = queue.Queue(maxsize=self.queue_maxsize)
        with self._lock:
            self._subscribers.append(q)
        logger.debug(f"[SSE] subscriber added, total={len(self._subscribers)}")
        return q

    def unsubscribe(self, q: queue.Queue):
        with self._lock:
            if q in self._subscribers:
                self._subscribers.remove(q)
        logger.debug(f"[SSE] subscriber removed, total={len(self._subscribers)}")

    def publish(self, data: Optional[dict]):
        """Push to all subscribers. Drops slow consumers (queue full)."""
        try:
            payload = json.dumps({'petData': data}, ensure_ascii=False)
        except (TypeError, ValueError) as e:
            logger.warning(f"[SSE] publish payload not serializable: {e}")
            return
        with self._lock:
            subs = list(self._subscribers)
        for q in subs:
            try:
                q.put_nowait(payload)
            except queue.Full:
                logger.warning("[SSE] subscriber queue full, dropping")

    def stream(self, q: queue.Queue):
        """SSE generator for a single connection. Yields bytes/strings."""
        try:
            yield ": connected\n\n"
            while True:
                try:
                    payload = q.get(timeout=self.keepalive_interval)
                    yield f"data: {payload}\n\n"
                except queue.Empty:
                    yield ": keepalive\n\n"
        except GeneratorExit:
            pass
        finally:
            self.unsubscribe(q)
