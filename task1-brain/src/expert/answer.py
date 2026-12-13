from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import select

from db.connection import db
from db.schema import ExpertAnswer


@dataclass
class ExpertAnswerData:
    id: int
    question: str
    answer: str
    version: int
    article_id: int | None
    created_at: str
    is_current: bool
    flag_change: bool


class ExpertAnswerManager:
    async def add(
        self,
        question: str,
        answer: str,
        article_id: int | None = None,
    ) -> ExpertAnswerData:
        """Add a new expert answer."""
        async with db.session() as session:
            # Get the current version for this question
            result = await session.execute(
                select(ExpertAnswer)
                .where(ExpertAnswer.question == question)
                .where(ExpertAnswer.is_current == True)
                .order_by(ExpertAnswer.version.desc())
            )
            current = result.scalar_one_or_none()

            # Increment version
            next_version = (current.version + 1) if current else 1

            # Mark previous as not current
            if current:
                current.is_current = False

            # Add new answer
            expert_answer = ExpertAnswer(
                question=question,
                answer=answer,
                version=next_version,
                article_id=article_id,
                created_at=datetime.now(timezone.utc).isoformat(),
                is_current=True,
                flag_change=False,
            )
            session.add(expert_answer)
            await session.flush()
            await session.refresh(expert_answer)

            return ExpertAnswerData(
                id=expert_answer.id,
                question=expert_answer.question,
                answer=expert_answer.answer,
                version=expert_answer.version,
                article_id=expert_answer.article_id,
                created_at=expert_answer.created_at,
                is_current=expert_answer.is_current,
                flag_change=expert_answer.flag_change,
            )

    async def get_current(self, question: str) -> ExpertAnswerData | None:
        """Get the current expert answer for a question."""
        async with db.session() as session:
            result = await session.execute(
                select(ExpertAnswer)
                .where(ExpertAnswer.question == question)
                .where(ExpertAnswer.is_current == True)
            )
            answer = result.scalar_one_or_none()

            if not answer:
                return None

            return ExpertAnswerData(
                id=answer.id,
                question=answer.question,
                answer=answer.answer,
                version=answer.version,
                article_id=answer.article_id,
                created_at=answer.created_at,
                is_current=answer.is_current,
                flag_change=answer.flag_change,
            )

    async def get_history(self, question: str) -> list[ExpertAnswerData]:
        """Get all versions of an expert answer."""
        async with db.session() as session:
            result = await session.execute(
                select(ExpertAnswer)
                .where(ExpertAnswer.question == question)
                .order_by(ExpertAnswer.version.desc())
            )
            answers = result.scalars().all()

            return [
                ExpertAnswerData(
                    id=a.id,
                    question=a.question,
                    answer=a.answer,
                    version=a.version,
                    article_id=a.article_id,
                    created_at=a.created_at,
                    is_current=a.is_current,
                    flag_change=a.flag_change,
                )
                for a in answers
            ]

    async def rollback(self, question: str, version: int) -> bool:
        """Rollback to a specific version."""
        async with db.session() as session:
            # Get the target version
            result = await session.execute(
                select(ExpertAnswer)
                .where(ExpertAnswer.question == question)
                .where(ExpertAnswer.version == version)
            )
            target = result.scalar_one_or_none()

            if not target:
                return False

            # Mark all versions as not current
            all_result = await session.execute(
                select(ExpertAnswer).where(ExpertAnswer.question == question)
            )
            for answer in all_result.scalars().all():
                answer.is_current = False

            # Mark target as current
            target.is_current = True

            return True
