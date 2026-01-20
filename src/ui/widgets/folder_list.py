from PySide6.QtWidgets import (QWidget, QVBoxLayout, QListWidget, QPushButton, 
                               QHBoxLayout, QFileDialog, QListWidgetItem, QLabel)
from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QIcon

class FolderListWidget(QWidget):
    folders_changed = Signal(list)

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.init_ui()
        self.load_folders()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # Header
        header_layout = QHBoxLayout()
        header_layout.addStretch()
        
        self.add_btn = QPushButton("Add Folder")
        self.add_btn.setCursor(Qt.PointingHandCursor)
        self.add_btn.clicked.connect(self.add_folder)
        # Apply specific style or rely on parent
        
        header_layout.addWidget(self.add_btn)
        layout.addLayout(header_layout)

        # List
        self.list_widget = QListWidget()
        self.list_widget.setAlternatingRowColors(True)
        self.list_widget.setStyleSheet("""
            QListWidget {
                background-color: #252525;
                border: 1px solid #3d3d3d;
                border-radius: 6px;
                color: #e0e0e0;
                outline: none;
            }
            QListWidget::item {
                padding: 8px;
                border-bottom: 1px solid #2d2d2d;
            }
            QListWidget::item:selected {
                background-color: #2563eb;
                color: white;
            }
            QListWidget::item:hover {
                background-color: #333333;
            }
        """)
        layout.addWidget(self.list_widget)
        
        # Remove btn
        self.remove_btn = QPushButton("Remove Selected")
        self.remove_btn.setCursor(Qt.PointingHandCursor)
        self.remove_btn.clicked.connect(self.remove_folder)
        layout.addWidget(self.remove_btn)

    def load_folders(self):
        self.list_widget.clear()
        folders = self.config.get("watched_folders")
        for folder in folders:
            self.list_widget.addItem(folder)

    def add_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Folder to Watch")
        if folder:
            # Normalize path
            folder = folder.replace("/", "\\")
            current_folders = self.config.get("watched_folders")
            if folder not in current_folders:
                current_folders.append(folder)
                self.config.set("watched_folders", current_folders)
                self.load_folders()
                self.folders_changed.emit(current_folders)

    def remove_folder(self):
        selected_items = self.list_widget.selectedItems()
        if not selected_items:
            return
            
        current_folders = self.config.get("watched_folders")
        for item in selected_items:
            folder = item.text()
            if folder in current_folders:
                current_folders.remove(folder)
        
        self.config.set("watched_folders", current_folders)
        self.load_folders()
        self.folders_changed.emit(current_folders)
