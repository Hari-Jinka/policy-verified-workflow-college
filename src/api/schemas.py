from pydantic import BaseModel, Field


class RequestIn(BaseModel):
    text: str = Field(min_length=10, max_length=1000)
    service: str | None = None
    requester: str | None = Field(default=None, max_length=60)


class DecisionIn(BaseModel):
    note: str = Field(min_length=3, max_length=500)
    officer: str | None = Field(default=None, max_length=60)
