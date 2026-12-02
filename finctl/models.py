"""Pydantic models for finctl data validation."""

from __future__ import annotations

from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


TransactionType = Literal["receita", "despesa"]


class UserCreate(BaseModel):
    """Data required to register a new user."""

    username: str = Field(..., min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_]+$")
    password: str = Field(..., min_length=6)

    @field_validator("username")
    @classmethod
    def username_lowercase(cls, v: str) -> str:
        return v.lower()


class User(BaseModel):
    """Represents a stored user record."""

    id: int
    username: str
    created_at: str


class Session(BaseModel):
    """Active session stored in ~/.finctl/session.json."""

    user_id: int
    username: str


class CategoryCreate(BaseModel):
    """Data required to create a category."""

    name: str = Field(..., min_length=1, max_length=100)
    type: TransactionType

    @field_validator("name")
    @classmethod
    def name_strip(cls, v: str) -> str:
        return v.strip()


class Category(BaseModel):
    """Represents a stored category record."""

    id: int
    user_id: int
    name: str
    type: TransactionType


class TransactionCreate(BaseModel):
    """Data required to create a transaction."""

    type: TransactionType
    amount: float = Field(..., gt=0)
    category_id: int
    description: Optional[str] = None
    date: str  # ISO format: YYYY-MM-DD

    @field_validator("amount")
    @classmethod
    def amount_round(cls, v: float) -> float:
        return round(v, 2)

    @field_validator("description")
    @classmethod
    def description_strip(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            v = v.strip()
            return v if v else None
        return None


class Transaction(BaseModel):
    """Represents a stored transaction record."""

    id: int
    user_id: int
    type: TransactionType
    amount: float
    category_id: int
    category_name: Optional[str] = None  # joined from categories table
    description: Optional[str] = None
    date: str
    created_at: str


class MonthlySummary(BaseModel):
    """Aggregated monthly financial summary."""

    year: int
    month: int
    total_receitas: float
    total_despesas: float
    saldo: float
    categories: list[CategorySummary] = Field(default_factory=list)


class CategorySummary(BaseModel):
    """Spending/income breakdown for a single category."""

    category_name: str
    type: TransactionType
    total: float
    percentage: float = 0.0


class YearlyMonthRow(BaseModel):
    """One row in a yearly report (one month)."""

    month: int
    total_receitas: float
    total_despesas: float
    saldo: float
