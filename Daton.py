from main import Editor
from PySide6.QtWidgets import QApplication
import sys
import os
import velopack

UPDATE_URL = r"C:\Users\ahmad\OneDrive\Documents\Python_progs\Python_Projects\Ahmal Data\Releases" 
def check_and_apply_updates():
    try:
        manager = velopack.UpdateManager(UPDATE_URL)
        update_info = manager.check_for_updates()
        
        if not update_info:
            return  # Already on the latest version

        # Download delta or full packages
        manager.download_updates(update_info)
        
        # Apply updates and immediately relaunch the app
        manager.apply_updates_and_restart(update_info)
    except Exception as e:
        print(f"Update check failed: {e}")

if __name__ == "__main__":
    # MUST be the first thing executed in the main process
    velopack.App().run()

    # Run your update check (in production, consider running this in a background thread)
    check_and_apply_updates()

app = QApplication(sys.argv)
app.setStyle('Fusion')
window = Editor()

if len(sys.argv) > 1:
    file_name = os.path.abspath(sys.argv[1])
    if os.path.isfile(file_name) and file_name.lower().endswith((".csv", ".rtdf")):
        window.load_csv(file_name)

window.showMaximized()

sys.exit(app.exec())
#.\venv\Scripts\pyinstaller.exe --noconfirm --onefile --windowed --icon="C:\Users\ahmad\OneDrive\Documents\Python_progs\Python_Projects\Ahmal Data\images\sheetlogo.ico" Daton.py
