from sqlalchemy import (
    CheckConstraint,
    Column,
    Date,
    ForeignKey,
    Integer,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import declarative_base

Base = declarative_base()
IN, OUT = "Entrata", "Uscita"


class Record(Base):
    __abstract__ = True
    id = Column(Integer, primary_key=True)
    name = Column(Text, nullable=False)


class Account(Record):
    __tablename__ = "accounts"
    kind = Column(Text, nullable=False)
    opening = Column(Integer, nullable=False)
    __table_args__ = (UniqueConstraint("name"),)


class Category(Record):
    __tablename__ = "categories"
    kind = Column(Text, nullable=False)
    __table_args__ = (
        UniqueConstraint("name", "kind"),
        CheckConstraint("kind IN ('Entrata','Uscita')"),
    )


class Movement(Record):
    __tablename__ = "movements"
    day = Column(Date, nullable=False, index=True)
    kind = Column(Text, nullable=False)
    amount = Column(Integer, nullable=False)
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=False)
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=False)
    notes = Column(Text, nullable=False, default="")
    __table_args__ = (CheckConstraint("amount>0 AND kind IN ('Entrata','Uscita')"),)


class Budget(Base):
    __tablename__ = "budgets"
    id = Column(Integer, primary_key=True)
    month = Column(Date, nullable=False)
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=False)
    amount = Column(Integer, nullable=False)
    __table_args__ = (
        UniqueConstraint("month", "category_id"),
        CheckConstraint("amount>0"),
    )


class Goal(Record):
    __tablename__ = "goals"
    notes = Column(Text, nullable=False, default="")
    amount = Column(Integer, nullable=False)
    saved = Column(Integer, nullable=False)
    priority = Column(Text, nullable=False)
    due = Column(Date)
    __table_args__ = (CheckConstraint("amount>0 AND saved>=0"),)
