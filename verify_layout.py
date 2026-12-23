"""Verify that status text and controls fit at both supported audit sizes."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from app import QApplication, QFont, QLabel, ROOT, Sufler, TestResults
from PySide6.QtTest import QTest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--screenshots", action="store_true", help="Update the project's layout screenshots")
    args = parser.parse_args()
    app = QApplication([])
    app.setFont(QFont("Segoe UI", 11))
    app.setStyleSheet((ROOT / "style.qss").read_text(encoding="utf-8"))
    with TemporaryDirectory() as folder:
        window = Sufler(ROOT / "whisper-small", TestResults(Path(folder) / "demo.sqlite3"))
        window.show()
        window.switch_mode("auto")
        for width, height in ((1440, 900), (900, 650)):
            window.resize(width, height)
            for state in ("Входящий тестовый звонок", "Завершён · Требуется оператор",
                          "Ошибка сохранения · повторите остановку"):
                window.call_label = state
                window.update_controls()
                window.set_status("Результат не сохранён. Проверьте доступность локальной тестовой базы и повторите остановку.")
                QTest.qWait(80)
                assert window.size().toTuple() == (width, height)
                controls = window.modes.buttons() + [window.phone_label, window.example_picker]
                rects = []
                for control in controls:
                    point = control.mapTo(window.mode_bar, control.rect().topLeft())
                    rect = control.rect().translated(point)
                    assert window.mode_bar.rect().contains(rect), control.objectName()
                    assert not any(rect.intersects(previous) for previous in rects), control.objectName()
                    rects.append(rect)
                for control in (window.phone_label, window.status):
                    assert control.height() >= control.heightForWidth(control.width()), control.text()
                assert all(size > 0 for size in window.dialog.sizes())
                for panel_title in window.findChildren(QLabel, "panelTitle"):
                    if panel_title.isVisible():
                        assert panel_title.height() >= panel_title.heightForWidth(panel_title.width())
            print(f"Qt layout {width} x {height}: passed")
            if args.screenshots:
                filename = "screenshot.png" if width == 1440 else "screenshot-compact.png"
                if not window.grab().save(str(ROOT / filename)):
                    raise OSError(f"Не удалось сохранить {filename}")
        window.close()


if __name__ == "__main__":
    main()
