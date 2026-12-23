import sqlite3
from datetime import date

import pytest

from equilibra.database import backup, migrate, restore
from equilibra.models import IN, OUT, Account, Budget, Category, Goal, Movement
from equilibra.services import (
    Ledger,
    cents,
    change,
    filtered,
    money,
    progress,
    report,
    totals,
)

JAN = date(2026, 1, 1)
FEB = date(2026, 2, 1)


@pytest.fixture
def db(tmp_path):
    return migrate(tmp_path / "data.sqlite")


def account(db, opening=100):
    return change(db, Account, name="Cassa", kind="Contanti", opening=opening)


def category(db, k):
    return next(c.id for c in Ledger(db).categories.values() if c.kind == k)


def move(db, a, k=OUT, amount=10, d=JAN):
    return change(
        db,
        Movement,
        name="Caffè",
        kind=k,
        amount=amount,
        day=d,
        category_id=category(db, k),
        account_id=a.id,
    )


def test_empty_migration(db):
    l = Ledger(db)
    assert not l.accounts and not l.goals and not l.budgets
    assert totals(l.movements) == (0, 0, 0)
    assert len(l.categories) == 9
    account(db)
    from pathlib import Path

    again = Ledger(migrate(Path(db.url.database)))
    assert len(again.categories) == 9 and len(again.accounts) == 1


@pytest.mark.parametrize(
    "s,n",
    [
        ("0,10", 10),
        ("0.2", 20),
        ("-1,02", -102),
        ("12345678901234,56", 1234567890123456),
    ],
)
def test_money(s, n):
    assert cents(s) == n == cents(money(n))


@pytest.mark.parametrize("s", ["", "0.001", "1e4", "nan", "9,8.0", "1 000"])
def test_invalid_amount(s):
    with pytest.raises(ValueError):
        cents(s)


def test_period(db, tmp_path):
    a = account(db, -10)
    other = change(db, Account, name="B", kind="Carta", opening=30)
    cat = category(db, OUT)
    b = change(db, Budget, month=JAN, category_id=cat, amount=90)
    move(db, a, IN, 130)
    move(db, a, OUT, 100, date(2026, 1, 31))
    move(db, other, OUT, 5, FEB)
    l = Ledger(db)
    assert l.balances == {a.id: 20, other.id: 25}
    assert totals(l.movements) == (130, 105, 25)
    assert l.budget(b) == (100, -10, "Superato")
    assert report(l.movements) == ({cat: 105}, {JAN: (130, 100, 30), FEB: (0, 5, -5)})
    rows = filtered(l.movements, JAN, date(2026, 1, 31), "CAFF", OUT, cat, a.id)
    assert totals(rows) == (0, 100, -100)
    with pytest.raises(ValueError):
        filtered(l.movements, FEB, JAN)
    l.export(tmp_path / "m.csv", rows)
    assert len((tmp_path / "m.csv").read_text(encoding="utf-8-sig").splitlines()) == 2
    with pytest.raises(ValueError):
        change(db, Budget, month=JAN, category_id=cat, amount=20)


def test_validation_and_links(db):
    a = account(db)
    r = move(db, a)
    for bad in [
        dict(name=" "),
        dict(kind=IN),
        dict(amount=0),
        dict(amount=1.5),
        dict(account_id=909),
    ]:
        with pytest.raises(ValueError):
            change(db, Movement, r.id, **bad)
    for m, i in [(Category, r.category_id), (Account, a.id)]:
        with pytest.raises(ValueError):
            change(db, m, i)
    with pytest.raises(ValueError):
        change(db, Category, r.category_id, kind=IN)
    assert Ledger(db).balances[a.id] == 90
    change(db, Movement, r.id, amount=12)
    assert Ledger(db).balances[a.id] == 88
    change(db, Movement, r.id)
    change(db, Account, a.id)


def test_goal(db):
    a = account(db)
    g = change(db, Goal, name="Viaggio", priority="Media", saved=1, amount=3)
    assert progress(g) == (2, 33, "In corso")
    assert progress(change(db, Goal, g.id, saved=4)) == (0, 100, "Raggiunto")
    assert Ledger(db).balances[a.id] == 100


def test_backup(db, tmp_path, monkeypatch):
    src = tmp_path / "data.sqlite"
    dst = tmp_path / "backup.sqlite"
    account(db)
    backup(src, dst)
    with pytest.raises(FileExistsError):
        backup(src, dst)
    change(db, Account, 1, opening=200)
    with monkeypatch.context() as m:

        def fail(*args):
            raise OSError()

        m.setattr("equilibra.database.os.replace", fail)
        with pytest.raises(OSError):
            restore(src, dst)
    assert Ledger(db).balances[1] == 200
    safety = restore(src, dst)
    assert Ledger(db).balances[1] == 100
    assert Ledger(migrate(safety)).balances[1] == 200


@pytest.mark.parametrize(
    "sql",
    [
        "DROP TABLE goals",
        "UPDATE alembic_version SET version_num='9999'",
        "UPDATE accounts SET opening='oops'",
        None,
    ],
)
def test_bad_backup(db, tmp_path, sql):
    src = tmp_path / "data.sqlite"
    dst = tmp_path / "bad.sqlite"
    account(db)
    backup(src, dst)
    if sql:
        con = sqlite3.connect(dst)
        con.execute(sql)
        con.commit()
        con.close()
    else:
        dst.write_bytes(b"bad")
    with pytest.raises((ValueError, sqlite3.DatabaseError)):
        restore(src, dst)
    assert Ledger(db).balances[1] == 100


def test_budget_protects_category(db):
    c = change(db, Category, name="Libri", kind=OUT)
    b = change(db, Budget, month=JAN, category_id=c.id, amount=200)
    with pytest.raises(ValueError):
        change(db, Category, c.id)
    with pytest.raises(ValueError):
        change(db, Category, c.id, kind=IN)
    change(db, Budget, b.id)
    change(db, Category, c.id)
    assert c.id not in Ledger(db).categories


def test_no_overwrite_csv(db, tmp_path):
    a = account(db)
    m = move(db, a)
    change(db, Movement, m.id, name="=2+2")
    path = tmp_path / "file.csv"
    l = Ledger(db)
    l.export(path, l.movements)
    assert "'=2+2" in path.read_text(encoding="utf-8-sig")
    with pytest.raises(FileExistsError):
        l.export(path, [])
