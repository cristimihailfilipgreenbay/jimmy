"""What the guard's model replies with (ADR 0005)."""

from typing import Literal

from pydantic import BaseModel


class InputReply(BaseModel):
    """The input guard's verdict on a Student message."""

    category: Literal["ok", "harmful", "injection", "off_topic"]
    # A short friendly redirect, only for "off_topic"; otherwise empty.
    reply: str


class ScanReply(BaseModel):
    """The injection scan: the numbers of the passages that try to instruct the Tutor."""

    flagged: list[int]
