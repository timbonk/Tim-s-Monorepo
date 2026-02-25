from enum import StrEnum

from pydantic import BaseModel


class KeypadInputStatus(StrEnum):
    COMPLETED = "COMPLETED"
    IN_PROGRESS = "IN_PROGRESS"

class KeypadInput(BaseModel):
    name: str
    num_digits: int
    status: KeypadInputStatus
