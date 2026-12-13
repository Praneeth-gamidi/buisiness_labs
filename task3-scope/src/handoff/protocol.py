from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T", bound=BaseModel)


class AgentHandoff(BaseModel, Generic[T]):
    """Typed handoff envelope passed between Task 3 specialist agents."""

    from_agent: str
    to_agent: str
    meeting_id: str
    trace_id: str
    payload: T
    warnings: list[str] = Field(default_factory=list)
