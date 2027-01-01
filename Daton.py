from main import Editor
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
import sys
import os
import velopack
from datetime import datetime

UPDATE_URL = "https://github.com/diabahmad9999/Daton"

def write_update_log(message):
    log_dir = os.path.join(os.path.expanduser("~"), ".daton")
    os.makedirs(log_dir, exist_ok=True)
    log_path = os.path.join(log_dir, "update.log")
    with open(log_path, "a", encoding="utf-8") as log_file:
        log_file.write(f"{datetime.now().isoformat()} {message}\n")

def check_and_apply_updates():
    try:
        write_update_log("Checking for updates")
        manager = velopack.UpdateManager(UPDATE_URL)
        update_info = manager.check_for_updates()
        
        if not update_info:
            write_update_log("No updates available")
            return  # Already on the latest version

        write_update_log(f"Update found: {update_info}")
        # Download delta or full packages
        manager.download_updates(update_info)
        
        # Apply updates and immediately relaunch the app
        manager.apply_updates_and_restart(update_info)
    except Exception as e:
        write_update_log(f"Update check failed: {type(e).__name__}: {e}")

if __name__ == "__main__":
    # MUST be the first thing executed in the main process
    try:
        velopack.App().run()
    except velopack.NotInstalled:
        # Direct binaries are not Velopack-installed and should still launch.
        pass

    # Run your update check (in production, consider running this in a background thread)
    check_and_apply_updates()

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
