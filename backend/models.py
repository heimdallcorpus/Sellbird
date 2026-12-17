"""Pydantic request/response schemas."""
from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List
from datetime import datetime


# ---- Auth ----
class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)
    name: Optional[str] = None


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    id: int
    email: str
    name: Optional[str] = None

    class Config:
        from_attributes = True


# ---- Listings ----
class ListingBase(BaseModel):
    name: Optional[str] = None
    purpose: str = "listing-page"
    style: str = "slow-push"
    music_bed: str = "ambient"
    use_viral_audio: bool = False


class ListingCreate(ListingBase):
    pass


class ListingOut(ListingBase):
    id: int
    photo_count: int = 0
    created_at: str

    class Config:
        from_attributes = True


# ---- Photos ----
class PhotoOut(BaseModel):
    id: int
    filename: str
    url: str

    class Config:
        from_attributes = True


# ---- Render jobs ----
class RenderRequest(BaseModel):
    listing_id: int
    tier: str = "free"


class RenderJobOut(BaseModel):
    id: int
    status: str
    tier: str
    output_url: Optional[str] = None
    error: Optional[str] = None
    created_at: str

    class Config:
        from_attributes = True


# ---- Payments ----
class PaymentRequest(BaseModel):
    listing_id: int
    amount_ngn: int = 10000


class PaymentOut(BaseModel):
    id: int
    status: str
    amount_ngn: int
    test_mode: bool
    reference: Optional[str] = None

    class Config:
        from_attributes = True


# ---- Inquiry ----
class InquiryCreate(BaseModel):
    name: str
    business: Optional[str] = None
    email: EmailStr
    phone: Optional[str] = None
    problem: str
    solution: Optional[str] = None
    volume: Optional[str] = None


class InquiryOut(BaseModel):
    id: int
    created_at: str

    class Config:
        from_attributes = True
