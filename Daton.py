from main import Editor
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
import sys
import os

app = QApplication(sys.argv)
app.setStyle('Fusion')
app.styleHints().setColorScheme(Qt.ColorScheme.Light)
window = Editor()

if len(sys.argv) > 1:
    file_name = os.path.abspath(sys.argv[1])
    if os.path.isfile(file_name) and file_name.lower().endswith((".csv", ".rtdf")):
        window.load_csv(file_name)

window.showMaximized()

sys.exit(app.exec())
#.\venv\Scripts\pyinstaller.exe --noconfirm --onefile --windowed --icon="C:\Users\ahmad\OneDrive\Documents\Python_progs\Python_Projects\Ahmal Data\images\sheetlogo.ico" Daton.py
