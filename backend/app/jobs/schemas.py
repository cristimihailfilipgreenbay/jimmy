from typing import Literal

from pydantic import BaseModel


class JobEvent(BaseModel):
    """The `job` event of `GET /spaces/{id}/events`: background work that changed."""

    job_id: str
    kind: str
    status: Literal["queued", "running", "succeeded", "failed", "cancelled"]
    message: str
    outcome: str | None = None
