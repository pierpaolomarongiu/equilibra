import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None


def upgrade():
    def table(name, *fields):
        return op.create_table(
            name, sa.Column("id", sa.Integer, primary_key=True), *fields
        )

    def col(name, t=sa.Text, *args):
        return sa.Column(name, t, *args, nullable=False)

    def category():
        return col("category_id", sa.Integer, sa.ForeignKey("categories.id"))

    def amount():
        return col("amount", sa.Integer)

    kinds = "kind IN ('Entrata','Uscita')"
    table(
        "accounts",
        col("name"),
        col("kind"),
        col("opening", sa.Integer),
        sa.UniqueConstraint("name"),
    )
    cats = table(
        "categories",
        col("name"),
        col("kind"),
        sa.UniqueConstraint("name", "kind"),
        sa.CheckConstraint(kinds),
    )
    table(
        "movements",
        col("name"),
        col("day", sa.Date),
        col("kind"),
        amount(),
        col("account_id", sa.Integer, sa.ForeignKey("accounts.id")),
        category(),
        col("notes"),
        sa.CheckConstraint("amount>0 AND " + kinds),
    )
    op.create_index("ix_movements_day", "movements", ["day"])
    table(
        "budgets",
        col("month", sa.Date),
        category(),
        amount(),
        sa.UniqueConstraint("month", "category_id"),
        sa.CheckConstraint("amount>0"),
    )
    table(
        "goals",
        col("name"),
        col("notes"),
        amount(),
        col("saved", sa.Integer),
        col("priority"),
        sa.Column("due", sa.Date),
        sa.CheckConstraint("amount>0 AND saved>=0"),
    )
    op.bulk_insert(
        cats,
        [
            dict(name=n, kind="Uscita")
            for n in [
                "Casa",
                "Alimentari",
                "Trasporti",
                "Salute",
                "Gatto",
                "Tempo libero",
                "Altro",
            ]
        ]
        + [dict(name=n, kind="Entrata") for n in ["Lavoro", "Altro"]],
    )
