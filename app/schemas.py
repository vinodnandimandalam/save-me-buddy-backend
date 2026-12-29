from typing import Literal

from pydantic import BaseModel, Field


class OTPRequest(BaseModel):
    phone: str = Field(min_length=8, max_length=32)


class OTPVerify(BaseModel):
    phone: str = Field(min_length=8, max_length=32)
    code: str = Field(min_length=6, max_length=6)


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
