# main.py
import sys
from PyQt5.QtWidgets import QApplication
from photo_watermark_ui import WatermarkUI

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = WatermarkUI()
    window.show()
    sys.exit(app.exec_())