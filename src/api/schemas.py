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


class BookingIn(BaseModel):
    lab_id: int
    date: str = Field(min_length=10, max_length=10)
    start: str = Field(min_length=5, max_length=5)
    end: str = Field(min_length=5, max_length=5)
    attendees: int = Field(ge=1, le=10000)
    purpose: str = Field(min_length=3, max_length=500)


class CancelIn(BaseModel):
    reason: str = Field(min_length=3, max_length=300)


class ScheduleIn(BaseModel):
    weekday: int = Field(ge=0, le=6)
    open_time: str = Field(min_length=5, max_length=5)
    close_time: str = Field(min_length=5, max_length=5)


class LabIn(BaseModel):
    code: str = Field(min_length=1, max_length=30)
    name: str = Field(min_length=2, max_length=120)
    department_id: int | None = None
    location: str | None = Field(default=None, max_length=160)
    capacity: int = Field(ge=1, le=10000)
    description: str | None = Field(default=None, max_length=1000)
    incharge_user_id: int | None = None
    max_booking_minutes: int | None = Field(default=None, ge=5, le=1440)
    facilities: list[str] = []
    schedule: list[ScheduleIn] = []


class LabPatch(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    department_id: int | None = None
    location: str | None = Field(default=None, max_length=160)
    capacity: int | None = Field(default=None, ge=1, le=10000)
    description: str | None = Field(default=None, max_length=1000)
    incharge_user_id: int | None = None
    max_booking_minutes: int | None = Field(default=None, ge=5, le=1440)
    active: bool | None = None
    facilities: list[str] | None = None
    schedule: list[ScheduleIn] | None = None


class ClosureIn(BaseModel):
    lab_id: int | None = None  # omit = every lab (admin only)
    start_date: str = Field(min_length=10, max_length=10)
    end_date: str = Field(min_length=10, max_length=10)
    reason: str = Field(min_length=3, max_length=200)
    cancel_affected: bool = False


class DepartmentIn(BaseModel):
    code: str = Field(min_length=1, max_length=20)
    name: str = Field(min_length=2, max_length=120)


class ReadIn(BaseModel):
    id: int | None = None


class UserPatch(BaseModel):
    roles: list[str] | None = None  # extra roles
    department_id: int | None = None


class ReviewIn(BaseModel):
    rules: list[dict] | None = None
    note: str = Field(default="", max_length=500)
