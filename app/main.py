# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — application entry point.
Run with: python app/main.py [project.dhelms]

With a project file, it opens that project instead of showing the start
window; File → Open Project in New Window… starts the program this way
(with --new-window, so the new window is set off from the old one).

In the installed Mac app (scripts/build_mac_app.sh) the same program is also
the STEP reader (`--step-worker <model.stp> <result.json>`, app/utils/installed.py),
and a project double-clicked in Finder arrives as a file-open message.
"""

import sys
from pathlib import Path

# Make sure the project root is on sys.path when running directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "--step-worker":
    from app.cad.step_worker import main as step_worker_main
    sys.exit(step_worker_main(sys.argv[1:]))

from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtGui import QFileOpenEvent
from PySide6.QtWidgets import QApplication

from app.utils.constants import APP_FULL_TITLE, APP_NAME, PROJECT_EXTENSION
from app.windows.main_window import MainWindow


class FinderFiles(QObject):
    """
    Catches the file-open messages macOS sends when a .dhelms file is
    double-clicked in Finder. Before the window has decided what to show,
    they are kept in `waiting`; after that they go to the window.
    """

    def __init__(self) -> None:
        super().__init__()
        self.waiting: list[Path] = []
        self.window: MainWindow | None = None

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.FileOpen and isinstance(event, QFileOpenEvent):
            path = Path(event.file())
            if path.suffix.lower() != PROJECT_EXTENSION:
                return False
            if self.window is None:
                self.waiting.append(path)
            else:
                self.window.open_from_finder(path)
            return True
        return super().eventFilter(watched, event)


def project_from_args(argv: list[str]) -> tuple[Path | None, bool]:
    """(the project file given on the command line, or None; whether --new-window was given)."""
    files = [a for a in argv[1:] if not a.startswith("-")]
    return (Path(files[0]) if files else None), "--new-window" in argv


def main() -> None:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_FULL_TITLE)
    app.setOrganizationName("DendriteHELMS")
    finder = FinderFiles()
    app.installEventFilter(finder)

    # High-DPI support
    app.setAttribute(Qt.ApplicationAttribute.AA_UseHighDpiPixmaps, True)

    window = MainWindow()
    window.show()
    # Claude Code can read the open project (Tools → Connect Claude Code…, §149).
    # A second Dendrite finds the port taken: its AI access stays off ("AI access: off").
    window.start_ai_access()
    path, new_window = project_from_args(app.arguments())

    def first_view() -> None:
        finder.window = window             # from now on Finder's files go to the window
        if path is not None:
            window.open_at_start(path, new_window)
        elif finder.waiting:               # the app was started by a double-click in Finder
            window.open_at_start(finder.waiting.pop(0))
        else:
            # Recent projects / new project, once the window is up (File → Start Window…).
            window.show_start_dialog()
        for later in finder.waiting:
            window.open_from_finder(later)
        finder.waiting.clear()

    QTimer.singleShot(0, first_view)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
