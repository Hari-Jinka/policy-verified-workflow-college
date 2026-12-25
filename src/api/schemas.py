from pydantic import BaseModel, Field


class RequestIn(BaseModel):
    text: str = Field(min_length=10, max_length=1000)
    service: str | None = None
