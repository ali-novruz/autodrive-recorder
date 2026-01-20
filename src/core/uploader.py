import os
import logging
import time
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from PySide6.QtCore import QThread, Signal, QObject

SCOPES = ['https://www.googleapis.com/auth/drive.file']

class UploaderSignals(QObject):
    upload_started = Signal(str)
    upload_progress = Signal(str, int) # path, percent
    upload_finished = Signal(str, str) # path, drive_id
    upload_failed = Signal(str, str) # path, error
    auth_needed = Signal(str) # url to open
    auth_success = Signal()

class DriveUploader(QThread):
    def __init__(self, config, upload_queue, state_store):
        super().__init__()
        self.config = config
        self.queue = upload_queue
        self.state_store = state_store
        self.signals = UploaderSignals()
        self.running = True
        self.service = None
        self.auth_requested = False

    def request_auth(self):
        self.auth_requested = True

    def authenticate(self):
        creds = None
        token_path = self.config.token_path
        creds_path = self.config.credentials_path

        # Try to load existing token
        if os.path.exists(token_path):
            try:
                creds = Credentials.from_authorized_user_file(token_path, SCOPES)
            except Exception:
                creds = None

        # Refresh if expired
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception:
                creds = None

        # If no valid creds and auth was requested or we just started (check existence)
        if not creds or not creds.valid:
            if not self.auth_requested and not os.path.exists(token_path):
                # Don't force auth on startup if no token exists, wait for user
                return False

            if not os.path.exists(creds_path):
                # Only error if we needed auth
                if self.auth_requested:
                    self.signals.upload_failed.emit("System", "credentials.json missing")
                    self.auth_requested = False
                return False
            
            try:
                self.signals.auth_needed.emit("browser")
                flow = InstalledAppFlow.from_client_secrets_file(str(creds_path), SCOPES)
                creds = flow.run_local_server(port=0)
                
                with open(token_path, 'w') as token:
                    token.write(creds.to_json())
            except Exception as e:
                logging.error(f"Auth failed: {e}")
                self.signals.upload_failed.emit("System", f"Auth failed: {e}")
                self.auth_requested = False
                return False

        try:
            self.service = build('drive', 'v3', credentials=creds)
            self.signals.auth_success.emit()
            self.auth_requested = False
            return True
        except Exception as e:
            logging.error(f"Service build failed: {e}")
            self.signals.upload_failed.emit("System", f"Service init failed: {e}")
            return False

    def reset_service(self):
        self.service = None
        self.auth_requested = False

    def run(self):
        # Initial check
        self.authenticate()

        while self.running:
            if self.auth_requested:
                self.authenticate()

            if not self.service:
                time.sleep(1)
                continue

            try:
                job = self.queue.get(timeout=1) 
                if job:
                    file_path = job['file_path']
                    self.process_upload(file_path)
                    self.queue.task_done()
            except Exception:
                pass 
    
    def process_upload(self, file_path):
        if not self.service:
             # Try auth again if service missing
             if not self.authenticate():
                 # Revert to queue? Or fail?
                 self.signals.upload_failed.emit(file_path, "Not Authenticated")
                 # Put back in queue? No, fail it. User can restart app.
                 return

        self.signals.upload_started.emit(file_path)
        self.state_store.update_status(file_path, "UPLOADING")
        
        try:
            drive_id = self._upload_file(file_path)
            self.state_store.update_status(file_path, "UPLOADED", drive_id=drive_id)
            self.signals.upload_finished.emit(file_path, drive_id)
        except Exception as e:
            logging.error(f"Upload failed for {file_path}: {e}")
            self.state_store.update_status(file_path, "FAILED", error=str(e))
            self.state_store.increment_attempts(file_path)
            self.signals.upload_failed.emit(file_path, str(e))

    @retry(stop=stop_after_attempt(5), wait=wait_exponential(multiplier=1, min=4, max=60), 
           retry=retry_if_exception_type((ConnectionError, TimeoutError)))
    def _upload_file(self, file_path):
        file_metadata = {'name': os.path.basename(file_path)}
        
        target_folder = self.config.get("drive_folder_id")
        if target_folder:
            file_metadata['parents'] = [target_folder]
        
        media = MediaFileUpload(file_path, resumable=True)
        
        # Initial request
        request = self.service.files().create(body=file_metadata, media_body=media, fields='id')
        
        response = None
        while response is None and self.running:
            status, response = request.next_chunk()
            if status:
                progress = int(status.progress() * 100)
                self.signals.upload_progress.emit(file_path, progress)
        
        return response.get('id')

    def stop(self):
        self.running = False
        self.wait()
