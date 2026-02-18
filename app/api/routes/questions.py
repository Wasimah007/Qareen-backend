"""
Questions routes — main AI guidance endpoint.
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import Optional, List
from datetime import datetime
import uuid

from app.database.session import get_db
from app.schemas import QuestionRequest, GuidanceResponse, QuestionHistoryItem, PaginatedResponse
from app.services.ai_engine import get_guidance
from app.services.auth_service import can_ask_question, increment_question_count
from app.models.question import Question
from app.models.user import User
from app.middleware.auth import get_current_user, get_current_user_optional
from app.config import settings

router = APIRouter(prefix="/questions", tags=["Questions"])

DISCLAIMER = "This app provides educational guidance and is not a substitute for a qualified scholar."


@router.post("/ask", response_model=GuidanceResponse, status_code=status.HTTP_201_CREATED)
async def ask_question(
    payload: QuestionRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """
    Core endpoint — takes a question, returns Islamic guidance with citations.
    Works for both authenticated and anonymous users.
    Anonymous users have a daily limit too (IP-based in production).
    """
    # Check quota for authenticated free users
    if current_user and not can_ask_question(current_user, settings.free_questions_per_day):
        raise HTTPException(
            status_code=429,
            detail=f"Daily limit of {settings.free_questions_per_day} questions reached. Upgrade to Premium for unlimited access.",
        )

    # Get AI guidance
    try:
        result = await get_guidance(
            question_text=payload.question_text,
            language=payload.language,
            madhhab=payload.madhhab,
            is_waswasa=payload.is_waswasa,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI service error: {str(e)}")

    # Persist to DB
    question = Question(
        id=str(uuid.uuid4()),
        user_id=current_user.id if current_user else None,
        question_text=payload.question_text,
        language=payload.language,
        madhhab=payload.madhhab,
        verdict=result.get("verdict_type", "unknown"),
        verdict_label=result.get("verdict", "Unknown"),
        explanation=result.get("explanation", ""),
        category=_map_category(result.get("category", "other")),
        suggested_action=result.get("suggested_action"),
        authenticity=result.get("authenticity"),
        quran_citation=result.get("quran_citation"),
        hadith_citation=result.get("hadith_citation"),
        sources=result.get("sources", []),
        is_waswasa=payload.is_waswasa,
        ai_model_used=result.get("ai_model"),
        processing_ms=result.get("processing_ms"),
    )
    db.add(question)

    if current_user:
        increment_question_count(db, current_user)
    else:
        db.commit()

    db.refresh(question)

    return GuidanceResponse(
        id=question.id,
        verdict=result.get("verdict", "Unknown"),
        verdict_type=result.get("verdict_type", "unknown"),
        explanation=result.get("explanation", ""),
        category=result.get("category", "General"),
        suggested_action=result.get("suggested_action"),
        authenticity=result.get("authenticity"),
        quran_citation=result.get("quran_citation"),
        hadith_citation=result.get("hadith_citation"),
        sources=result.get("sources", []),
        is_scholar_verified=False,
        disclaimer=DISCLAIMER,
        created_at=question.created_at,
    )


@router.get("/history", response_model=List[QuestionHistoryItem])
def get_history(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Returns the current user's question history."""
    offset = (page - 1) * per_page
    questions = (
        db.query(Question)
        .filter(Question.user_id == current_user.id)
        .order_by(Question.created_at.desc())
        .offset(offset)
        .limit(per_page)
        .all()
    )
    return questions


@router.get("/{question_id}", response_model=GuidanceResponse)
def get_question(
    question_id: str,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    question = db.query(Question).filter(Question.id == question_id).first()
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")
    # Only owner or admin can access
    if current_user and (question.user_id == current_user.id or current_user.role in ["admin", "scholar"]):
        pass
    elif question.user_id is None:
        pass  # Anonymous question
    else:
        raise HTTPException(status_code=403, detail="Access denied")

    return GuidanceResponse(
        id=question.id,
        verdict=question.verdict_label or question.verdict,
        verdict_type=question.verdict,
        explanation=question.explanation or "",
        category=question.category or "General",
        suggested_action=question.suggested_action,
        authenticity=question.authenticity,
        quran_citation=question.quran_citation,
        hadith_citation=question.hadith_citation,
        sources=question.sources or [],
        is_scholar_verified=question.is_scholar_verified,
        disclaimer=DISCLAIMER,
        created_at=question.created_at,
    )


@router.patch("/{question_id}/save")
def toggle_save(
    question_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    question = db.query(Question).filter(
        Question.id == question_id, Question.user_id == current_user.id
    ).first()
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")
    question.is_saved = not question.is_saved
    db.commit()
    return {"saved": question.is_saved}


def _map_category(category_str: str) -> str:
    mapping = {
        "food": "food", "finance": "finance", "worship": "worship",
        "social": "social", "marriage": "marriage", "ethics": "ethics",
        "waswasa": "waswasa",
    }
    return mapping.get(category_str.lower(), "other")
