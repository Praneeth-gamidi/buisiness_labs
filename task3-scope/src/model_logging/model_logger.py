from db.repository import scope_repo

_MODEL_PRICING_INR_PER_1M: dict[str, tuple[float, float]] = {
    "haiku": (85.0, 425.0),
    "sonnet": (255.0, 1275.0),
    "opus": (1275.0, 6375.0),
}


def estimate_cost_inr(model_id: str, prompt_tokens: int, completion_tokens: int) -> float:
    lowered = model_id.lower()
    in_rate, out_rate = _MODEL_PRICING_INR_PER_1M["sonnet"]
    for family, rates in _MODEL_PRICING_INR_PER_1M.items():
        if family in lowered:
            in_rate, out_rate = rates
            break
    cost = (prompt_tokens / 1_000_000) * in_rate + (completion_tokens / 1_000_000) * out_rate
    return round(cost, 4)


async def log_model_call(
    model_id: str,
    prompt_version: str,
    prompt_tokens: int,
    completion_tokens: int,
    latency_ms: int,
) -> float:
    cost_inr = estimate_cost_inr(model_id, prompt_tokens, completion_tokens)
    await scope_repo.log_model_call(
        task="scope",
        model_id=model_id,
        prompt_version=prompt_version,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        cost_inr=cost_inr,
        latency_ms=latency_ms,
    )
    return cost_inr
