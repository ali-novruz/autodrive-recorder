import sqlite3
import logging
from datetime import datetime
from threading import Lock

class StateStore:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = Lock()
        self._init_db()

    def _init_db(self):
        with self.lock:
            try:
                conn = sqlite3.connect(self.db_path)
                c = conn.cursor()
                c.execute('''
                    CREATE TABLE IF NOT EXISTS uploads (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        file_path TEXT UNIQUE NOT NULL,
                        file_size INTEGER,
                        status TEXT NOT NULL,
                        drive_file_id TEXT,
                        error_message TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        attempts INTEGER DEFAULT 0
                    )
                ''')
                conn.commit()
                conn.close()
            except Exception as e:
                logging.error(f"Database initialization failed: {e}")

    def add_upload(self, file_path, file_size):
        with self.lock:
            try:
                conn = sqlite3.connect(self.db_path)
                c = conn.cursor()
                # Insert or Ignore to handle duplicates safely
                c.execute('''
                    INSERT OR IGNORE INTO uploads (file_path, file_size, status)
                    VALUES (?, ?, 'PENDING')
                ''', (str(file_path), file_size))
                conn.commit()
                conn.close()
            except Exception as e:
                logging.error(f"Failed to add upload: {e}")

    def update_status(self, file_path, status, error=None, drive_id=None):
        with self.lock:
            try:
                conn = sqlite3.connect(self.db_path)
                c = conn.cursor()
                updates = ["status = ?", "updated_at = CURRENT_TIMESTAMP"]
                params = [status]
                
                if error is not None:
                    updates.append("error_message = ?")
                    params.append(str(error))
                
                if drive_id is not None:
                    updates.append("drive_file_id = ?")
                    params.append(drive_id)
                
                params.append(str(file_path))
                
                query = f"UPDATE uploads SET {', '.join(updates)} WHERE file_path = ?"
                c.execute(query, tuple(params))
                conn.commit()
                conn.close()
            except Exception as e:
                logging.error(f"Failed to update status for {file_path}: {e}")

    def get_pending(self):
        with self.lock:
            try:
                conn = sqlite3.connect(self.db_path)
                conn.row_factory = sqlite3.Row
                c = conn.cursor()
                c.execute("SELECT * FROM uploads WHERE status IN ('PENDING', 'UPLOADING') ORDER BY created_at ASC")
                rows = c.fetchall()
                conn.close()
                return [dict(row) for row in rows]
            except Exception as e:
                logging.error(f"Failed to get pending uploads: {e}")
                return []

    def get_history(self, limit=50):
         with self.lock:
            try:
                conn = sqlite3.connect(self.db_path)
                conn.row_factory = sqlite3.Row
                c = conn.cursor()
                c.execute("SELECT * FROM uploads ORDER BY created_at DESC LIMIT ?", (limit,))
                rows = c.fetchall()
                conn.close()
                return [dict(row) for row in rows]
            except Exception as e:
                logging.error(f"Failed to get history: {e}")
                return []

    def increment_attempts(self, file_path):
        with self.lock:
            try:
                conn = sqlite3.connect(self.db_path)
                c = conn.cursor()
                c.execute("UPDATE uploads SET attempts = attempts + 1 WHERE file_path = ?", (str(file_path),))
                conn.commit()
                conn.close()
            except Exception as e:
                logging.error(f"Failed to increment attempts for {file_path}: {e}")
