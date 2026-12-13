from datetime import datetime, timezone

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import select

from db.connection import db
from db.schema import Feedback

router = APIRouter()


class FeedbackRequest(BaseModel):
    answer_id: int | None = Field(None, description="ID of the answer (if applicable)")
    rating: int = Field(..., ge=1, le=5, description="Rating from 1 to 5")
    comment: str = Field(default="", description="Optional comment")


class FeedbackResponse(BaseModel):
    message: str


@router.post("/feedback", response_model=FeedbackResponse)
async def submit_feedback(request: FeedbackRequest) -> FeedbackResponse:
    """Submit feedback on an answer."""
    async with db.session() as session:
        feedback = Feedback(
            answer_id=request.answer_id,
            rating=request.rating,
            comment=request.comment,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        session.add(feedback)

    return FeedbackResponse(message="Feedback recorded")
