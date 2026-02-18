"""Admin & Scholar dashboard routes."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List
from datetime import datetime, timedelta

from app.database.session import get_db
from app.models.question import Question
from app.models.user import User, UserRole
from app.models.ruling import Ruling
from app.schemas import ScholarVerifyRequest, RulingCreate
from app.middleware.auth import require_scholar, require_admin

router = APIRouter(prefix="/admin", tags=["Admin & Scholar"])


@router.get("/questions/unverified")
def get_unverified_questions(
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(require_scholar),
):
    """Returns questions awaiting scholar verification."""
    questions = (
        db.query(Question)
        .filter(Question.is_scholar_verified == False)
        .order_by(Question.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": q.id,
            "question_text": q.question_text,
            "verdict": q.verdict_label,
            "verdict_type": q.verdict,
            "explanation": q.explanation,
            "category": q.category,
            "quran_citation": q.quran_citation,
            "hadith_citation": q.hadith_citation,
            "sources": q.sources,
            "created_at": q.created_at,
        }
        for q in questions
    ]


@router.patch("/questions/verify")
def verify_question(
    payload: ScholarVerifyRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_scholar),
):
    """Scholar marks a question response as verified."""
    question = db.query(Question).filter(Question.id == payload.question_id).first()
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")
    question.is_scholar_verified = payload.is_verified
    question.scholar_note = payload.scholar_note
    db.commit()
    return {"success": True, "question_id": question.id, "verified": question.is_scholar_verified}


@router.get("/stats")
def get_stats(
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Admin dashboard stats."""
    total_users = db.query(User).count()
    total_questions = db.query(Question).count()
    verified_questions = db.query(Question).filter(Question.is_scholar_verified == True).count()
    waswasa_sessions = db.query(Question).filter(Question.is_waswasa == True).count()
    today = datetime.utcnow().date()
    questions_today = db.query(Question).filter(
        Question.created_at >= datetime.combine(today, datetime.min.time())
    ).count()

    # Verdict distribution
    from sqlalchemy import func
    verdict_dist = db.query(Question.verdict, func.count(Question.id)).group_by(Question.verdict).all()

    return {
        "total_users": total_users,
        "total_questions": total_questions,
        "verified_questions": verified_questions,
        "waswasa_sessions": waswasa_sessions,
        "questions_today": questions_today,
        "verification_rate": round(verified_questions / max(total_questions, 1) * 100, 1),
        "verdict_distribution": {v: c for v, c in verdict_dist},
    }


@router.post("/rulings", status_code=201)
def create_ruling(
    payload: RulingCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_scholar),
):
    """Scholar creates a curated ruling entry."""
    ruling = Ruling(**payload.model_dump())
    db.add(ruling)
    db.commit()
    db.refresh(ruling)
    return {"success": True, "ruling_id": ruling.id}


@router.get("/users")
def list_users(
    page: int = Query(1, ge=1),
    per_page: int = Query(50),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    offset = (page - 1) * per_page
    users = db.query(User).offset(offset).limit(per_page).all()
    total = db.query(User).count()
    return {
        "users": [{"id": u.id, "username": u.username, "email": u.email, "role": u.role, "subscription": u.subscription, "created_at": u.created_at} for u in users],
        "total": total,
        "page": page,
    }


@router.patch("/users/{user_id}/role")
def update_user_role(
    user_id: str,
    role: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if role not in ["user", "scholar", "admin"]:
        raise HTTPException(status_code=400, detail="Invalid role")
    user.role = role
    db.commit()
    return {"success": True}
