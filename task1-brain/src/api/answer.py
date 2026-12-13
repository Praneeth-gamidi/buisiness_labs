from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from answers import Answer, AnswerGenerator
from api.auth import verify_api_key

router = APIRouter(dependencies=[Depends(verify_api_key)])
answer_generator = AnswerGenerator()


class AnswerRequest(BaseModel):
    question: str = Field(..., min_length=1, description="User's question")
    conversation_history: list[dict[str, str]] = Field(
        default_factory=list,
        description="Optional conversation history",
    )


class CitationResponse(BaseModel):
    url: str
    title: str
    relevance: float


class AnswerResponse(BaseModel):
    answer: str
    citations: list[CitationResponse]
    confidence: float
    is_from_expert: bool = False
    expert_task_id: int | None = None


@router.post("/answer", response_model=AnswerResponse)
async def answer(request: AnswerRequest) -> AnswerResponse:
    """Get a grounded answer to a question with citations."""
    result: Answer = await answer_generator.generate(
        request.question,
        request.conversation_history,
    )

    return AnswerResponse(
        answer=result.text,
        citations=[
            CitationResponse(
                url=c.url,
                title=c.title,
                relevance=c.relevance,
            )
            for c in result.citations
        ],
        confidence=result.confidence,
        is_from_expert=result.is_from_expert,
        expert_task_id=result.expert_task_id,
    )
