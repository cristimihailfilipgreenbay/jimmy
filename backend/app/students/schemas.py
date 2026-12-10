import uuid

from pydantic import BaseModel


class StudentOut(BaseModel):
    id: uuid.UUID
    display_name: str | None
    email: str
    # False until the emailed code is entered; the app is closed until then.
    email_verified: bool
    # False until onboarding is finished.
    onboarded: bool

    model_config = {"from_attributes": True}
