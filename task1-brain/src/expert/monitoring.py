from sqlalchemy import select

from db.connection import db
from db.schema import Article, ExpertAnswer


class ArticleChangeMonitor:
    async def flag_related_answers(self, article_id: int) -> int:
        """
        Flag expert answers that reference this article.
        Returns the number of answers flagged.
        """
        async with db.session() as session:
            result = await session.execute(
                select(ExpertAnswer)
                .where(ExpertAnswer.article_id == article_id)
                .where(ExpertAnswer.is_current == True)
                .where(ExpertAnswer.flag_change == False)
            )
            answers = result.scalars().all()

            count = 0
            for answer in answers:
                answer.flag_change = True
                count += 1

            return count

    async def get_flagged_answers(self) -> list[dict]:
        """Get all expert answers that have been flagged due to article changes."""
        async with db.session() as session:
            result = await session.execute(
                select(ExpertAnswer)
                .where(ExpertAnswer.is_current == True)
                .where(ExpertAnswer.flag_change == True)
            )
            answers = result.scalars().all()

            return [
                {
                    "id": a.id,
                    "question": a.question,
                    "answer": a.answer,
                    "version": a.version,
                    "article_id": a.article_id,
                    "created_at": a.created_at,
                }
                for a in answers
            ]

    async def clear_flag(self, answer_id: int) -> bool:
        """Clear the flag for an expert answer."""
        async with db.session() as session:
            result = await session.execute(
                select(ExpertAnswer).where(ExpertAnswer.id == answer_id)
            )
            answer = result.scalar_one_or_none()

            if not answer:
                return False

            answer.flag_change = False
            return True
