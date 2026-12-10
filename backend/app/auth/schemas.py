from typing import Annotated

from pydantic import BaseModel, EmailStr, StringConstraints

Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]


class SignUpIn(BaseModel):
    email: EmailStr
    password: Password


class SignInIn(BaseModel):
    email: EmailStr
    # Not length-checked: a wrong password is a 401, not a validation error.
    password: str
    # "Keep me signed in on this device".
    remember: bool = True


class VerifyEmailIn(BaseModel):
    # Six digits. Anything else is a wrong code, not a validation error, so it counts
    # as an attempt like any other guess.
    code: Annotated[str, StringConstraints(strip_whitespace=True, max_length=20)]


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(BaseModel):
    email: EmailStr
    code: Annotated[str, StringConstraints(strip_whitespace=True, max_length=20)]
    new_password: Password


class ChangePasswordIn(BaseModel):
    # Not length-checked: a wrong password is a 400, not a validation error.
    current_password: str
    new_password: Password


class ChangeEmailIn(BaseModel):
    new_email: EmailStr
    password: str


class DeleteAccountIn(BaseModel):
    password: str


class ConfirmEmailChangeIn(BaseModel):
    code: Annotated[str, StringConstraints(strip_whitespace=True, max_length=20)]
