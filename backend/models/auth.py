import re
from pydantic import BaseModel, Field, field_validator
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
class RegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(default="", max_length=80)
    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        value=value.strip().lower()
        if not _EMAIL.fullmatch(value): raise ValueError("Enter a valid email address.")
        return value
    @field_validator("display_name")
    @classmethod
    def clean_name(cls, value): return value.strip()
class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)
    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        value=value.strip().lower()
        if not _EMAIL.fullmatch(value): raise ValueError("Enter a valid email address.")
        return value
