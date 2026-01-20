import time
import logging
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from PySide6.QtCore import QObject, Signal

class WatcherSignals(QObject):
    new_file_detected = Signal(str)

class VideoHandler(FileSystemEventHandler):
    def __init__(self, signals, extensions, recursive):
        self.signals = signals
        self.extensions = [ext.lower() for ext in extensions]
        self.recursive = recursive

    def on_created(self, event):
        if event.is_directory:
            return
        
        filename = event.src_path
        if any(filename.lower().endswith(ext) for ext in self.extensions):
            logging.info(f"New file detected: {filename}")
            self.signals.new_file_detected.emit(filename)

    # Windows sometimes creates a 0-byte file then modifies it.
    # We might need on_modified too, but usually simple creation + stability check covers it.
    # To be safe against "move" operations (saving to temp then moving):
    def on_moved(self, event):
        if event.is_directory:
            return
        filename = event.dest_path
        if any(filename.lower().endswith(ext) for ext in self.extensions):
            logging.info(f"File moved in: {filename}")
            self.signals.new_file_detected.emit(filename)

class FolderWatcher:
    def __init__(self, config):
        self.config = config
        self.observer = None
        self.signals = WatcherSignals()
        self.watches = {} # path -> watch_ref

    def start(self):
        if self.observer:
            self.stop()

        self.observer = Observer()
        watched_folders = self.config.get("watched_folders")
        recursive = self.config.get("recursive_watch")
        extensions = self.config.get("file_extensions")

        handler = VideoHandler(self.signals, extensions, recursive)

        for folder in watched_folders:
            try:
                watch = self.observer.schedule(handler, folder, recursive=recursive)
                self.watches[folder] = watch
                logging.info(f"Started watching: {folder}")
            except Exception as e:
                logging.error(f"Failed to watch {folder}: {e}")

        self.observer.start()

    def stop(self):
        if self.observer:
            self.observer.stop()
            self.observer.join()
            self.observer = None
            self.watches = {}
            logging.info("Watcher stopped")

    def update_watches(self):
        self.stop()
        self.start()
