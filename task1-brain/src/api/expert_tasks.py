from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from api.auth import verify_api_key
from expert import ArticleChangeMonitor, ExpertAnswerManager, ExpertQueue

router = APIRouter(dependencies=[Depends(verify_api_key)])
expert_queue = ExpertQueue()
expert_answer_manager = ExpertAnswerManager()
change_monitor = ArticleChangeMonitor()


class ExpertTaskResponse(BaseModel):
    id: int
    question: str
    created_at: str
    resolved: bool


class ExpertTasksResponse(BaseModel):
    tasks: list[ExpertTaskResponse]


class ExpertAnswerRequest(BaseModel):
    task_id: int = Field(..., description="ID of the task to answer")
    answer: str = Field(..., min_length=1, description="Expert's answer")
    article_id: int | None = Field(None, description="Optional related article ID")


class ExpertAnswerResponse(BaseModel):
    message: str
    version: int


class ExpertRollbackRequest(BaseModel):
    question: str
    version: int


class FlaggedAnswerResponse(BaseModel):
    id: int
    question: str
    answer: str
    version: int
    article_id: int | None
    created_at: str


@router.get("/expert-tasks", response_model=ExpertTasksResponse)
async def list_expert_tasks(resolved: bool | None = Query(None)) -> ExpertTasksResponse:
    """List expert tasks, optionally filtered by resolved status."""
    tasks = await expert_queue.get_all(resolved)

    return ExpertTasksResponse(
        tasks=[
            ExpertTaskResponse(
                id=t.id,
                question=t.question,
                created_at=t.created_at,
                resolved=t.resolved,
            )
            for t in tasks
        ]
    )


@router.post("/expert-tasks", response_model=ExpertAnswerResponse)
async def submit_expert_answer(request: ExpertAnswerRequest) -> ExpertAnswerResponse:
    """Submit an expert answer to a task and feed it back into memory."""
    task = await expert_queue.get_by_id(request.task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    saved = await expert_answer_manager.add(
        question=task.question,
        answer=request.answer,
        article_id=request.article_id,
    )
    await expert_queue.mark_resolved(request.task_id)

    return ExpertAnswerResponse(message="Expert answer recorded", version=saved.version)


@router.get("/expert-tasks/flagged", response_model=list[FlaggedAnswerResponse])
async def list_flagged_answers() -> list[FlaggedAnswerResponse]:
    """List expert answers flagged because their source article changed."""
    flagged = await change_monitor.get_flagged_answers()
    return [FlaggedAnswerResponse(**item) for item in flagged]


@router.post("/expert-tasks/rollback")
async def rollback_expert_answer(request: ExpertRollbackRequest) -> dict[str, str]:
    """Rollback an expert answer to a previous version."""
    ok = await expert_answer_manager.rollback(request.question, request.version)
    if not ok:
        raise HTTPException(status_code=404, detail="Target expert answer version not found")
    return {"message": f"Rolled back to version {request.version}"}
