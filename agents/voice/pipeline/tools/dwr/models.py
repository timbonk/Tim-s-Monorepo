from typing import Literal

from pydantic import BaseModel, Field


class DWRResult(BaseModel):
    result: Literal["yes", "no", "unclear"] = Field(
        description="Outcome of DWR: yes/no/unclear"
    )
    feedback: str | None = Field(
        default=None, description="Caller's feedback why the call is not resolved"
    )
    question_asked: bool | None = Field(
        default=False, description="Whether DWR question was asked to the user"
    )


class CSATResult(BaseModel):
    score: int | None = Field(default=None, description="CSAT score from caller (required on first call)")
    feedback: str | None = Field(default=None, description="Caller's feedback (can be added in second call)")
