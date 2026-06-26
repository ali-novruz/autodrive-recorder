# AutoDrive Recorder

Never lose a recording again. AutoDrive Recorder watches your local video folders and automatically uploads finished recordings to Google Drive in the background.

## Features

- **Auto-Upload** — Detects when a recording (OBS, Game Bar, NVIDIA ShadowPlay) finishes and uploads it automatically.
- **Smart Stability** — Waits for the file to be fully written and released by the recording software before touching it. Uses a Windows-native exclusive-lock probe to confirm the writer has closed the file.
- **Resumable Uploads** — Handles large 4K files and network interruptions gracefully. The Google Drive upload session URI is persisted locally; if the connection drops mid-upload, the next attempt continues from the last acknowledged byte rather than restarting from zero.
- **Background / Tray Mode** — Closing the window sends the app to the system tray. Uploads continue silently in the background.
- **Modern UI** — Clean, dark-themed interface for managing watched folders and monitoring upload progress.

## Prerequisites

- Windows 10 or 11
- Python 3.11 or higher

## Installation

1. **Clone or download** this repository.
2. **Install dependencies**:
   ```batch
   pip install -r requirements.txt
   ```
3. **Set up Google Cloud credentials** (required for Drive access):
   - Go to [Google Cloud Console](https://console.cloud.google.com/).
   - Create a new project and enable the **Google Drive API**.
   - Under **Credentials**, create an **OAuth 2.0 Client ID** → **Desktop App**.
   - Download the JSON file, rename it to `credentials.json`, and place it in the root folder of this application (next to `run_app.bat`).

   > The file is listed in `.gitignore` and will never be committed to version control.

## Usage

### Running the app

Double-click `run_app.bat` to start.

### First-time setup

1. Click **Connect Drive** in the top-right corner. A browser window will open asking for Google account permission.
2. Once connected, click **Add Folder** and select the folder where your recordings are saved.
3. That's it. Any video file (`.mp4`, `.mkv`, `.avi`, `.mov`) added to that folder will be detected and uploaded automatically.

### Background mode

- Closing the window minimises the app to the system tray (near the clock).
- To fully quit, right-click the tray icon and select **Exit**.

### Run on startup

To launch the app automatically when Windows starts:

```batch
python setup_startup.py
```

This creates a shortcut in the Windows Startup folder that launches the app minimised to the tray.

## Development

Built with:

- **Python 3.11+**
- **PySide6** — Qt for Python (UI and threading)
- **Watchdog** — Filesystem event monitoring
- **Google Drive API v3** — Upload and credential management

### Running tests

```batch
pip install pytest
pytest tests/
```

Tests cover `StateStore` (database operations and crash recovery) and `StabilityWorker` (thread safety and file-release detection) without requiring a Google account.

### Application data

Configuration, the OAuth token, the upload-state database, and log files are stored in the OS app-data directory:

```
%LOCALAPPDATA%\User\AutoDriveRecorder\
```

## Security notes

- `credentials.json` and `token.json` are listed in `.gitignore` — they will never be committed.
- The app requests only the `drive.file` scope, which limits access to files it creates; it cannot read or modify other Drive content.

## License

MIT
