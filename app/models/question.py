"""Question model — stores user queries and AI responses."""
from sqlalchemy import Column, String, Text, Boolean, DateTime, ForeignKey, JSON, Enum as SAEnum
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid
import enum
from app.database.base import Base


class VerdictType(str, enum.Enum):
    halal = "halal"
    haram = "haram"
    makruh = "makruh"
    mubah = "mubah"
    obligatory = "obligatory"
    recommended = "recommended"
    scholarly = "scholarly"
    unknown = "unknown"


class QuestionCategory(str, enum.Enum):
    food = "food"
    finance = "finance"
    worship = "worship"
    social = "social"
    marriage = "marriage"
    ethics = "ethics"
    waswasa = "waswasa"
    other = "other"


class Question(Base):
    __tablename__ = "questions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id"), nullable=True)  # nullable for anonymous

    # Input
    question_text = Column(Text, nullable=False)
    language = Column(String(8), default="en")
    madhhab = Column(String(32), default="General")

    # AI Output
    verdict = Column(SAEnum(VerdictType), default=VerdictType.unknown)
    verdict_label = Column(String(64), nullable=True)
    explanation = Column(Text, nullable=True)
    category = Column(SAEnum(QuestionCategory), default=QuestionCategory.other)
    suggested_action = Column(Text, nullable=True)
    authenticity = Column(String(64), nullable=True)

    # Citations (stored as JSON)
    quran_citation = Column(JSON, nullable=True)
    hadith_citation = Column(JSON, nullable=True)
    sources = Column(JSON, nullable=True)        # list of strings

    # Metadata
    is_scholar_verified = Column(Boolean, default=False)
    scholar_note = Column(Text, nullable=True)
    is_saved = Column(Boolean, default=False)
    is_waswasa = Column(Boolean, default=False)
    ai_model_used = Column(String(64), nullable=True)
    processing_ms = Column(String(16), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="questions")

    def __repr__(self) -> str:
        return f"<Question {self.id[:8]} [{self.verdict}]>"
