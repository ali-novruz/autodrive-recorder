import sqlite3
import logging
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
                        resumable_uri TEXT,
                        error_message TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        attempts INTEGER DEFAULT 0
                    )
                ''')
                # Migration: add resumable_uri column if upgrading from older schema
                try:
                    c.execute("ALTER TABLE uploads ADD COLUMN resumable_uri TEXT")
                except sqlite3.OperationalError:
                    pass  # Column already exists
                conn.commit()
                conn.close()
            except Exception as e:
                logging.error(f"Database initialization failed: {e}")

    def add_upload(self, file_path: str, file_size: int) -> None:
        with self.lock:
            try:
                conn = sqlite3.connect(self.db_path)
                c = conn.cursor()
                c.execute(
                    "INSERT OR IGNORE INTO uploads (file_path, file_size, status) VALUES (?, ?, 'PENDING')",
                    (str(file_path), file_size),
                )
                conn.commit()
                conn.close()
            except Exception as e:
                logging.error(f"Failed to add upload: {e}")

    def update_status(
        self,
        file_path: str,
        status: str,
        error: str | None = None,
        drive_id: str | None = None,
        resumable_uri: str | None = None,
    ) -> None:
        with self.lock:
            try:
                conn = sqlite3.connect(self.db_path)
                c = conn.cursor()
                updates = ["status = ?", "updated_at = CURRENT_TIMESTAMP"]
                params: list = [status]

                if error is not None:
                    updates.append("error_message = ?")
                    params.append(str(error))

                if drive_id is not None:
                    updates.append("drive_file_id = ?")
                    params.append(drive_id)

                if resumable_uri is not None:
                    updates.append("resumable_uri = ?")
                    params.append(resumable_uri)

                params.append(str(file_path))
                query = f"UPDATE uploads SET {', '.join(updates)} WHERE file_path = ?"
                c.execute(query, tuple(params))
                conn.commit()
                conn.close()
            except Exception as e:
                logging.error(f"Failed to update status for {file_path}: {e}")

    def get_resumable_uri(self, file_path: str) -> str | None:
        with self.lock:
            try:
                conn = sqlite3.connect(self.db_path)
                c = conn.cursor()
                c.execute("SELECT resumable_uri FROM uploads WHERE file_path = ?", (str(file_path),))
                row = c.fetchone()
                conn.close()
                return row[0] if row else None
            except Exception as e:
                logging.error(f"Failed to get resumable_uri for {file_path}: {e}")
                return None

    def clear_resumable_uri(self, file_path: str) -> None:
        with self.lock:
            try:
                conn = sqlite3.connect(self.db_path)
                c = conn.cursor()
                c.execute(
                    "UPDATE uploads SET resumable_uri = NULL WHERE file_path = ?",
                    (str(file_path),),
                )
                conn.commit()
                conn.close()
            except Exception as e:
                logging.error(f"Failed to clear resumable_uri for {file_path}: {e}")

    def reset_uploading_to_pending(self) -> None:
        """Reset any UPLOADING rows to PENDING on startup (handles crash recovery)."""
        with self.lock:
            try:
                conn = sqlite3.connect(self.db_path)
                c = conn.cursor()
                c.execute(
                    "UPDATE uploads SET status = 'PENDING', updated_at = CURRENT_TIMESTAMP "
                    "WHERE status = 'UPLOADING'",
                )
                conn.commit()
                conn.close()
            except Exception as e:
                logging.error(f"Failed to reset uploading rows: {e}")

    def get_pending(self) -> list[dict]:
        with self.lock:
            try:
                conn = sqlite3.connect(self.db_path)
                conn.row_factory = sqlite3.Row
                c = conn.cursor()
                c.execute(
                    "SELECT * FROM uploads WHERE status = 'PENDING' ORDER BY created_at ASC"
                )
                rows = c.fetchall()
                conn.close()
                return [dict(row) for row in rows]
            except Exception as e:
                logging.error(f"Failed to get pending uploads: {e}")
                return []

    def get_history(self, limit: int = 50) -> list[dict]:
        with self.lock:
            try:
                conn = sqlite3.connect(self.db_path)
                conn.row_factory = sqlite3.Row
                c = conn.cursor()
                c.execute(
                    "SELECT * FROM uploads ORDER BY created_at DESC LIMIT ?", (limit,)
                )
                rows = c.fetchall()
                conn.close()
                return [dict(row) for row in rows]
            except Exception as e:
                logging.error(f"Failed to get history: {e}")
                return []

    def increment_attempts(self, file_path: str) -> None:
        with self.lock:
            try:
                conn = sqlite3.connect(self.db_path)
                c = conn.cursor()
                c.execute(
                    "UPDATE uploads SET attempts = attempts + 1 WHERE file_path = ?",
                    (str(file_path),),
                )
                conn.commit()
                conn.close()
            except Exception as e:
                logging.error(f"Failed to increment attempts for {file_path}: {e}")
