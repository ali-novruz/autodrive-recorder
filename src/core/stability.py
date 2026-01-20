import time
import os
import logging
from PySide6.QtCore import QThread, Signal, QObject

class StabilitySignals(QObject):
    file_stable = Signal(str, int)  # path, size
    file_failed = Signal(str, str)  # path, error

class StabilityWorker(QThread):
    def __init__(self, config, check_queue):
        super().__init__()
        self.config = config
        self.queue = check_queue # A simple list/deque of paths to check, thread-safe access needed?
        # Actually, let's make the worker pull from a synchronized queue or just receive paths via method.
        # Better: The main controller adds paths to a list, this worker iterates them.
        self.signals = StabilitySignals()
        self.running = True
        self.candidates = {} # path -> {last_size, last_time, stable_count}

    def add_candidate(self, path):
        if path not in self.candidates:
            self.candidates[path] = {
                "last_size": -1,
                "stable_start": 0,
                "checks": 0
            }

    def run(self):
        stability_window = self.config.get("stability_window")
        
        while self.running:
            # Copy keys to avoid modification during iteration
            paths = list(self.candidates.keys())
            
            for path in paths:
                if not self.running: break
                
                try:
                    if not os.path.exists(path):
                        del self.candidates[path]
                        continue

                    current_size = os.path.getsize(path)
                    info = self.candidates[path]

                    if current_size == info["last_size"]:
                        # Size hasn't changed
                        if info["stable_start"] == 0:
                             info["stable_start"] = time.time()
                        
                        elapsed = time.time() - info["stable_start"]
                        
                        if elapsed >= stability_window:
                            # Size stable for window, now check lock
                            if self._is_file_free(path):
                                logging.info(f"File stable: {path}")
                                self.signals.file_stable.emit(path, current_size)
                                del self.candidates[path]
                            else:
                                # Still locked, wait longer
                                pass 
                    else:
                        # Size changed, reset
                        info["last_size"] = current_size
                        info["stable_start"] = 0
                
                except Exception as e:
                    logging.error(f"Error checking stability for {path}: {e}")
                    # Don't delete immediately, maybe transient?
            
            self.msleep(1000) # Check every second

    def _is_file_free(self, path):
        try:
            # Try to rename? No, that's invasive. 
            # Try to open for exclusive access.
            # Windows: Open with O_CREAT | O_EXCL is for creation.
            # Start simplier: try open in 'a' mode?
            # Correct way on Windows is to try to open without sharing.
            # Python's open() usually allows sharing.
            # Let's try to rename to itself? No.
            # Let's try to open in append mode. If it's locked by OBS, it might fail.
            with open(path, 'a+'):
                pass
            return True
        except PermissionError:
            return False
        except OSError:
            return False

    def stop(self):
        self.running = False
        self.wait()
