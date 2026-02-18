"""Ruling model — curated rulings by scholars."""
from sqlalchemy import Column, String, Text, Boolean, DateTime, JSON
from datetime import datetime
import uuid
from app.database.base import Base


class Ruling(Base):
    __tablename__ = "rulings"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    topic = Column(String(256), nullable=False, index=True)
    keywords = Column(JSON, default=list)           # list of search keywords
    category = Column(String(64), nullable=True)
    verdict = Column(String(32), nullable=False)
    explanation = Column(Text, nullable=False)
    quran_citation = Column(JSON, nullable=True)
    hadith_citation = Column(JSON, nullable=True)
    sources = Column(JSON, default=list)
    madhhab_notes = Column(JSON, default=dict)      # {hanafi: "...", maliki: "..."}
    is_verified = Column(Boolean, default=True)
    created_by = Column(String(64), default="system")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
