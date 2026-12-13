from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import select

from db.connection import db
from db.schema import UnansweredQuestion


@dataclass
class ExpertTask:
    id: int
    question: str
    created_at: str
    resolved: bool


class ExpertQueue:
    async def add(self, question: str) -> ExpertTask:
        """Add an unanswered question to the expert queue."""
        async with db.session() as session:
            task = UnansweredQuestion(
                question=question,
                created_at=datetime.now(timezone.utc).isoformat(),
                resolved=False,
            )
            session.add(task)
            await session.flush()
            await session.refresh(task)

            return ExpertTask(
                id=task.id,
                question=task.question,
                created_at=task.created_at,
                resolved=task.resolved,
            )

    async def get_all(self, resolved: bool | None = None) -> list[ExpertTask]:
        """Get all expert tasks, optionally filtered by resolved status."""
        async with db.session() as session:
            query = select(UnansweredQuestion)

            if resolved is not None:
                query = query.where(UnansweredQuestion.resolved == resolved)

            query = query.order_by(UnansweredQuestion.created_at.desc())

            result = await session.execute(query)
            questions = result.scalars().all()

            return [
                ExpertTask(
                    id=q.id,
                    question=q.question,
                    created_at=q.created_at,
                    resolved=q.resolved,
                )
                for q in questions
            ]

    async def get_by_id(self, task_id: int) -> ExpertTask | None:
        """Get a specific expert task by ID."""
        async with db.session() as session:
            result = await session.execute(select(UnansweredQuestion).where(UnansweredQuestion.id == task_id))
            question = result.scalar_one_or_none()

            if not question:
                return None

            return ExpertTask(
                id=question.id,
                question=question.question,
                created_at=question.created_at,
                resolved=question.resolved,
            )

    async def mark_resolved(self, task_id: int) -> bool:
        """Mark a task as resolved."""
        async with db.session() as session:
            result = await session.execute(select(UnansweredQuestion).where(UnansweredQuestion.id == task_id))
            question = result.scalar_one_or_none()

            if not question:
                return False

            question.resolved = True
            return True
