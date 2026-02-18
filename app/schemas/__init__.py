"""
Pydantic v2 schemas for request/response validation.
"""
from pydantic import BaseModel, EmailStr, Field, field_validator
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


# ─── Enums ────────────────────────────────────────────
class VerdictType(str, Enum):
    halal = "halal"
    haram = "haram"
    makruh = "makruh"
    mubah = "mubah"
    obligatory = "obligatory"
    recommended = "recommended"
    scholarly = "scholarly"
    unknown = "unknown"


# ─── Auth ─────────────────────────────────────────────
class RegisterRequest(BaseModel):
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=32)
    password: str = Field(..., min_length=8)
    full_name: Optional[str] = None
    preferred_language: str = "en"
    preferred_madhhab: str = "General"

    @field_validator("username")
    @classmethod
    def username_alphanumeric(cls, v: str) -> str:
        if not v.replace("_", "").replace("-", "").isalnum():
            raise ValueError("Username must be alphanumeric (underscores/hyphens allowed)")
        return v.lower()


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    username: str
    role: str
    subscription: str


class UserResponse(BaseModel):
    id: str
    email: str
    username: str
    full_name: Optional[str]
    preferred_language: str
    preferred_madhhab: str
    role: str
    subscription: str
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


# ─── Citations ────────────────────────────────────────
class QuranCitation(BaseModel):
    surah: str
    ayah: str
    arabic: Optional[str] = None
    text: str
    translation_language: str = "en"


class HadithCitation(BaseModel):
    collection: str
    number: str
    narrator: Optional[str] = None
    text: str
    grade: Optional[str] = None


# ─── Questions ────────────────────────────────────────
class QuestionRequest(BaseModel):
    question_text: str = Field(..., min_length=5, max_length=1000)
    language: str = "en"
    madhhab: str = "General"
    is_waswasa: bool = False


class GuidanceResponse(BaseModel):
    id: str
    verdict: str
    verdict_type: VerdictType
    explanation: str
    category: str
    suggested_action: Optional[str] = None
    authenticity: Optional[str] = None
    quran_citation: Optional[QuranCitation] = None
    hadith_citation: Optional[HadithCitation] = None
    sources: List[str] = []
    is_scholar_verified: bool = False
    disclaimer: str = "This app provides educational guidance and is not a substitute for a qualified scholar."
    created_at: datetime

    class Config:
        from_attributes = True


class QuestionHistoryItem(BaseModel):
    id: str
    question_text: str
    verdict: Optional[str]
    verdict_type: Optional[str]
    category: Optional[str]
    is_scholar_verified: bool
    is_saved: bool
    is_waswasa: bool
    created_at: datetime

    class Config:
        from_attributes = True


# ─── Waswasa ──────────────────────────────────────────
class WaswasaRequest(BaseModel):
    thought_text: str = Field(..., min_length=5, max_length=1000)
    language: str = "en"


class WaswasaResponse(BaseModel):
    id: str
    fiqh_principle: str
    calming_verse: QuranCitation
    hadith: HadithCitation
    dhikr: str
    dhikr_translation: str
    advice: str
    steps: List[str]
    disclaimer: str = "This app provides educational guidance and is not a substitute for a qualified scholar."
    created_at: datetime

    class Config:
        from_attributes = True


# ─── Admin / Scholar ──────────────────────────────────
class ScholarVerifyRequest(BaseModel):
    question_id: str
    is_verified: bool
    scholar_note: Optional[str] = None


class RulingCreate(BaseModel):
    topic: str
    keywords: List[str]
    category: str
    verdict: str
    explanation: str
    quran_citation: Optional[Dict[str, Any]] = None
    hadith_citation: Optional[Dict[str, Any]] = None
    sources: List[str] = []
    madhhab_notes: Dict[str, str] = {}


# ─── Pagination ───────────────────────────────────────
class PaginatedResponse(BaseModel):
    items: List[Any]
    total: int
    page: int
    per_page: int
    pages: int
