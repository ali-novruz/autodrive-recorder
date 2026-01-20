import sys
import logging
from PySide6.QtWidgets import QApplication
from src.ui.main_window import MainWindow

def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler("autodrive.log")
        ]
    )

def main():
    setup_logging()
    app = QApplication(sys.argv)
    
    # Don't quit when last window is closed (since we hide it)
    app.setQuitOnLastWindowClosed(False)
    
    window = MainWindow()
    
    if "--minimized" not in sys.argv:
        window.show()
    
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
