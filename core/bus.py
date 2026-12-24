"""Marshal events from worker threads onto the WebSocket event loop."""
import asyncio
import threading
import time


class EventBus:
    def __init__(self):
        self._subs = {}
        self._lock = threading.Lock()

    def subscribe(self):
        q = asyncio.Queue(maxsize=256)
        with self._lock:
            self._subs[q] = asyncio.get_running_loop()
        return q

    def unsubscribe(self, q):
        with self._lock:
            self._subs.pop(q, None)

    @staticmethod
    def _deliver(q, evt):
        if q.full():
            if evt["channel"] == "level":
                return
            q.get_nowait()
        q.put_nowait(evt)

    def emit(self, channel, text, **extra):
        evt = {"ts": time.time(), "channel": channel, "text": text, **extra}
        with self._lock:
            clients = list(self._subs.items())
        for q, loop in clients:
            try:
                loop.call_soon_threadsafe(self._deliver, q, evt)
            except RuntimeError:
                self.unsubscribe(q)


BUS = EventBus()
