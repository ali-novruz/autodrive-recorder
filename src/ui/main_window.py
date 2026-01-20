from PySide6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                               QLabel, QStatusBar, QMessageBox, QPushButton, 
                               QSystemTrayIcon, QMenu, QStyle, QApplication)
from PySide6.QtGui import QAction, QIcon
from PySide6.QtCore import Slot, Qt
import sys
import queue
from src.config import Config
from src.core.watcher import FolderWatcher
from src.core.stability import StabilityWorker
from src.core.uploader import DriveUploader
from src.core.state_store import StateStore
from src.ui.widgets.folder_list import FolderListWidget
from src.ui.widgets.upload_list import UploadListWidget

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AutoDrive Recorder")
        self.resize(800, 600)
        
        self.config = Config()
        self.state_store = StateStore(self.config.db_path)
        
        # Core Components
        self.folder_watcher = FolderWatcher(self.config)
        self.upload_queue = queue.Queue()
        
        self.stability_worker = StabilityWorker(self.config, None) 
        self.uploader = DriveUploader(self.config, self.upload_queue, self.state_store)
        
        self.init_ui()
        self.init_tray()
        self.connect_signals()
        self.restore_state()
        
        # Start Workers
        self.folder_watcher.start()
        self.stability_worker.start()
        self.uploader.start()

    def init_tray(self):
        self.tray_icon = QSystemTrayIcon(self)
        
        # Try to use a standard icon or a placeholder
        # In a real app we'd load an image file. 
        # Using a standard icon from style if possible, or just a simple rect.
        # Since we don't have an .ico file handy, let's use a standard icon.
        self.tray_icon.setIcon(self.style().standardIcon(QStyle.SP_DriveCDIcon))
        
        tray_menu = QMenu()
        
        show_action = QAction("Show", self)
        show_action.triggered.connect(self.show)
        tray_menu.addAction(show_action)
        
        quit_action = QAction("Exit", self)
        quit_action.triggered.connect(self.quit_app)
        tray_menu.addAction(quit_action)
        
        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.show()
        
        # Double click to show
        self.tray_icon.activated.connect(self.on_tray_icon_activated)

    def on_tray_icon_activated(self, reason):
        if reason == QSystemTrayIcon.DoubleClick:
            self.show()

    def quit_app(self):
        # Really quit
        self.folder_watcher.stop()
        self.stability_worker.stop()
        self.uploader.stop()
        QApplication.instance().quit()

    def closeEvent(self, event):
        # Minimize to tray instead of closing
        if self.tray_icon.isVisible():
            self.hide()
            self.tray_icon.showMessage(
                "AutoDrive Recorder",
                "Application is running in background. Right-click tray icon to exit.",
                QSystemTrayIcon.Information,
                2000
            )
            event.ignore()
        else:
            self.quit_app()

    # ... rest of methods ...

    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        central_widget.setObjectName("CentralWidget")
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(20)
        
        # Header Area
        header = QHBoxLayout()
        header.setSpacing(15)
        
        # App Title & Icon Area (Text)
        title_label = QLabel("AutoDrive Recorder")
        title_label.setObjectName("AppTitle")
        header.addWidget(title_label)
        
        header.addStretch()
        
        # Auth Controls
        self.auth_container = QWidget()
        self.auth_container.setObjectName("AuthContainer")
        auth_layout = QHBoxLayout(self.auth_container)
        auth_layout.setContentsMargins(10, 5, 10, 5)
        
        self.auth_status = QLabel("Not Connected")
        self.auth_status.setObjectName("AuthStatus")
        auth_layout.addWidget(self.auth_status)
        
        self.connect_btn = QPushButton("Connect Drive")
        self.connect_btn.setObjectName("ConnectBtn")
        self.connect_btn.setCursor(Qt.PointingHandCursor)
        self.connect_btn.clicked.connect(self.connect_drive)
        auth_layout.addWidget(self.connect_btn)

        self.disconnect_btn = QPushButton("Disconnect")
        self.disconnect_btn.setObjectName("DisconnectBtn")
        self.disconnect_btn.setCursor(Qt.PointingHandCursor)
        self.disconnect_btn.clicked.connect(self.disconnect_drive)
        self.disconnect_btn.setVisible(False)
        auth_layout.addWidget(self.disconnect_btn)
        
        header.addWidget(self.auth_container)
        main_layout.addLayout(header)

        # Content Area
        content_layout = QHBoxLayout()
        content_layout.setSpacing(20)
        
        # Left Panel - Watcher
        left_panel = QVBoxLayout()
        left_panel.setSpacing(10)
        
        section_title_left = QLabel("Watched Folders")
        section_title_left.setObjectName("SectionTitle")
        left_panel.addWidget(section_title_left)
        
        self.folder_list = FolderListWidget(self.config)
        left_panel.addWidget(self.folder_list)
        content_layout.addLayout(left_panel, 35) 
        
        # Right Panel - Uploads
        right_panel = QVBoxLayout()
        right_panel.setSpacing(10)
        
        section_title_right = QLabel("Upload Queue")
        section_title_right.setObjectName("SectionTitle")
        right_panel.addWidget(section_title_right)
        
        self.upload_list = UploadListWidget()
        right_panel.addWidget(self.upload_list)
        content_layout.addLayout(right_panel, 65) 
        
        main_layout.addLayout(content_layout)
        
        # Status Bar
        self.status_bar = QStatusBar()
        self.status_bar.setObjectName("StatusBar")
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready")

        self.apply_styles()

    def apply_styles(self):
        self.setStyleSheet("""
            QMainWindow {
                background-color: #1e1e1e;
            }
            QWidget#CentralWidget {
                background-color: #1e1e1e;
            }
            QLabel {
                color: #e0e0e0;
                font-family: 'Segoe UI', sans-serif;
            }
            QLabel#AppTitle {
                font-size: 24px;
                font-weight: 700;
                color: #ffffff;
            }
            QLabel#SectionTitle {
                font-size: 14px;
                font-weight: 600;
                color: #aaaaaa;
                text-transform: uppercase;
                letter-spacing: 1px;
            }
            QLabel#AuthStatus {
                font-weight: 600;
                font-size: 13px;
                margin-right: 10px;
            }
            QPushButton {
                background-color: #2d2d2d;
                border: 1px solid #3d3d3d;
                border-radius: 6px;
                color: #ffffff;
                padding: 6px 16px;
                font-weight: 600;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #3d3d3d;
                border-color: #4d4d4d;
            }
            QPushButton:pressed {
                background-color: #404040;
            }
            QPushButton#ConnectBtn {
                background-color: #2563eb;
                border: none;
            }
            QPushButton#ConnectBtn:hover {
                background-color: #1d4ed8;
            }
            QPushButton#DisconnectBtn {
                background-color: #dc2626;
                border: none;
            }
            QPushButton#DisconnectBtn:hover {
                background-color: #b91c1c;
            }
            QWidget#AuthContainer {
                background-color: #252525;
                border-radius: 8px;
            }
            QStatusBar {
                background-color: #252525;
                color: #aaaaaa;
            }
            QMessageBox {
                background-color: #252525;
                color: #ffffff;
            }
            QMessageBox QLabel {
                color: #ffffff;
            }
            QMessageBox QPushButton {
                min-width: 80px;
            }
        """)

    def connect_signals(self):
        # Watcher -> Stability
        self.folder_watcher.signals.new_file_detected.connect(self.on_new_file)
        
        # Stability -> Queue
        self.stability_worker.signals.file_stable.connect(self.on_file_stable)
        
        # Uploader -> UI
        self.uploader.signals.upload_started.connect(self.upload_list.handle_upload_started)
        self.uploader.signals.upload_progress.connect(self.upload_list.handle_upload_progress)
        self.uploader.signals.upload_finished.connect(self.upload_list.handle_upload_finished)
        self.uploader.signals.upload_failed.connect(self.on_upload_error)
        self.uploader.signals.auth_needed.connect(self.on_auth_needed)
        self.uploader.signals.auth_success.connect(self.on_auth_success)
        
        # Config -> Watcher
        self.folder_list.folders_changed.connect(self.on_folders_changed)

    def restore_state(self):
        # Load pending uploads from DB
        pending = self.state_store.get_pending()
        for item in pending:
            path = item['file_path']
            self.upload_list.add_or_update_item(path, item['status'])
            # Re-queue
            self.upload_queue.put({'file_path': path})

    def connect_drive(self):
        self.connect_btn.setEnabled(False)
        self.connect_btn.setText("Connecting...")
        self.auth_status.setText("Waiting for browser...")
        # Trigger auth in worker
        self.uploader.request_auth()

    def disconnect_drive(self):
        # Remove token file
        import os
        token_path = self.config.token_path
        if token_path.exists():
            try:
                os.remove(token_path)
            except Exception as e:
                pass
        
        # Update UI
        self.on_disconnected()
        self.uploader.reset_service() # We need to add this method to Uploader
        self.status_bar.showMessage("Disconnected from Google Drive")

    def on_disconnected(self):
        self.auth_status.setText("Not Connected")
        self.auth_status.setStyleSheet("color: #aaaaaa;")
        self.connect_btn.setVisible(True)
        self.connect_btn.setEnabled(True)
        self.connect_btn.setText("Connect Drive")
        self.disconnect_btn.setVisible(False)

    @Slot(str)
    def on_auth_needed(self, url):
        self.status_bar.showMessage("Please log in via the browser window...")

    @Slot()
    def on_auth_success(self):
        self.auth_status.setText("Connected")
        self.auth_status.setStyleSheet("color: #4ade80; font-weight: bold")
        self.connect_btn.setVisible(False)
        self.disconnect_btn.setVisible(True)
        self.status_bar.showMessage("Google Drive Connected")

    @Slot(str, str)
    def on_upload_error(self, path, error):
        if "credentials" in error.lower() or "auth" in error.lower():
            # If we were trying to connect, reset UI
            if self.connect_btn.isVisible():
                 self.on_disconnected()
            
            self.auth_status.setText("Setup Needed")
            self.auth_status.setStyleSheet("color: #fbbf24; font-weight: bold")
            
            # Only show popup if it's strictly a missing credentials error and we just clicked connect, 
            # OR if it's a fatal auth error during upload.
            # To avoid spamming, we can check if the button is disabled (meaning we are trying to connect).
            if not self.connect_btn.isEnabled(): 
                msg = QMessageBox(self)
                msg.setWindowTitle("Setup Required")
                msg.setText("Google Drive authentication requires setup.\n\n"
                            "The 'credentials.json' file is missing.\n"
                            "Please download it from Google Cloud Console.")
                msg.setIcon(QMessageBox.Warning)
                
                open_console = msg.addButton("Open Cloud Console", QMessageBox.ActionRole)
                open_folder = msg.addButton("Open App Folder", QMessageBox.ActionRole)
                msg.addButton(QMessageBox.Close)
                
                msg.exec()
                
                if msg.clickedButton() == open_console:
                    import webbrowser
                    webbrowser.open("https://console.cloud.google.com/apis/credentials")
                elif msg.clickedButton() == open_folder:
                    import os
                    os.startfile(os.getcwd())
        
        self.upload_list.handle_upload_failed(path, error)

    @Slot(str)
    def on_new_file(self, path):
        self.status_bar.showMessage(f"Detected: {path}")
        self.upload_list.handle_new_file(path)
        self.stability_worker.add_candidate(path)

    @Slot(str, int)
    def on_file_stable(self, path, size):
        self.status_bar.showMessage(f"Queued: {path}")
        self.upload_list.handle_stable(path, size)
        
        # Add to DB
        self.state_store.add_upload(path, size)
        
        # Add to Queue
        self.upload_queue.put({'file_path': path})

    @Slot(list)
    def on_folders_changed(self, folders):
        self.folder_watcher.update_watches()

    def closeEvent(self, event):
        self.folder_watcher.stop()
        self.stability_worker.stop()
        self.uploader.stop()
        event.accept()
