import csv
import re
from collections import defaultdict
from datetime import date

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .models import IN, OUT, Account, Budget, Category, Goal, Movement


def cents(raw):
    s = str(raw).strip().replace(",", ".")
    if not re.fullmatch(r"-?[0-9]{1,14}(?:\.[0-9]{1,2})?", s):
        raise ValueError(
            "Inserisci un importo senza separatori delle migliaia, con al massimo due decimali."
        )
    whole, _, part = s.lstrip("-").partition(".")
    return (-1 if s.startswith("-") else 1) * (
        int(whole) * 100 + int(part.ljust(2, "0"))
    )


def money(n):
    return f"{'-' if n < 0 else ''}{abs(n) // 100},{abs(n) % 100:02d}"


def validate(s, row):
    if hasattr(row, "name") and (not isinstance(row.name, str) or not row.name.strip()):
        raise ValueError("Compila il nome, il titolo o la descrizione.")
    if isinstance(row, Goal) and row.due is not None and type(row.due) != date:
        raise ValueError("Data obiettivo non valida.")
    if (
        isinstance(row, (Goal, Movement))
        and row.notes is not None
        and not isinstance(row.notes, str)
    ):
        raise ValueError("Note non valide.")
    for key in ("opening", "amount", "saved"):
        n = getattr(row, key, 0)
        if type(n) != int or abs(n) >= 10**16:
            raise ValueError("Importo fuori intervallo o non espresso in centesimi.")
    if getattr(row, "amount", 1) <= 0:
        raise ValueError("L’importo deve essere positivo.")
    if isinstance(row, Goal) and (
        row.saved < 0 or row.priority not in ("Alta", "Media", "Bassa")
    ):
        raise ValueError("Controlla priorità e accantonamento (minimo zero).")
    if isinstance(row, Account) and (
        not isinstance(row.kind, str) or not row.kind.strip()
    ):
        raise ValueError("Indica il tipo del conto.")
    if isinstance(row, Category):
        if row.kind not in (IN, OUT):
            raise ValueError("Tipo non valido.")
        if row.id is not None:
            for model in (Movement, Budget):
                q = select(model.id).where(model.category_id == row.id)
                if model == Movement:
                    q = q.where(Movement.kind != row.kind)
                elif row.kind == OUT:
                    continue
                if s.scalar(q) is not None:
                    raise ValueError("Tipo bloccato dai movimenti o budget collegati.")
    if isinstance(row, Budget) and (type(row.month) != date or row.month.day != 1):
        raise ValueError("Mese non valido.")
    if isinstance(row, Movement):
        if (
            type(row.day) != date
            or not row.account_id
            or not s.get(Account, row.account_id)
        ):
            raise ValueError("Seleziona un conto e una data validi.")
    if isinstance(row, (Movement, Budget)):
        cat = row.category_id and s.get(Category, row.category_id)
        if not cat or cat.kind != getattr(row, "kind", OUT):
            raise ValueError("Scegli una categoria del tipo corretto.")


def change(engine, model, pk=None, **values):
    try:
        with Session(engine, expire_on_commit=False, autoflush=False) as s, s.begin():
            obj = s.get(model, pk) if pk is not None else model()
            if obj is None:
                raise ValueError("Elemento non trovato.")
            if not values and pk is not None:
                s.delete(obj)
                return
            for key, v in values.items():
                setattr(obj, key, v.strip() if isinstance(v, str) else v)
            validate(s, obj)
            s.add(obj)
            s.flush()
            return obj
    except IntegrityError as e:
        raise ValueError(
            "Elemento già presente, incompleto o collegato a movimenti o budget. Controlla i dati."
        ) from e


def filtered(
    rows, start=date.min, end=date.max, query="", kind=None, category=None, account=None
):
    if start > end:
        raise ValueError("La data iniziale supera quella finale.")
    return [
        r
        for r in rows
        if start <= r.day <= end
        and query.strip().casefold() in r.name.casefold()
        and (not kind or r.kind == kind)
        and (not category or r.category_id == category)
        and (not account or r.account_id == account)
    ]


def totals(rows):
    a = sum(r.amount for r in rows if r.kind == IN)
    b = sum(r.amount for r in rows if r.kind == OUT)
    return a, b, a - b


def report(rows):
    monthly = defaultdict(list)
    expenses = defaultdict(int)
    for r in rows:
        monthly[r.day.replace(day=1)].append(r)
        if r.kind == OUT:
            expenses[r.category_id] += r.amount
    return expenses, {m: totals(monthly[m]) for m in sorted(monthly)}


def progress(g):
    return (
        max(0, g.amount - g.saved),
        min(100, 100 * g.saved // g.amount),
        "Raggiunto" if g.saved >= g.amount else "In corso",
    )


class Ledger:
    def __init__(self, engine):
        with Session(engine) as s:

            def read(model, *order):
                return list(s.scalars(select(model).order_by(*order)))

            self.accounts = {a.id: a for a in read(Account, Account.name)}
            self.categories = {a.id: a for a in read(Category, Category.name)}
            self.movements = read(Movement, Movement.day.desc(), Movement.id.desc())
            self.goals = read(Goal, Goal.name)
            self.budgets = read(Budget, Budget.month.desc())
        self.balances = {a.id: a.opening for a in self.accounts.values()}
        self.spending = defaultdict(int)
        for r in self.movements:
            self.balances[r.account_id] += r.amount if r.kind == IN else -r.amount
            if r.kind == OUT:
                self.spending[r.day.replace(day=1), r.category_id] += r.amount

    def budget(self, b):
        spent = self.spending[b.month, b.category_id]
        left = b.amount - spent
        return (
            spent,
            left,
            "Superato" if left < 0 else "Esaurito" if not left else "Disponibile",
        )

    def export(self, path, rows):
        def safe(s):
            return "'" + s if s.lstrip().startswith(("=", "+", "-", "@")) else s

        with open(path, "x", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(
                [
                    "Data",
                    "Tipo",
                    "Importo EUR",
                    "Descrizione",
                    "Categoria",
                    "Conto",
                    "Note",
                ]
            )
            for r in rows:
                w.writerow(
                    [
                        r.day,
                        r.kind,
                        money(r.amount),
                        safe(r.name),
                        safe(self.categories[r.category_id].name),
                        safe(self.accounts[r.account_id].name),
                        safe(r.notes),
                    ]
                )
