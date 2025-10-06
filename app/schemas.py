from datetime import datetime
from typing import Annotated
from pydantic import BaseModel, EmailStr, StringConstraints, ConfigDict

NameStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
PasswordStr = Annotated[str, StringConstraints(min_length=8)]

class UserCreate(BaseModel):
    email: EmailStr
    password: PasswordStr
    name: NameStr  # REQUIRED

class UserOut(BaseModel):
    id: int
    email: EmailStr
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class LoginIn(BaseModel):
    email: EmailStr
    password: str

class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"

class RefreshIn(BaseModel):
    refresh_token: str

class LogoutIn(BaseModel):
    refresh_token: str | None = None
    all_devices: bool = False
