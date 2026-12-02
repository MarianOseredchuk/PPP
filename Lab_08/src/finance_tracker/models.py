"""ORM-моделі: categories (1) —— (N) financial_operations."""

from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, ForeignKey, Index, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from finance_tracker.database import Base

OPERATION_TYPES = ("income", "expense")


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    kind: Mapped[str] = mapped_column(String(10), nullable=False, default="expense")

    operations: Mapped[list["FinancialOperation"]] = relationship(
        back_populates="category", cascade="all, delete-orphan"
    )

    __table_args__ = (CheckConstraint("kind IN ('income', 'expense')", name="ck_categories_kind"),)

    def __repr__(self) -> str:
        return f"Category(id={self.id}, name={self.name!r}, kind={self.kind})"


class FinancialOperation(Base):
    __tablename__ = "financial_operations"

    id: Mapped[int] = mapped_column(primary_key=True)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id", ondelete="CASCADE"), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    type: Mapped[str] = mapped_column(String(10), nullable=False)
    # колонка додана міграцією 0002_add_description
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    category: Mapped[Category] = relationship(back_populates="operations")

    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_operations_amount_positive"),
        CheckConstraint("type IN ('income', 'expense')", name="ck_operations_type"),
        Index("ix_operations_date", "date"),
    )

    def __repr__(self) -> str:
        return f"FinancialOperation(id={self.id}, {self.date}, {self.type}, {self.amount})"
