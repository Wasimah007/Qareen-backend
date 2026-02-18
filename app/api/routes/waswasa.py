"""Waswasa counter tool — gentle support for intrusive religious thoughts."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import Optional
from datetime import datetime
import uuid

from app.database.session import get_db
from app.schemas import WaswasaRequest, WaswasaResponse
from app.services.ai_engine import get_guidance
from app.models.question import Question
from app.models.user import User
from app.middleware.auth import get_current_user_optional
from app.services.auth_service import increment_question_count

router = APIRouter(prefix="/waswasa", tags=["Waswasa"])

DISCLAIMER = "This app provides educational guidance and is not a substitute for a qualified scholar."


@router.post("/calm", response_model=WaswasaResponse, status_code=201)
async def get_waswasa_support(
    payload: WaswasaRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """Returns calming Islamic guidance specifically for waswasa / intrusive thoughts."""
    result = await get_guidance(
        question_text=payload.thought_text,
        language=payload.language,
        is_waswasa=True,
    )

    # Persist as a waswasa question
    question = Question(
        id=str(uuid.uuid4()),
        user_id=current_user.id if current_user else None,
        question_text=payload.thought_text,
        language=payload.language,
        is_waswasa=True,
        verdict="mubah",
        category="waswasa",
        explanation=result.get("advice", ""),
        quran_citation=result.get("calming_verse"),
        hadith_citation=result.get("hadith"),
    )
    db.add(question)
    if current_user:
        increment_question_count(db, current_user)
    else:
        db.commit()
    db.refresh(question)

    return WaswasaResponse(
        id=question.id,
        fiqh_principle=result.get("fiqh_principle", "Al-yaqeen la yazulu bil-shakk — Certainty is not removed by doubt."),
        calming_verse=result.get("calming_verse", {}),
        hadith=result.get("hadith", {}),
        dhikr=result.get("dhikr", "أَعُوذُ بِاللَّهِ مِنَ الشَّيْطَانِ الرَّجِيمِ"),
        dhikr_translation=result.get("dhikr_translation", "I seek refuge in Allah from the accursed Shaytan"),
        advice=result.get("advice", ""),
        steps=result.get("steps", []),
        disclaimer=DISCLAIMER,
        created_at=question.created_at,
    )
