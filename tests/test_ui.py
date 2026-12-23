import socket

from PySide6.QtWidgets import QApplication

from equilibra.database import migrate
from equilibra.models import Account, Budget, Goal, Movement
from equilibra.ui.forms import Editor
from equilibra.ui.window import PAGES, REPORT, Window


def test_gui(tmp_path, monkeypatch):
    def offline(*args):
        raise AssertionError("Connessione remota")

    monkeypatch.setattr(socket.socket, "connect", offline)
    app = QApplication.instance() or QApplication([])
    path = tmp_path / "test.sqlite"
    w = Window(path, migrate(path))
    w.show()
    for model, fields in [
        (Account, dict(name="Carta", opening="45,80")),
        (Movement, dict(name="Cena", amount="10,25")),
        (Budget, dict(amount="80")),
        (Goal, dict(name="Auto", amount="8000", saved="1000")),
    ]:
        dlg = Editor(w, model)
        for key, v in fields.items():
            dlg.fields[key].setText(v)
        dlg.save()
        assert dlg.result()
        w.render()
    for page in PAGES:
        w.go(page)
        app.processEvents()
    w.go(Movement)
    w.search.setText("zzz")
    assert not w.table.rowCount()
    w.search.clear()
    assert w.table.rowCount() == 1
    dlg = Editor(w, Movement, w.ledger.movements[0])
    dlg.fields["amount"].setText("10")
    dlg.save()
    w.go(REPORT)
    assert w.monthly.rowCount() == 1 and w.expenses.rowCount() == 1
    assert list(w.ledger.balances.values()) == [3580]
    w.close()


def test_gui_backup_restore_and_delete(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox, QFileDialog
    from PySide6.QtCore import QSettings
    from equilibra.services import change

    app = QApplication.instance() or QApplication([])
    path = tmp_path / "local.sqlite"
    dest = tmp_path / "copie.sqlite"
    engine = migrate(path)
    change(engine, Account, name="Banca", kind="Carta", opening=12)
    w = Window(path, engine)
    w.settings = QSettings(str(tmp_path / "prefs.ini"), QSettings.IniFormat)
    w.show()
    w.go(Account)
    app.processEvents()
    monkeypatch.setattr(QMessageBox, "information", lambda *a: None)
    monkeypatch.setattr(
        QMessageBox, "warning", lambda *a: (_ for _ in ()).throw(AssertionError(a[-1]))
    )
    monkeypatch.setattr(
        QFileDialog, "getSaveFileName", lambda *a, **kw: (str(dest), "")
    )
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a: (str(dest), ""))
    w.file("backup")
    w.table.selectRow(0)
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.No)
    w.selected(True)
    assert w.table.rowCount() == 1
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.Yes)
    w.selected(True)
    assert not w.table.rowCount()
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.No)
    w.file("restore")
    assert not w.table.rowCount()
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.Yes)
    w.file("restore")
    assert w.table.rowCount() == 1 and w.ledger.balances[1] == 12
    w.close()
