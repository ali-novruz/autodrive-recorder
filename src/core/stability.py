import ctypes
import logging
import os
import time
from threading import Lock

from PySide6.QtCore import QObject, QThread, Signal

# Windows CreateFile constants for exclusive-access probe
_GENERIC_READ = 0x80000000
_GENERIC_WRITE = 0x40000000
_FILE_SHARE_NONE = 0x00000000
_OPEN_EXISTING = 3
_INVALID_HANDLE = ctypes.c_void_p(-1).value


class StabilitySignals(QObject):
    file_stable = Signal(str, int)   # path, size
    file_failed = Signal(str, str)   # path, error


class StabilityWorker(QThread):
    def __init__(self, config, _unused_queue=None):
        super().__init__()
        self.config = config
        self.signals = StabilitySignals()
        self.running = True
        self._candidates: dict[str, dict] = {}
        self._lock = Lock()

    def add_candidate(self, path: str) -> None:
        with self._lock:
            if path not in self._candidates:
                self._candidates[path] = {
                    "last_size": -1,
                    "stable_start": 0.0,
                }

    def run(self) -> None:
        stability_window: int = self.config.get("stability_window")

        while self.running:
            with self._lock:
                paths = list(self._candidates.keys())

            for path in paths:
                if not self.running:
                    break
                self._check(path, stability_window)

            self.msleep(1000)

    def _check(self, path: str, stability_window: int) -> None:
        try:
            if not os.path.exists(path):
                with self._lock:
                    self._candidates.pop(path, None)
                return

            current_size = os.path.getsize(path)

            with self._lock:
                if path not in self._candidates:
                    return
                info = self._candidates[path]

                if current_size != info["last_size"]:
                    # File is still growing — reset the stable timer
                    info["last_size"] = current_size
                    info["stable_start"] = 0.0
                    return

                # Size unchanged; start the stability clock if not started
                if info["stable_start"] == 0.0:
                    info["stable_start"] = time.monotonic()
                    return

                elapsed = time.monotonic() - info["stable_start"]

            if elapsed < stability_window:
                return

            # Size has been stable long enough — check whether the writer released it
            if self._is_file_free(path):
                logging.info(f"File stable and released: {path}")
                with self._lock:
                    self._candidates.pop(path, None)
                self.signals.file_stable.emit(path, current_size)
            # else: still locked — keep polling

        except Exception as e:
            logging.error(f"Stability check error for {path}: {e}")

    @staticmethod
    def _is_file_free(path: str) -> bool:
        """
        Try to open the file with exclusive read+write access (no sharing).
        If the recording software (OBS, Game Bar, etc.) still has the file
        open this call will fail with ERROR_SHARING_VIOLATION, returning False.
        """
        try:
            kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
            handle = kernel32.CreateFileW(
                path,
                _GENERIC_READ | _GENERIC_WRITE,
                _FILE_SHARE_NONE,
                None,
                _OPEN_EXISTING,
                0,
                None,
            )
            if handle == _INVALID_HANDLE:
                return False
            kernel32.CloseHandle(handle)
            return True
        except AttributeError:
            # Not on Windows — fall back to open() probe
            try:
                with open(path, "rb"):
                    pass
                return True
            except OSError:
                return False

    def stop(self) -> None:
        self.running = False
        self.wait()
