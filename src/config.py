import os
import json
import logging
from pathlib import Path
from platformdirs import user_data_dir
from dotenv import load_dotenv

load_dotenv()

APP_NAME = "AutoDriveRecorder"
APP_AUTHOR = "User"

class Config:
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(Config, cls).__new__(cls)
            cls._instance.init()
        return cls._instance

    def init(self):
        self.app_data_dir = Path(user_data_dir(APP_NAME, APP_AUTHOR))
        self.app_data_dir.mkdir(parents=True, exist_ok=True)
        
        self.config_file = self.app_data_dir / "config.json"
        
        self.defaults = {
            "watched_folders": [],
            "drive_folder_id": None,
            "stability_window": 5,
            "max_concurrent_uploads": 1,
            "file_extensions": [".mp4", ".mkv", ".avi", ".mov"],
            "recursive_watch": True
        }
        
        self.data = self.load()
        
    def load(self):
        if not self.config_file.exists():
            return self.defaults.copy()
        
        try:
            with open(self.config_file, 'r') as f:
                return {**self.defaults, **json.load(f)}
        except Exception as e:
            logging.error(f"Failed to load config: {e}")
            return self.defaults.copy()

    def save(self):
        try:
            with open(self.config_file, 'w') as f:
                json.dump(self.data, f, indent=4)
        except Exception as e:
            logging.error(f"Failed to save config: {e}")

    def get(self, key):
        return self.data.get(key, self.defaults.get(key))

    def set(self, key, value):
        self.data[key] = value
        self.save()
        
    @property
    def db_path(self):
        return self.app_data_dir / "app_state.db"

    @property
    def credentials_path(self):
        # Allow looking in local dir for easy dev, or app data
        local_creds = Path("credentials.json")
        if local_creds.exists():
            return local_creds
        return self.app_data_dir / "credentials.json"
        
    @property
    def token_path(self):
        return self.app_data_dir / "token.json"
