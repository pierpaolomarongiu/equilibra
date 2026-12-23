from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
)

from ..models import IN, OUT, Account, Budget, Category, Goal, Movement
from ..services import cents, change, money

MANUAL = "L’accantonamento manuale è indicativo. Non trasferisce denaro e non modifica il saldo dei conti."
NAMES = {
    Account: "conto",
    Category: "categoria",
    Movement: "movimento",
    Budget: "budget",
    Goal: "desiderio",
}


def date_field(day=None, month=False):
    w = QDateEdit(QDate(day) if day else QDate.currentDate())
    w.setCalendarPopup(True)
    w.setDisplayFormat("MM/yyyy" if month else "dd/MM/yyyy")
    return w


class Editor(QDialog):
    def __init__(self, parent, model, obj=None, kind=OUT):
        super().__init__(parent)
        self.model = model
        self.pk = obj.id if obj else None
        self.setWindowTitle(("Modifica " if obj else "Aggiungi ") + NAMES[model])
        self.setMinimumWidth(440)
        form = QFormLayout(self)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.fields = {}
        ledger = parent.ledger

        def add(key, label, w):
            self.fields[key] = w
            form.addRow(label, w)
            return w

        def line(key, label, default=""):
            v = getattr(obj, key, default)
            w = add(key, label, QLineEdit(money(v) if type(v) == int else v))
            if "€" in label:
                w.setPlaceholderText("0,00")

        def combo(key, label, choices, default=None):
            w = add(key, label, QComboBox())
            for name, val in choices:
                w.addItem(name, val)
            w.setCurrentIndex(max(0, w.findData(getattr(obj, key, default))))
            return w

        if model == Movement:
            add("day", "Data", date_field(getattr(obj, "day", None)))
        if model == Budget:
            add("month", "Mese", date_field(getattr(obj, "month", None), True))
        if model != Budget:
            line("name", {Movement: "Descrizione", Goal: "Titolo"}.get(model, "Nome"))
        if model in (Category, Movement):
            types = combo("kind", "Tipo", [(k, k) for k in (OUT, IN)], kind)
        if model == Account:
            line("kind", "Tipo", "Conto bancario")
            line("opening", "Saldo iniziale €", 0)
        if model in (Budget, Movement):
            cat = combo("category_id", "Categoria", [])

            def populate():
                cat.clear()
                for c in ledger.categories.values():
                    if c.kind == (OUT if model == Budget else types.currentData()):
                        cat.addItem(c.name, c.id)
                cat.setCurrentIndex(
                    max(0, cat.findData(getattr(obj, "category_id", None)))
                )

            populate()
            if model == Movement:
                types.currentIndexChanged.connect(populate)
                combo(
                    "account_id",
                    "Conto",
                    [(a.name, a.id) for a in ledger.accounts.values()],
                )
        if model in (Movement, Budget, Goal):
            line("amount", "Obiettivo €" if model == Goal else "Importo €")
        if model == Goal:
            line("saved", "Accantonato €", 0)
            combo(
                "priority",
                "Priorità",
                [(p, p) for p in ("Alta", "Media", "Bassa")],
                "Media",
            )
            self.deadline = QCheckBox("Data obiettivo")
            due = add("due", self.deadline, date_field(getattr(obj, "due", None)))
            self.deadline.setChecked(bool(getattr(obj, "due", None)))
            due.setEnabled(self.deadline.isChecked())
            self.deadline.toggled.connect(due.setEnabled)
            tip = QLabel(MANUAL)
            tip.setWordWrap(True)
            form.addRow(tip)
        if model in (Goal, Movement):
            line(
                "notes",
                "Descrizione facoltativa" if model == Goal else "Note facoltative",
            )
        buttons = QDialogButtonBox()
        buttons.addButton("Salva", QDialogButtonBox.AcceptRole).setDefault(True)
        buttons.addButton("Annulla", QDialogButtonBox.RejectRole)
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def save(self):
        try:
            values = {}
            for key, w in self.fields.items():
                if isinstance(w, QDateEdit):
                    value = w.date().toPython()
                    if key == "month":
                        value = value.replace(day=1)
                    if key == "due" and not self.deadline.isChecked():
                        value = None
                elif isinstance(w, QComboBox):
                    value = w.currentData()
                elif key in ("amount", "opening", "saved"):
                    value = cents(w.text())
                else:
                    value = w.text()
                values[key] = value
            change(self.parent().engine, self.model, self.pk, **values)
            self.accept()
        except ValueError as e:
            QMessageBox.warning(self, "Controlla i dati", str(e))
        except Exception:
            QMessageBox.warning(
                self,
                "Salvataggio non riuscito",
                "Verifica lo spazio libero e i permessi del database.",
            )
