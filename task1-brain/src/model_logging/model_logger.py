from datetime import datetime, timezone

from sqlalchemy import func, select

from db.connection import db
from db.schema import ModelCall

# Approximate cost per 1M tokens in INR (1 USD ~ 85 INR)
_MODEL_PRICING_INR_PER_1M: dict[str, tuple[float, float]] = {
    "haiku": (85.0, 425.0),
    "sonnet": (255.0, 1275.0),
    "opus": (1275.0, 6375.0),
}


def estimate_cost_inr(model_id: str, prompt_tokens: int, completion_tokens: int) -> float:
    """Estimate call cost in INR from model family and token usage."""
    lowered = model_id.lower()
    input_rate, output_rate = _MODEL_PRICING_INR_PER_1M["sonnet"]
    for family, rates in _MODEL_PRICING_INR_PER_1M.items():
        if family in lowered:
            input_rate, output_rate = rates
            break

    cost = (prompt_tokens / 1_000_000) * input_rate + (completion_tokens / 1_000_000) * output_rate
    return round(cost, 4)


class ModelLogger:
    """Records token usage, cost in INR, and latency for every model call."""

    async def log(
        self,
        task: str,
        model_id: str,
        prompt_version: str,
        prompt_tokens: int,
        completion_tokens: int,
        latency_ms: int,
    ) -> float:
        cost_inr = estimate_cost_inr(model_id, prompt_tokens, completion_tokens)
        try:
            async with db.session() as session:
                entry = ModelCall(
                    task=task,
                    model_id=model_id,
                    prompt_version=prompt_version,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    cost_inr=cost_inr,
                    latency_ms=latency_ms,
                    created_at=datetime.now(timezone.utc).isoformat(),
                )
                session.add(entry)
        except Exception:
            # Never crash core request flow if telemetry DB write fails
            pass
        return cost_inr

    async def get_summary(self, task: str = "brain") -> dict[str, float | int]:
        """Return aggregated call count, total cost INR, and average latency ms."""
        async with db.session() as session:
            result = await session.execute(
                select(
                    func.count(ModelCall.id),
                    func.coalesce(func.sum(ModelCall.cost_inr), 0.0),
                    func.coalesce(func.avg(ModelCall.latency_ms), 0.0),
                    func.coalesce(func.sum(ModelCall.prompt_tokens), 0),
                    func.coalesce(func.sum(ModelCall.completion_tokens), 0),
                ).where(ModelCall.task == task)
            )
            row = result.one()
            return {
                "total_calls": int(row[0] or 0),
                "total_cost_inr": round(float(row[1] or 0.0), 4),
                "avg_latency_ms": round(float(row[2] or 0.0), 1),
                "total_prompt_tokens": int(row[3] or 0),
                "total_completion_tokens": int(row[4] or 0),
            }


model_logger = ModelLogger()
