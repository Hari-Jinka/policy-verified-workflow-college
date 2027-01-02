from pydantic import BaseModel, Field


class Step(BaseModel):
    id: str
    action: str
    actor: str
    inputs: list[str] = Field(default_factory=list)
    depends_on: list[str] = Field(default_factory=list)


class Workflow(BaseModel):
    service: str
    steps: list[Step]


class Violation(BaseModel):
    rule: str
    step: str | None = None
    message: str


class Report(BaseModel):
    valid: bool
    violations: list[Violation]
