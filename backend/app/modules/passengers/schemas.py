import re
import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, field_validator

Gender = Literal["female", "male", "other", "undisclosed"]
PHONE_RE = re.compile(r"^(\+91)?[6-9]\d{9}$")


class UserCreate(BaseModel):
    full_name: str
    email: EmailStr
    phone: str
    gender: Gender
    password: str

    @field_validator("full_name")
    @classmethod
    def _name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Enter your full name.")
        return value

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("phone")
    @classmethod
    def _phone(cls, value: str) -> str:
        cleaned = re.sub(r"[\s-]", "", value)
        if not PHONE_RE.match(cleaned):
            raise ValueError("Enter a 10-digit mobile number.")
        return cleaned

    @field_validator("password")
    @classmethod
    def _password(cls, value: str) -> str:
        if len(value) < 8 or not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
            raise ValueError("Use at least 8 characters with a letter and a number.")
        return value


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    phone: str
    gender: Gender
    verification_status: str
