import logging
import os
import queue
import webbrowser

from PySide6.QtCore import Qt, Slot
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QStatusBar,
    QStyle,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from src.config import Config
from src.core.stability import StabilityWorker
from src.core.state_store import StateStore
from src.core.uploader import DriveUploader
from src.core.watcher import FolderWatcher
from src.ui.widgets.folder_list import FolderListWidget
from src.ui.widgets.upload_list import UploadListWidget


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AutoDrive Recorder")
        self.resize(800, 600)

        self.config = Config()
        self.state_store = StateStore(self.config.db_path)

        self.folder_watcher = FolderWatcher(self.config)
        self.upload_queue: queue.Queue = queue.Queue()
        self.stability_worker = StabilityWorker(self.config)
        self.uploader = DriveUploader(self.config, self.upload_queue, self.state_store)

        self._init_ui()
        self._init_tray()
        self._connect_signals()
        self._restore_state()

        self.folder_watcher.start()
        self.stability_worker.start()
        self.uploader.start()

    # ------------------------------------------------------------------
    # Tray
    # ------------------------------------------------------------------

    def _init_tray(self):
        self.tray_icon = QSystemTrayIcon(self)
        self.tray_icon.setIcon(self.style().standardIcon(QStyle.SP_DriveCDIcon))

        tray_menu = QMenu()
        show_action = QAction("Show", self)
        show_action.triggered.connect(self.show)
        tray_menu.addAction(show_action)

        quit_action = QAction("Exit", self)
        quit_action.triggered.connect(self._quit_app)
        tray_menu.addAction(quit_action)

        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.show()
        self.tray_icon.activated.connect(self._on_tray_activated)

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.show()
            self.activateWindow()

    def closeEvent(self, event):
        """Minimize to tray instead of closing the app."""
        if self.tray_icon.isVisible():
            self.hide()
            self.tray_icon.showMessage(
                "AutoDrive Recorder",
                "Running in background. Right-click tray icon to exit.",
                QSystemTrayIcon.MessageIcon.Information,
                2000,
            )
            event.ignore()
        else:
            self._quit_app()

    def _quit_app(self):
        self.folder_watcher.stop()
        self.stability_worker.stop()
        self.uploader.stop()
        QApplication.instance().quit()

    # ------------------------------------------------------------------
    # UI build
    # ------------------------------------------------------------------

    def _init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        central.setObjectName("CentralWidget")
        root = QVBoxLayout(central)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(20)

        # Header
        header = QHBoxLayout()
        header.setSpacing(15)

        title = QLabel("AutoDrive Recorder")
        title.setObjectName("AppTitle")
        header.addWidget(title)
        header.addStretch()

        auth_container = QWidget()
        auth_container.setObjectName("AuthContainer")
        auth_layout = QHBoxLayout(auth_container)
        auth_layout.setContentsMargins(10, 5, 10, 5)

        self.auth_status = QLabel("Not Connected")
        self.auth_status.setObjectName("AuthStatus")
        auth_layout.addWidget(self.auth_status)

        self.connect_btn = QPushButton("Connect Drive")
        self.connect_btn.setObjectName("ConnectBtn")
        self.connect_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.connect_btn.clicked.connect(self._connect_drive)
        auth_layout.addWidget(self.connect_btn)

        self.disconnect_btn = QPushButton("Disconnect")
        self.disconnect_btn.setObjectName("DisconnectBtn")
        self.disconnect_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.disconnect_btn.clicked.connect(self._disconnect_drive)
        self.disconnect_btn.setVisible(False)
        auth_layout.addWidget(self.disconnect_btn)

        header.addWidget(auth_container)
        root.addLayout(header)

        # Content
        content = QHBoxLayout()
        content.setSpacing(20)

        left = QVBoxLayout()
        left.setSpacing(10)
        left.addWidget(self._section_label("Watched Folders"))
        self.folder_list = FolderListWidget(self.config)
        left.addWidget(self.folder_list)
        content.addLayout(left, 35)

        right = QVBoxLayout()
        right.setSpacing(10)
        right.addWidget(self._section_label("Upload Queue"))
        self.upload_list = UploadListWidget()
        right.addWidget(self.upload_list)
        content.addLayout(right, 65)

        root.addLayout(content)

        self.status_bar = QStatusBar()
        self.status_bar.setObjectName("StatusBar")
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready")

        self._apply_styles()

    @staticmethod
    def _section_label(text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setObjectName("SectionTitle")
        return lbl

    def _apply_styles(self):
        self.setStyleSheet("""
            QMainWindow { background-color: #1e1e1e; }
            QWidget#CentralWidget { background-color: #1e1e1e; }
            QLabel { color: #e0e0e0; font-family: 'Segoe UI', sans-serif; }
            QLabel#AppTitle { font-size: 24px; font-weight: 700; color: #ffffff; }
            QLabel#SectionTitle {
                font-size: 14px; font-weight: 600; color: #aaaaaa;
                text-transform: uppercase; letter-spacing: 1px;
            }
            QLabel#AuthStatus { font-weight: 600; font-size: 13px; margin-right: 10px; }
            QPushButton {
                background-color: #2d2d2d; border: 1px solid #3d3d3d;
                border-radius: 6px; color: #ffffff;
                padding: 6px 16px; font-weight: 600; font-size: 13px;
            }
            QPushButton:hover { background-color: #3d3d3d; border-color: #4d4d4d; }
            QPushButton:pressed { background-color: #404040; }
            QPushButton#ConnectBtn { background-color: #2563eb; border: none; }
            QPushButton#ConnectBtn:hover { background-color: #1d4ed8; }
            QPushButton#DisconnectBtn { background-color: #dc2626; border: none; }
            QPushButton#DisconnectBtn:hover { background-color: #b91c1c; }
            QWidget#AuthContainer { background-color: #252525; border-radius: 8px; }
            QStatusBar { background-color: #252525; color: #aaaaaa; }
            QMessageBox { background-color: #252525; color: #ffffff; }
            QMessageBox QLabel { color: #ffffff; }
            QMessageBox QPushButton { min-width: 80px; }
        """)

    # ------------------------------------------------------------------
    # Signal wiring
    # ------------------------------------------------------------------

    def _connect_signals(self):
        self.folder_watcher.signals.new_file_detected.connect(self._on_new_file)
        self.stability_worker.signals.file_stable.connect(self._on_file_stable)

        self.uploader.signals.upload_started.connect(
            self.upload_list.handle_upload_started
        )
        self.uploader.signals.upload_progress.connect(
            self.upload_list.handle_upload_progress
        )
        self.uploader.signals.upload_finished.connect(
            self.upload_list.handle_upload_finished
        )
        self.uploader.signals.upload_failed.connect(self._on_upload_error)
        self.uploader.signals.auth_needed.connect(self._on_auth_needed)
        self.uploader.signals.auth_success.connect(self._on_auth_success)

        self.folder_list.folders_changed.connect(self._on_folders_changed)

    # ------------------------------------------------------------------
    # State restore
    # ------------------------------------------------------------------

    def _restore_state(self):
        # Reset any rows that were mid-upload when the app last closed/crashed
        self.state_store.reset_uploading_to_pending()

        for item in self.state_store.get_pending():
            path = item["file_path"]
            self.upload_list.add_or_update_item(path, "Queued")
            self.upload_queue.put({"file_path": path})

    # ------------------------------------------------------------------
    # Drive connection
    # ------------------------------------------------------------------

    def _connect_drive(self):
        self.connect_btn.setEnabled(False)
        self.connect_btn.setText("Connecting...")
        self.auth_status.setText("Waiting for browser...")
        self.uploader.request_auth()

    def _disconnect_drive(self):
        token_path = self.config.token_path
        if token_path.exists():
            try:
                os.remove(token_path)
            except Exception as e:
                logging.error(f"Failed to remove token file: {e}")

        self.uploader.reset_service()
        self._on_disconnected()
        self.status_bar.showMessage("Disconnected from Google Drive")

    def _on_disconnected(self):
        self.auth_status.setText("Not Connected")
        self.auth_status.setStyleSheet("color: #aaaaaa;")
        self.connect_btn.setVisible(True)
        self.connect_btn.setEnabled(True)
        self.connect_btn.setText("Connect Drive")
        self.disconnect_btn.setVisible(False)

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------

    @Slot(str)
    def _on_auth_needed(self, _url: str):
        self.status_bar.showMessage("Please complete login in the browser window…")

    @Slot()
    def _on_auth_success(self):
        self.auth_status.setText("Connected")
        self.auth_status.setStyleSheet("color: #4ade80; font-weight: bold")
        self.connect_btn.setVisible(False)
        self.disconnect_btn.setVisible(True)
        self.status_bar.showMessage("Google Drive Connected")

    @Slot(str, str)
    def _on_upload_error(self, path: str, error: str):
        is_auth_error = any(
            kw in error.lower() for kw in ("credentials", "auth", "token", "oauth")
        )

        if is_auth_error:
            # Always re-enable the connect button so the user can retry
            self.connect_btn.setEnabled(True)
            self.connect_btn.setText("Connect Drive")
            self.auth_status.setText("Setup Needed")
            self.auth_status.setStyleSheet("color: #fbbf24; font-weight: bold")

            if "credentials.json missing" in error:
                msg = QMessageBox(self)
                msg.setWindowTitle("Setup Required")
                msg.setText(
                    "Google Drive setup is incomplete.\n\n"
                    "The 'credentials.json' file is missing.\n"
                    "Download it from Google Cloud Console and place it next to run_app.bat."
                )
                msg.setIcon(QMessageBox.Icon.Warning)

                open_console = msg.addButton(
                    "Open Cloud Console", QMessageBox.ButtonRole.ActionRole
                )
                open_folder = msg.addButton(
                    "Open App Folder", QMessageBox.ButtonRole.ActionRole
                )
                msg.addButton(QMessageBox.StandardButton.Close)
                msg.exec()

                if msg.clickedButton() == open_console:
                    webbrowser.open("https://console.cloud.google.com/apis/credentials")
                elif msg.clickedButton() == open_folder:
                    # Open the folder that should contain credentials.json
                    creds_dir = str(self.config.credentials_path.parent)
                    os.startfile(creds_dir)

        self.upload_list.handle_upload_failed(path, error)

    @Slot(str)
    def _on_new_file(self, path: str):
        self.status_bar.showMessage(f"Detected: {path}")
        self.upload_list.handle_new_file(path)
        self.stability_worker.add_candidate(path)

    @Slot(str, int)
    def _on_file_stable(self, path: str, size: int):
        self.status_bar.showMessage(f"Queued: {path}")
        self.upload_list.handle_stable(path, size)
        self.state_store.add_upload(path, size)
        self.upload_queue.put({"file_path": path})

    @Slot(list)
    def _on_folders_changed(self, _folders: list):
        self.folder_watcher.update_watches()
