"""User model."""
from sqlalchemy import Column, String, Boolean, Integer, DateTime, Enum as SAEnum
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid
import enum
from app.database.base import Base


class UserRole(str, enum.Enum):
    user = "user"
    scholar = "scholar"
    admin = "admin"


class SubscriptionTier(str, enum.Enum):
    free = "free"
    premium = "premium"


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    email = Column(String(255), unique=True, nullable=False, index=True)
    username = Column(String(64), unique=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(128), nullable=True)
    preferred_language = Column(String(8), default="en")
    preferred_madhhab = Column(String(32), default="General")
    role = Column(SAEnum(UserRole), default=UserRole.user)
    subscription = Column(SAEnum(SubscriptionTier), default=SubscriptionTier.free)
    is_active = Column(Boolean, default=True)
    is_verified = Column(Boolean, default=False)
    questions_today = Column(Integer, default=0)
    questions_date = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    questions = relationship("Question", back_populates="user", lazy="dynamic")
    audit_logs = relationship("AuditLog", back_populates="user", lazy="dynamic")

    def __repr__(self) -> str:
        return f"<User {self.username} [{self.role}]>"
