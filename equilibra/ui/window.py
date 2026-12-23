from datetime import date
from pathlib import Path

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..database import backup, restore
from ..models import IN, OUT, Account, Budget, Category, Goal, Movement
from ..services import Ledger, change, filtered, progress, report, totals
from .forms import MANUAL, NAMES, Editor, date_field
from .widgets import STYLE, Eur, Percent, Table, button, cards, horizontal

HOME = "Panoramica"
REPORT = "Report"
SETTINGS = "Impostazioni"
PAGES = {
    HOME: HOME,
    Movement: "Movimenti",
    Category: "Categorie",
    Account: "Conti",
    Budget: "Budget",
    Goal: "Desideri",
    REPORT: REPORT,
    SETTINGS: SETTINGS,
}
SUMMARY = ["Entrate", "Uscite", "Differenza"]
HEADERS = {
    Movement: ["Data", "Descrizione", "Tipo", "Importo", "Categoria", "Conto", "Note"],
    Account: ["Nome", "Tipo", "Iniziale", "Attuale"],
    Category: ["Nome", "Tipo"],
    Budget: ["Mese", "Categoria", "Previsto", "Speso", "Residuo", "Stato"],
    Goal: [
        "Titolo",
        "Obiettivo",
        "Accantonato",
        "Manca",
        "Progresso",
        "Priorità",
        "Scadenza",
        "Stato",
        "Descrizione",
    ],
}
WARNING = "Database SQLite, backup e CSV non sono cifrati. Conserva le copie in una posizione protetta."
VERSION = "0.1.0"


class Window(QMainWindow):
    def __init__(self, path, engine):
        super().__init__()
        self.path, self.engine = path, engine
        self.setWindowTitle("Equilibra")
        self.resize(1190, 785)
        self.setStyleSheet(STYLE)
        self.settings = QSettings()
        root = QWidget()
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        self.nav = QListWidget()
        self.nav.setFixedWidth(175)
        self.nav.addItems(list(PAGES.values()))
        layout.addWidget(self.nav)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        layout.addWidget(self.scroll)
        self.nav.currentRowChanged.connect(self.render)
        self.menus()
        self.go(HOME)

    def menus(self):
        bar = self.addToolBar("Azioni")
        bar.setMovable(False)

        def action(label, fn, shortcut="", toolbar=False):
            a = QAction(label, self)
            if shortcut:
                a.setShortcut(shortcut)
            a.triggered.connect(lambda: fn())
            menu.addAction(a)
            if toolbar:
                bar.addAction(a)

        menu = self.menuBar().addMenu("File")
        action("Panoramica", lambda: self.go(HOME), "Ctrl+1", True)
        action("Esporta CSV…", lambda: self.file("csv"), "Ctrl+Shift+E")
        action("Crea backup…", lambda: self.file("backup"), "Ctrl+B", True)
        action("Ripristina…", lambda: self.file("restore"))
        action("Esci", self.close, "Ctrl+Q")
        for model in (Movement, Budget, Goal, REPORT):
            menu = self.menuBar().addMenu(PAGES[model])
            action("Mostra " + PAGES[model], lambda m=model: self.go(m))
            if model == Movement:
                action("+ Uscita", lambda: self.edit(Movement), "Ctrl+N", True)
                action(
                    "+ Entrata",
                    lambda: self.edit(Movement, kind=IN),
                    "Ctrl+Shift+N",
                    True,
                )
            elif model != REPORT:
                action(
                    "Aggiungi " + NAMES[model],
                    lambda m=model: self.edit(m),
                    toolbar=True,
                )
        menu = self.menuBar().addMenu("Strumenti")
        for m in (Account, Category, SETTINGS):
            action(PAGES[m], lambda m=m: self.go(m))
        action("Aggiorna", self.render, "Ctrl+R")
        menu = self.menuBar().addMenu("Aiuto")
        action("Informazioni sul progetto", lambda: self.document("README.md"))
        action("Licenza GPLv3", lambda: self.document("LICENSE"))

    def document(self, name):
        dlg = QDialog(self)
        dlg.setWindowTitle("Equilibra " + VERSION + " · " + name)
        dlg.resize(740, 570)
        view = QPlainTextEdit()
        view.setReadOnly(True)
        view.setPlainText(
            (Path(__file__).resolve().parents[2] / name).read_text(encoding="utf8")
        )
        QVBoxLayout(dlg).addWidget(view)
        dlg.exec()

    def go(self, page):
        index = list(PAGES).index(page)
        if index == self.nav.currentRow():
            self.render()
        else:
            self.nav.setCurrentRow(index)

    def label(self, text, style=""):
        w = QLabel(text)
        w.setObjectName(style)
        w.setTextFormat(Qt.PlainText)
        w.setWordWrap(True)
        w.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.body.addWidget(w)
        return w

    def render(self, *args):
        self.ledger = Ledger(self.engine)
        self.page = list(PAGES)[self.nav.currentRow()]
        page = QWidget()
        page.setObjectName("page")
        self.body = QVBoxLayout(page)
        self.body.setContentsMargins(20, 16, 20, 20)
        self.body.setSpacing(12)
        self.label(PAGES[self.page], "heading")
        self.statusBar().showMessage(
            f"Archivio locale   •   {len(self.ledger.movements)} movimenti   •   EUR"
        )
        if self.page == HOME:
            self.dashboard()
        elif self.page == SETTINGS:
            self.options()
        else:
            if self.page in (Movement, REPORT):
                self.filters()
            if self.page == REPORT:
                self.reports()
            else:
                self.records()
            self.refresh()
        self.scroll.setWidget(page)

    def rows(self, m, items):
        l = self.ledger

        def values(r):
            if m == Account:
                return [r.name, r.kind, Eur(r.opening), Eur(l.balances[r.id])]
            if m == Category:
                return [r.name, r.kind]
            if m == Goal:
                left, pct, state = progress(r)
                return [
                    r.name,
                    Eur(r.amount),
                    Eur(r.saved),
                    Eur(left),
                    Percent(pct),
                    r.priority,
                    r.due,
                    state,
                    r.notes,
                ]
            cat = l.categories[r.category_id].name
            if m == Movement:
                return [
                    r.day,
                    r.name,
                    r.kind,
                    Eur(r.amount),
                    cat,
                    l.accounts[r.account_id].name,
                    r.notes,
                ]
            spent, left, state = l.budget(r)
            return [
                r.month.strftime("%Y-%m"),
                cat,
                Eur(r.amount),
                Eur(spent),
                Eur(left),
                state,
            ]

        return [(r, values(r)) for r in items]

    def dashboard(self):
        l = self.ledger
        today = date.today()
        first = today.replace(day=1)
        month = [r for r in l.movements if r.day.replace(day=1) == first]
        self.label("Mese corrente  ·  " + today.strftime("%m/%Y"), "section")
        self.body.addLayout(
            cards(
                SUMMARY + ["Saldo tutti i conti"],
                [*totals(month), sum(l.balances.values()) if l.accounts else None],
            )
        )
        if not l.accounts:
            self.body.addLayout(
                horizontal(
                    "Per iniziare crea un conto e indica il saldo iniziale.",
                    button("Crea conto", lambda: self.edit(Account)),
                    None,
                )
            )
        for model, title, items in [
            (Movement, "Ultimi movimenti", l.movements[:5]),
            (Budget, "Budget del mese", [b for b in l.budgets if b.month == first]),
            (Goal, "Desideri e risparmio", l.goals),
        ]:
            self.label(title, "section")
            if items:
                table = Table(HEADERS[model])
                table.fill(self.rows(model, items))
                table.setMinimumHeight(min(220, 58 + 34 * len(items)))
                table.doubleClicked.connect(
                    lambda _, m=model, t=table: self.edit(m, t.currentItem().obj)
                )
                self.body.addWidget(table)
            else:
                self.body.addLayout(
                    horizontal(
                        "Nessun dato da mostrare.",
                        button(
                            "Aggiungi " + NAMES[model], lambda m=model: self.edit(m)
                        ),
                        None,
                    )
                )
        self.label(MANUAL)
        self.body.addStretch()

    def filters(self):
        today = date.today()
        dates = [r.day for r in self.ledger.movements] + [today]
        self.start = date_field(
            min(dates) if self.page == Movement else today.replace(day=1, month=1)
        )
        self.end = date_field(max(dates) if self.page == Movement else today)
        self.body.addLayout(
            horizontal(
                "Dal",
                self.start,
                "al",
                self.end,
                button("Applica", self.refresh),
                button("Reimposta", self.render),
                None,
            )
        )
        if self.page == Movement:
            self.search = QLineEdit()
            self.search.setPlaceholderText("Cerca descrizione…")
            self.search.setClearButtonEnabled(True)

            def choices(label, items):
                w = QComboBox()
                w.addItem(label, None)
                for name, val in items:
                    w.addItem(name, val)
                w.setMaximumWidth(185)
                return w

            self.kind = choices("Tutti i tipi", [(k, k) for k in (IN, OUT)])
            self.cat = choices(
                "Tutte le categorie",
                [
                    (c.name + " · " + c.kind, c.id)
                    for c in self.ledger.categories.values()
                ],
            )
            self.account = choices(
                "Tutti i conti", [(a.name, a.id) for a in self.ledger.accounts.values()]
            )
            self.body.addLayout(
                horizontal(self.search, self.kind, self.cat, self.account)
            )
            self.search.textChanged.connect(self.refresh)
            for box in (self.kind, self.cat, self.account):
                box.currentIndexChanged.connect(self.refresh)
        self.summary = self.label("", "section")
        self.start.dateChanged.connect(self.refresh)
        self.end.dateChanged.connect(self.refresh)

    def selection(self):
        params = {}
        if self.page == Movement:
            params = dict(
                query=self.search.text(),
                kind=self.kind.currentData(),
                category=self.cat.currentData(),
                account=self.account.currentData(),
            )
        return filtered(
            self.ledger.movements,
            self.start.date().toPython(),
            self.end.date().toPython(),
            **params,
        )

    def records(self):
        m = self.page
        add = button("Aggiungi " + NAMES[m], lambda: self.edit(m))
        add.setObjectName("primary")
        actions = horizontal(
            add,
            button("Modifica", self.selected),
            button("Elimina", lambda: self.selected(True)),
            None,
        )
        if m == Movement:
            actions.addWidget(button("Esporta CSV…", lambda: self.file("csv")))
        self.body.addLayout(actions)
        self.table = Table(HEADERS[m])
        self.table.doubleClicked.connect(lambda _: self.selected())
        self.body.addWidget(self.table)
        if m == Goal:
            self.label(MANUAL)
        if m == Account:
            self.label(
                "Saldo attuale = saldo iniziale + entrate − uscite, comprese le registrazioni future."
            )
        if m in (Account, Category, Budget, Goal):
            self.quick = QLineEdit()
            self.quick.setPlaceholderText("Filtra per testo…")
            self.quick.textChanged.connect(self.refresh)
            self.body.insertWidget(1, self.quick)

    def reports(self):
        self.label("Uscite per categoria · quota sul totale", "section")
        self.expenses = Table(["Categoria", "Speso", "Quota"])
        self.body.addWidget(self.expenses)
        self.label("Andamento nei mesi con movimenti", "section")
        self.monthly = Table(["Mese", *SUMMARY])
        self.body.addWidget(self.monthly)

    def refresh(self, *args):
        from ..services import money

        m = self.page
        l = self.ledger
        if m in (Movement, REPORT):
            try:
                items = self.selection()
            except ValueError as e:
                self.summary.setText(str(e))
                for t in (
                    [self.table] if m == Movement else [self.expenses, self.monthly]
                ):
                    t.fill([])
                return
            values = totals(items)
            self.summary.setText(
                "     ".join(f"{n}  {money(v)} €" for n, v in zip(SUMMARY, values))
            )
            self.statusBar().showMessage(
                f"{len(items)} movimenti nel periodo selezionato · Archivio locale"
            )
            if m == REPORT:
                expenses, months = report(items)
                self.expenses.fill(
                    [
                        (
                            None,
                            [
                                l.categories[k].name,
                                Eur(v),
                                Percent(v * 100 // values[1]),
                            ],
                        )
                        for k, v in sorted(expenses.items(), key=lambda x: -x[1])
                    ]
                )
                self.monthly.fill(
                    [
                        (None, [d.strftime("%Y-%m"), *map(Eur, v)])
                        for d, v in months.items()
                    ]
                )
                return
            rows = self.rows(m, items)
        else:
            items = {
                Account: l.accounts.values(),
                Category: l.categories.values(),
                Budget: l.budgets,
                Goal: l.goals,
            }[m]
            rows = [
                r
                for r in self.rows(m, items)
                if self.quick.text().casefold() in " ".join(map(str, r[1])).casefold()
            ]
        self.table.fill(rows)

    def edit(self, m, obj=None, kind=OUT):
        if m == Movement and not self.ledger.accounts:
            QMessageBox.information(
                self,
                "Primo movimento",
                "Crea prima il conto su cui registrare il movimento.",
            )
            if not Editor(self, Account).exec():
                return
            self.render()
        if Editor(self, m, obj, kind).exec():
            self.render()

    def selected(self, remove=False):
        item = self.table.currentItem()
        if not item or not self.table.selectedItems():
            return QMessageBox.information(
                self, "Selezione", "Seleziona prima una riga."
            )
        obj = item.obj
        if not remove:
            return self.edit(self.page, obj)
        if (
            QMessageBox.question(
                self,
                "Conferma eliminazione",
                "Eliminare la riga selezionata?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            == QMessageBox.Yes
        ):
            try:
                change(self.engine, self.page, obj.id)
            except ValueError as e:
                return QMessageBox.warning(self, "Eliminazione impedita", str(e))
            except Exception:
                return QMessageBox.warning(
                    self, "Errore", "Impossibile scrivere nel database."
                )
            self.render()

    def directory(self):
        return Path(self.settings.value("backupDir", str(self.path.parent / "Backup")))

    def options(self):
        self.label(
            "Equilibra " + VERSION + "   ·   Italiano   ·   Euro (EUR)", "section"
        )
        self.label("Database locale\n" + str(self.path))
        self.label("Cartella proposta per i backup manuali\n" + str(self.directory()))

        def choose():
            folder = QFileDialog.getExistingDirectory(
                self, "Cartella backup", str(self.directory())
            )
            if folder:
                self.settings.setValue("backupDir", folder)
                self.render()

        self.body.addLayout(
            horizontal(
                button("Cambia cartella…", choose),
                button("Crea backup…", lambda: self.file("backup")),
                button("Ripristina…", lambda: self.file("restore")),
                None,
            )
        )
        self.label(WARNING)
        self.body.addLayout(
            horizontal(
                button("Licenza GPLv3", lambda: self.document("LICENSE")),
                button("Progetto", lambda: self.document("README.md")),
                None,
            )
        )
        self.body.addStretch()

    def file(self, mode):
        try:
            folder = self.directory()
            if mode == "restore":
                name, _ = QFileDialog.getOpenFileName(
                    self,
                    "Ripristina backup",
                    str(folder),
                    "SQLite (*.sqlite *.db);;Tutti (*)",
                )
                if not name:
                    return
                if (
                    QMessageBox.question(
                        self,
                        "Conferma ripristino",
                        "Sostituire tutti i dati? Una copia di sicurezza resterà accanto al database. "
                        + WARNING,
                        QMessageBox.Yes | QMessageBox.No,
                        QMessageBox.No,
                    )
                    != QMessageBox.Yes
                ):
                    return
                safety = restore(self.path, Path(name))
                self.render()
                msg = "Ripristino completato. Copia precedente in\n" + str(safety)
            else:
                csv = mode == "csv"
                rows = (
                    self.selection()
                    if csv and self.page == Movement
                    else self.ledger.movements
                )
                if csv:
                    folder = Path.home()
                else:
                    folder.mkdir(parents=True, exist_ok=True)
                name, _ = QFileDialog.getSaveFileName(
                    self,
                    "Salva in un nuovo file",
                    str(
                        folder
                        / (
                            "movimenti.csv"
                            if csv
                            else f"Equilibra-{date.today()}.sqlite"
                        )
                    ),
                    "CSV (*.csv)" if csv else "SQLite (*.sqlite)",
                    options=QFileDialog.DontConfirmOverwrite,
                )
                if not name:
                    return
                if csv:
                    self.ledger.export(name, rows)
                else:
                    backup(self.path, Path(name))
                    self.settings.setValue("backupDir", str(Path(name).parent))
                    if self.page == SETTINGS:
                        self.render()
                msg = "File salvato in\n" + name + "\n" + WARNING
            QMessageBox.information(self, "Equilibra", msg)
        except FileExistsError:
            QMessageBox.warning(
                self,
                "File esistente",
                "Scegli un nome nuovo per evitare di sovrascrivere un file.",
            )
        except ValueError as e:
            QMessageBox.warning(self, "Operazione annullata", str(e))
        except Exception:
            QMessageBox.warning(
                self,
                "Operazione non riuscita",
                "Controlla compatibilità dell’archivio, spazio libero e permessi.",
            )
