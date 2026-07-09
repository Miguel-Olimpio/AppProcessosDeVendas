from app.config.paths import ensure_runtime_dirs
from app.ui.main_window import MainWindow


if __name__ == "__main__":
    ensure_runtime_dirs()
    app = MainWindow()
    app.run()
