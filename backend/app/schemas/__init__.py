from datetime import datetime
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ── Auth / Users ──────────────────────────────────────────────

class UserCreate(BaseModel):
    email: EmailStr
    name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=6, max_length=128)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserOut(ORMModel):
    id: int
    email: EmailStr
    name: str
    avatar_color: str
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ── Groups ───────────────────────────────────────────────────

class GroupCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    description: Optional[str] = None
    currency: str = Field(default="USD", max_length=8)
    member_emails: list[EmailStr] = Field(default_factory=list)


class GroupUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=160)
    description: Optional[str] = None
    currency: Optional[str] = Field(default=None, max_length=8)


class MemberAdd(BaseModel):
    email: EmailStr


class MemberOut(ORMModel):
    id: int
    user: UserOut
    is_admin: bool
    joined_at: datetime


class GroupOut(ORMModel):
    id: int
    name: str
    description: Optional[str]
    currency: str
    created_by_id: int
    created_at: datetime
    members: list[MemberOut] = []


class GroupSummary(ORMModel):
    id: int
    name: str
    description: Optional[str]
    currency: str
    member_count: int
    your_balance: Decimal
    created_at: datetime


# ── Expenses ─────────────────────────────────────────────────

class ShareInput(BaseModel):
    user_id: int
    amount: Optional[Decimal] = None
    shares: Optional[Decimal] = None


class ExpenseCreate(BaseModel):
    description: str = Field(min_length=1, max_length=255)
    amount: Decimal = Field(gt=0, decimal_places=2)
    paid_by_id: int
    split_type: Literal["equal", "exact", "shares"] = "equal"
    category: str = Field(default="general", max_length=64)
    notes: Optional[str] = None
    participant_ids: list[int] = Field(default_factory=list)
    shares: list[ShareInput] = Field(default_factory=list)

    @field_validator("amount")
    @classmethod
    def quantize_amount(cls, v: Decimal) -> Decimal:
        return v.quantize(Decimal("0.01"))


class ExpenseUpdate(BaseModel):
    description: Optional[str] = Field(default=None, min_length=1, max_length=255)
    amount: Optional[Decimal] = Field(default=None, gt=0)
    paid_by_id: Optional[int] = None
    split_type: Optional[Literal["equal", "exact", "shares"]] = None
    category: Optional[str] = Field(default=None, max_length=64)
    notes: Optional[str] = None
    participant_ids: Optional[list[int]] = None
    shares: Optional[list[ShareInput]] = None


class ExpenseShareOut(ORMModel):
    id: int
    user_id: int
    user: UserOut
    owed_amount: Decimal
    share_value: Optional[Decimal]


class ExpenseOut(ORMModel):
    id: int
    group_id: int
    description: str
    amount: Decimal
    paid_by_id: int
    payer: UserOut
    split_type: str
    category: str
    notes: Optional[str]
    expense_date: datetime
    created_at: datetime
    shares: list[ExpenseShareOut]


# ── Balances & Settlements ───────────────────────────────────

class BalanceEdge(BaseModel):
    from_user: UserOut
    to_user: UserOut
    amount: Decimal


class UserBalance(BaseModel):
    user: UserOut
    net: Decimal


class GroupBalances(BaseModel):
    group_id: int
    currency: str
    nets: list[UserBalance]
    simplified: list[BalanceEdge]


class SettlementCreate(BaseModel):
    from_user_id: int
    to_user_id: int
    amount: Decimal = Field(gt=0)
    note: Optional[str] = None

    @field_validator("amount")
    @classmethod
    def quantize_amount(cls, v: Decimal) -> Decimal:
        return v.quantize(Decimal("0.01"))


class SettlementOut(ORMModel):
    id: int
    group_id: int
    from_user: UserOut
    to_user: UserOut
    amount: Decimal
    note: Optional[str]
    created_at: datetime


class DashboardOut(BaseModel):
    you_owe: Decimal
    you_are_owed: Decimal
    net_balance: Decimal
    groups: list[GroupSummary]
    recent_expenses: list[ExpenseOut]
