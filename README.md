# AutoDrive Recorder

Determine to never lose a recording again. AutoDrive Recorder watches your local video folders and automatically uploads finished recordings to Google Drive in the background.

## Features
- **Auto-Upload**: Detects when a recording (OBS, Game Bar, NVIDIA) finishes and uploads it immediately.
- **Smart Stability**: Waits for the file to be fully written and released before touching it.
- **Resumable Uploads**: Handles large 4K files and network interruptions gracefully.
- **Background Mode**: Runs silently in the system tray.
- **Modern UI**: Clean, dark-themed interface for managing watched folders and monitoring progress.

## Prerequisites
- Windows 10 or 11
- Python 3.11 or higher
- A Google Account

## Installation

1. **Clone or Download** this repository.
2. **Install Dependencies**:
   ```batch
   pip install -r requirements.txt
   ```
3. **Setup Google Cloud Credentials** (Crucial Step):
   - Go to [Google Cloud Console](https://console.cloud.google.com/).
   - Create a new project.
   - Enable the **Google Drive API**.
   - Go to credentials and create an **OAuth Client ID** -> **Desktop App**.
   - Download the JSON file, rename it to `credentials.json`.
   - **Place `credentials.json` in the main folder** of this application.

## Usage

### Running the App
Double-click `run_app.bat` to start.

### First Time Setup
1. Click **"Connect Drive"** in the top right. A browser window will open asking for permission.
2. Once connected, click **"Add Folder"** and select where you save your recordings.
3. That's it! Any VIDEO file added to that folder will be uploaded automatically.

### Background Mode
- Closing the window sends the app to the System Tray (near the clock).
- To fully quit, right-click the tray icon and select **Exit**.
- To run automatically on startup, run:
  ```batch
  python setup_startup.py
  ```

## Development

Built with:
- **Python**
- **PySide6** (Qt for Python)
- **Watchdog** (Filesystem events)
- **Google Drive API v3**

## License
MIT
