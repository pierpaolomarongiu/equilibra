import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import QLibraryInfo, QLocale, QLockFile, QStandardPaths, QTranslator
from PySide6.QtWidgets import QApplication, QMessageBox

from equilibra.database import migrate
from equilibra.ui.window import PAGES, Window


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Equilibra")
    app.setOrganizationDomain("equilibra.local")
    QLocale.setDefault(QLocale("it_IT"))
    translator = QTranslator()
    if translator.load("qtbase_it", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(translator)
    if "--smoke-test" in sys.argv:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "test.sqlite"
            test = Window(db, migrate(db))
            test.show()
            for page in PAGES:
                test.go(page)
                app.processEvents()
            test.close()
            for filename in ("LICENSE", "README.md"):
                if not (Path(__file__).parent / filename).stat().st_size:
                    return 2
            return 0
    directory = Path(
        QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation)
    )
    try:
        directory.mkdir(parents=True, exist_ok=True)
        lock = QLockFile(str(directory / "session.lock"))
        if not lock.tryLock(0):
            QMessageBox.warning(
                None, "Equilibra", "Archivio già aperto o cartella non accessibile."
            )
            return 1
        path = directory / "equilibra.sqlite"
        window = Window(path, migrate(path))
    except Exception:
        QMessageBox.critical(
            None,
            "Equilibra",
            "Impossibile aprire l’archivio. Verifica versione, permessi e spazio disponibile.\n"
            + str(directory),
        )
        return 1
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
