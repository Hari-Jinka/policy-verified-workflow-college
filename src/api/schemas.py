from typing import Literal

from pydantic import BaseModel, Field


class RequestIn(BaseModel):
    text: str = Field(min_length=10, max_length=1000)
    service: str | None = None


class DecisionIn(BaseModel):
    note: str = Field(min_length=3, max_length=500)


class TaskDecisionIn(BaseModel):
    decision: Literal["approve", "reject"]
    note: str = Field(default="", max_length=500)


class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=40, pattern=r"^[A-Za-z0-9_.-]+$")
    name: str = Field(min_length=2, max_length=80)
    password: str = Field(min_length=8, max_length=100)
    roll_no: str | None = Field(default=None, max_length=40)


class LoginIn(BaseModel):
    username: str = Field(max_length=60)
    password: str = Field(max_length=100)


class StaffIn(RegisterIn):
    role: str


class ActiveIn(BaseModel):
    active: bool


class PolicyIn(BaseModel):
    service: str
    rules: list[dict]
    note: str = Field(default="", max_length=500)
    label: str | None = Field(default=None, max_length=60)


class NoticeIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    body: str = Field(default="", max_length=2000)
