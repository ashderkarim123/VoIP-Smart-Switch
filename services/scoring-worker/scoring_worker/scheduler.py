from __future__ import annotations

import logging
import threading
import time
from typing import Callable


log = logging.getLogger(__name__)


class RepeatingTimer(threading.Thread):
    daemon = True

    def __init__(self, interval: int, func: Callable[[], None], name: str = "scheduler") -> None:
        super().__init__(name=name)
        self.interval = interval
        self.func = func
        self._stop = threading.Event()

    def run(self) -> None:
        while not self._stop.is_set():
            start = time.monotonic()
            try:
                self.func()
            except Exception:
                log.exception("Scheduled task failed")
            elapsed = time.monotonic() - start
            sleep_for = max(self.interval - elapsed, 1)
            self._stop.wait(sleep_for)

    def stop(self) -> None:
        self._stop.set()
