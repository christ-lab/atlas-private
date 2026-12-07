import sys
from pathlib import Path

import yaml
from dotenv import load_dotenv
from PySide6.QtWidgets import QApplication

from ui.main_window import MainWindow


def read_yaml(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as file:
        return yaml.safe_load(file) or {}


def main():
    project_dir = Path(__file__).resolve().parent
    load_dotenv(project_dir / ".env")
    app = QApplication(sys.argv)
    app.setApplicationName("ATLAS")
    window = MainWindow(read_yaml(project_dir / "config.yaml"), read_yaml(project_dir / "models.yaml"), project_dir)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
