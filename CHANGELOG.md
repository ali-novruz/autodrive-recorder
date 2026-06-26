# Changelog

## [Unreleased]

### Fixed
- **Tray mode was broken**: `closeEvent` was defined twice in `MainWindow`; the second definition overrode the first and shut down all workers instead of minimizing to tray.
- **Resumable uploads now truly resume**: the Google Drive upload session URI is persisted in the local SQLite database. On network interruption or app restart, the upload continues from the last acknowledged byte instead of restarting from zero.
- **Thread safety in StabilityWorker**: added a `threading.Lock` around access to the `_candidates` dict, which is written from the main thread and read from the worker thread.
- **UPLOADING rows reset on startup**: files that were mid-upload when the app crashed are now reset to `PENDING` on the next launch, preventing DB/UI inconsistency.
- **Auth button stuck after failed login**: "Connect Drive" is now re-enabled after an auth error so the user can retry without restarting the app.
- **Silent exception swallowing in upload loop**: `queue.Empty` is now caught explicitly; other unexpected exceptions are logged instead of silently ignored.
- **Log file location**: the log file is now written to the OS app-data directory instead of the current working directory.
- **Missing mimetype on upload**: `mimetypes.guess_type` is used to send the correct MIME type to Google Drive, enabling server-side video preview.
- **Deprecated Qt enum**: `QSystemTrayIcon.DoubleClick` updated to `QSystemTrayIcon.ActivationReason.DoubleClick`.
- **Credentials folder path in error dialog**: the "Open App Folder" button now opens the directory that actually contains (or should contain) `credentials.json`, rather than the current working directory.
- **Disconnect error silently ignored**: token file deletion errors are now logged.

### Security
- Added `.gitignore` covering `credentials.json`, `token.json`, `*.log`, `__pycache__/`, `*.pyc`, `.env`.
- Removed committed `__pycache__/*.pyc` files from version control.
- File lock detection replaced `open(path, 'a+')` with a Windows `CreateFile` exclusive-access probe, eliminating the risk of modifying file metadata during the stability check.

### Changed
- `StateStore` schema: added `resumable_uri` column with automatic migration for existing databases.
- `StateStore.get_pending()` now returns only `PENDING` rows (previously also returned `UPLOADING`).
- `StabilityWorker` constructor's unused `check_queue` parameter renamed to `_unused_queue` to signal intent; callers may omit it.
- Dependencies updated: PySide6 6.8.3, watchdog 4.0.0, google-api-python-client 2.163.0, tenacity 9.0.0, python-dotenv 1.1.0.
- `winshell` and `pywin32` added to `requirements.txt` (conditional on `win32` platform) since `setup_startup.py` requires them.

### Added
- `StateStore.reset_uploading_to_pending()` — resets crash-interrupted uploads on startup.
- `StateStore.get_resumable_uri()` / `clear_resumable_uri()` — persist and retrieve Drive session URIs.
- `tests/test_state_store.py` — unit tests for all StateStore operations (no credentials required).
- `tests/test_stability.py` — unit tests for thread safety and stability check logic.
