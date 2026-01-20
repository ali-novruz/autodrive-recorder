from PySide6.QtWidgets import (QWidget, QVBoxLayout, QTableWidget, QTableWidgetItem, 
                               QHeaderView, QProgressBar)
from PySide6.QtCore import Qt, Slot

class UploadListWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.init_ui()
        self.row_map = {} # file_path -> row_index

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        self.table = QTableWidget()
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(["File", "Status", "Progress"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Fixed)
        self.table.setColumnWidth(2, 100)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        
        self.table.setStyleSheet("""
            QTableWidget {
                background-color: #252525;
                border: 1px solid #3d3d3d;
                border-radius: 6px;
                color: #e0e0e0;
                gridline-color: #3d3d3d;
            }
            QHeaderView::section {
                background-color: #333333;
                color: #ffffff;
                padding: 6px;
                border: none;
                border-bottom: 1px solid #3d3d3d;
                font-weight: 600;
            }
            QTableWidget::item {
                padding: 5px;
                border-bottom: 1px solid #2d2d2d;
            }
        """)
        
        layout.addWidget(self.table)

    def add_or_update_item(self, file_path, status, progress=0):
        # Simplify file path for display
        display_name = file_path.split("\\")[-1]
        
        if file_path in self.row_map:
            row = self.row_map[file_path]
            self.table.item(row, 1).setText(status)
            self._update_progress(row, progress)
        else:
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.row_map[file_path] = row
            
            self.table.setItem(row, 0, QTableWidgetItem(display_name))
            self.table.setItem(row, 1, QTableWidgetItem(status))
            
            pbar = QProgressBar()
            pbar.setRange(0, 100)
            pbar.setValue(progress)
            pbar.setTextVisible(False)
            self.table.setCellWidget(row, 2, pbar)

    def _update_progress(self, row, value):
        pbar = self.table.cellWidget(row, 2)
        if pbar:
            pbar.setValue(value)

    @Slot(str)
    def handle_new_file(self, path):
         self.add_or_update_item(path, "Detecting...")

    @Slot(str, int)
    def handle_stable(self, path, size):
        self.add_or_update_item(path, "Queued")

    @Slot(str)
    def handle_upload_started(self, path):
        self.add_or_update_item(path, "Uploading...", 0)

    @Slot(str, int)
    def handle_upload_progress(self, path, progress):
        self.add_or_update_item(path, "Uploading...", progress)

    @Slot(str, str)
    def handle_upload_finished(self, path, drive_id):
        self.add_or_update_item(path, "Done", 100)

    @Slot(str, str)
    def handle_upload_failed(self, path, error):
        self.add_or_update_item(path, f"Failed: {error}", 0)
