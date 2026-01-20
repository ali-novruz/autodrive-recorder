import os
import sys
import winshell
from win32com.client import Dispatch

def create_startup_shortcut():
    startup_folder = winshell.startup()
    shortcut_path = os.path.join(startup_folder, "AutoDrive Recorder.lnk")
    
    target = sys.executable
    # Assuming running from source, we launch python.exe with main.py
    # If this was a compiled exe, it would differ. 
    # For dev env: pythonw.exe (no console) -> src/main.py
    
    cwd = os.getcwd()
    script_path = os.path.join(cwd, "src", "main.py")
    
    # We want to run it with pythonw.exe to avoid console window
    python_dir = os.path.dirname(sys.executable)
    pythonw = os.path.join(python_dir, "pythonw.exe")
    
    shell = Dispatch('WScript.Shell')
    shortcut = shell.CreateShortCut(shortcut_path)
    shortcut.Targetpath = pythonw
    shortcut.Arguments = f'-m src.main --minimized'
    shortcut.WorkingDirectory = cwd
    shortcut.IconLocation = pythonw
    shortcut.save()
    
    print(f"Shortcut created at: {shortcut_path}")

if __name__ == "__main__":
    try:
        create_startup_shortcut()
    except ImportError:
        print("Required libraries (pywin32, winshell) missing. Installing...")
        import subprocess
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pywin32", "winshell"])
        create_startup_shortcut()
