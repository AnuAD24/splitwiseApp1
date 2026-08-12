from datetime import datetime
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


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


class FriendAdd(BaseModel):
    email: EmailStr


class ItemIn(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    amount: Decimal = Field(gt=0)
    split: Literal["person", "equal"] = "equal"
    assigned_user_id: Optional[int] = None

    @field_validator("amount")
    @classmethod
    def quantize(cls, v: Decimal) -> Decimal:
        return v.quantize(Decimal("0.01"))

    @model_validator(mode="after")
    def check_assignment(self) -> "ItemIn":
        if self.split == "person" and self.assigned_user_id is None:
            raise ValueError("assigned_user_id is required when split is 'person'")
        if self.split == "equal":
            self.assigned_user_id = None
        return self


class ExpenseCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    paid_by_id: int
    participant_ids: list[int] = Field(min_length=1)
    items: list[ItemIn] = Field(min_length=1)
    tax_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    notes: Optional[str] = None

    @field_validator("tax_amount")
    @classmethod
    def quantize_tax(cls, v: Decimal) -> Decimal:
        return v.quantize(Decimal("0.01"))


class ItemOut(ORMModel):
    id: int
    name: str
    amount: Decimal
    split: str
    assigned_user_id: Optional[int]
    assigned_user: Optional[UserOut] = None


class ParticipantOut(ORMModel):
    user_id: int
    user: UserOut
    owed_amount: Decimal


class ExpenseOut(ORMModel):
    id: int
    title: str
    paid_by_id: int
    payer: UserOut
    tax_amount: Decimal
    notes: Optional[str]
    created_at: datetime
    total_amount: Decimal
    items: list[ItemOut]
    participants: list[ParticipantOut]


class FriendBalance(BaseModel):
    friend: UserOut
    amount: Decimal  # always positive
    direction: Literal["you_owe", "owes_you"]


class DashboardOut(BaseModel):
    total_balance: Decimal  # due_to_you - you_owe
    total_you_owe: Decimal
    total_due_to_you: Decimal
    you_owe: list[FriendBalance]
    owed_to_you: list[FriendBalance]
    my_expenses: list[ExpenseOut]
    friends: list[UserOut]


class FriendPageOut(BaseModel):
    friend: UserOut
    balance: Decimal  # positive => they owe you; negative => you owe them
    you_owe: Decimal
    they_owe_you: Decimal
    expenses: list[ExpenseOut]
    settlements: list["SettlementOut"]


class SettlementCreate(BaseModel):
    to_user_id: int
    amount: Decimal = Field(gt=0)
    note: Optional[str] = None

    @field_validator("amount")
    @classmethod
    def quantize(cls, v: Decimal) -> Decimal:
        return v.quantize(Decimal("0.01"))


class SettlementOut(ORMModel):
    id: int
    from_user: UserOut
    to_user: UserOut
    amount: Decimal
    note: Optional[str]
    created_at: datetime


FriendPageOut.model_rebuild()
