import logging
import mimetypes
import queue
import time

from google.auth.exceptions import TransportError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload
from PySide6.QtCore import QObject, QThread, Signal

SCOPES = ["https://www.googleapis.com/auth/drive.file"]

# Errors worth retrying: transient network / rate-limit issues
_RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
_MAX_ATTEMPTS = 5
_RETRY_BACKOFF = [4, 8, 16, 32, 60]  # seconds between attempts


class UploaderSignals(QObject):
    upload_started = Signal(str)
    upload_progress = Signal(str, int)   # path, percent
    upload_finished = Signal(str, str)   # path, drive_id
    upload_failed = Signal(str, str)     # path, error_message
    auth_needed = Signal(str)            # informational string
    auth_success = Signal()


class DriveUploader(QThread):
    def __init__(self, config, upload_queue: queue.Queue, state_store):
        super().__init__()
        self.config = config
        self.queue = upload_queue
        self.state_store = state_store
        self.signals = UploaderSignals()
        self.running = True
        self.service = None
        self._auth_requested = False

    # ------------------------------------------------------------------
    # Public control API (called from main thread)
    # ------------------------------------------------------------------

    def request_auth(self) -> None:
        self._auth_requested = True

    def reset_service(self) -> None:
        self.service = None
        self._auth_requested = False

    # ------------------------------------------------------------------
    # Authentication
    # ------------------------------------------------------------------

    def authenticate(self) -> bool:
        creds: Credentials | None = None
        token_path = self.config.token_path
        creds_path = self.config.credentials_path

        if token_path.exists():
            try:
                creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
            except Exception as e:
                logging.warning(f"Could not load token file: {e}")
                creds = None

        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
                self._save_token(creds, token_path)
            except Exception as e:
                logging.warning(f"Token refresh failed: {e}")
                creds = None

        if not creds or not creds.valid:
            if not self._auth_requested and not token_path.exists():
                return False  # Wait for user to click "Connect Drive"

            if not creds_path.exists():
                if self._auth_requested:
                    self.signals.upload_failed.emit(
                        "System", "credentials.json missing"
                    )
                    self._auth_requested = False
                return False

            try:
                self.signals.auth_needed.emit("browser")
                flow = InstalledAppFlow.from_client_secrets_file(
                    str(creds_path), SCOPES
                )
                creds = flow.run_local_server(port=0)
                self._save_token(creds, token_path)
            except Exception as e:
                logging.error(f"OAuth flow failed: {e}")
                self.signals.upload_failed.emit("System", f"Auth failed: {e}")
                self._auth_requested = False
                return False

        try:
            self.service = build("drive", "v3", credentials=creds)
            self.signals.auth_success.emit()
            self._auth_requested = False
            return True
        except Exception as e:
            logging.error(f"Drive service build failed: {e}")
            self.signals.upload_failed.emit("System", f"Service init failed: {e}")
            return False

    @staticmethod
    def _save_token(creds: Credentials, token_path) -> None:
        try:
            with open(token_path, "w") as f:
                f.write(creds.to_json())
        except Exception as e:
            logging.error(f"Failed to save token: {e}")

    # ------------------------------------------------------------------
    # Worker loop
    # ------------------------------------------------------------------

    def run(self) -> None:
        self.authenticate()

        while self.running:
            if self._auth_requested:
                self.authenticate()

            if not self.service:
                time.sleep(1)
                continue

            try:
                job = self.queue.get(timeout=1)
            except queue.Empty:
                continue
            except Exception as e:
                logging.error(f"Unexpected error reading upload queue: {e}")
                continue

            try:
                self._process_upload(job["file_path"])
            finally:
                self.queue.task_done()

    # ------------------------------------------------------------------
    # Upload logic with real resume support
    # ------------------------------------------------------------------

    def _process_upload(self, file_path: str) -> None:
        if not self.service:
            if not self.authenticate():
                self.signals.upload_failed.emit(file_path, "Not authenticated")
                return

        self.signals.upload_started.emit(file_path)
        self.state_store.update_status(file_path, "UPLOADING")

        for attempt in range(1, _MAX_ATTEMPTS + 1):
            try:
                drive_id = self._upload_with_resume(file_path)
                self.state_store.update_status(
                    file_path, "UPLOADED", drive_id=drive_id
                )
                self.state_store.clear_resumable_uri(file_path)
                self.signals.upload_finished.emit(file_path, drive_id)
                return
            except HttpError as e:
                if e.resp.status in _RETRYABLE_STATUS_CODES and attempt < _MAX_ATTEMPTS:
                    wait = _RETRY_BACKOFF[attempt - 1]
                    logging.warning(
                        f"Upload attempt {attempt} failed ({e.resp.status}) for "
                        f"{file_path}; retrying in {wait}s"
                    )
                    time.sleep(wait)
                else:
                    self._fail(file_path, str(e))
                    return
            except (ConnectionError, TimeoutError, TransportError) as e:
                if attempt < _MAX_ATTEMPTS:
                    wait = _RETRY_BACKOFF[attempt - 1]
                    logging.warning(
                        f"Network error on attempt {attempt} for {file_path}: {e}; "
                        f"retrying in {wait}s"
                    )
                    time.sleep(wait)
                else:
                    self._fail(file_path, str(e))
                    return
            except Exception as e:
                logging.error(f"Unexpected upload error for {file_path}: {e}")
                self._fail(file_path, str(e))
                return

    def _fail(self, file_path: str, error: str) -> None:
        logging.error(f"Upload permanently failed for {file_path}: {error}")
        self.state_store.update_status(file_path, "FAILED", error=error)
        self.state_store.increment_attempts(file_path)
        self.signals.upload_failed.emit(file_path, error)

    def _upload_with_resume(self, file_path: str) -> str:
        """
        Upload using the Google Drive resumable-upload protocol.

        On first call a new upload session is created and its URI persisted in
        the database.  On retry the existing URI is reused so the upload
        continues from the last acknowledged byte rather than restarting.
        """
        import os

        mime_type, _ = mimetypes.guess_type(file_path)
        if not mime_type:
            mime_type = "application/octet-stream"

        file_metadata = {"name": os.path.basename(file_path)}
        target_folder = self.config.get("drive_folder_id")
        if target_folder:
            file_metadata["parents"] = [target_folder]

        media = MediaFileUpload(file_path, mimetype=mime_type, resumable=True)

        # Check for a previously saved resumable URI (from a crashed/interrupted upload)
        saved_uri = self.state_store.get_resumable_uri(file_path)

        if saved_uri:
            # Resume from the saved session URI
            request = self.service.files().create(
                body=file_metadata, media_body=media, fields="id"
            )
            # Inject the previously obtained resumable URI so googleapiclient
            # continues the existing session instead of starting a new one.
            request.resumable_uri = saved_uri
            # Determine how many bytes the server has already received.
            bytes_uploaded = self._query_upload_progress(saved_uri)
            if bytes_uploaded > 0:
                media._fd.seek(bytes_uploaded)
                request.resumable_progress = bytes_uploaded
        else:
            # Start a new upload session
            request = self.service.files().create(
                body=file_metadata, media_body=media, fields="id"
            )
            # Trigger the initial resumable request to obtain the session URI
            request.execute(num_retries=0)  # gets the URI without uploading data
            # After the first execute() call the URI is stored in request.resumable_uri
            if request.resumable_uri:
                self.state_store.update_status(
                    file_path, "UPLOADING", resumable_uri=request.resumable_uri
                )

        # Upload in chunks, emitting progress
        response = None
        while response is None and self.running:
            status, response = request.next_chunk()
            if status:
                progress = int(status.progress() * 100)
                self.signals.upload_progress.emit(file_path, progress)

        if not self.running:
            # App is shutting down — leave the URI in DB so we can resume later
            raise ConnectionError("Upload interrupted by app shutdown")

        return response.get("id", "")

    def _query_upload_progress(self, resumable_uri: str) -> int:
        """
        Ask Google Drive how many bytes it has received for an interrupted session.
        Returns the byte offset to resume from (0 if unknown or session expired).
        """
        import httplib2

        http = httplib2.Http()
        try:
            headers = {"Content-Range": "bytes */*", "Content-Length": "0"}
            resp, _ = http.request(resumable_uri, method="PUT", headers=headers)
            if resp.status == 308:  # Resume Incomplete
                rang = resp.get("range", "")
                if rang:
                    # range header: "bytes=0-<last_byte>"
                    return int(rang.split("-")[-1]) + 1
            elif resp.status in (200, 201):
                # Already complete — shouldn't happen but handle gracefully
                return -1
        except Exception as e:
            logging.warning(f"Could not query upload progress ({resumable_uri}): {e}")
        return 0

    def stop(self) -> None:
        self.running = False
        self.wait()
