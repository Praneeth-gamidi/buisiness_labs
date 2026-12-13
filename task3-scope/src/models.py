from typing import Literal

from pydantic import BaseModel, Field


class ExtractedRequirement(BaseModel):
    id: str
    title: str
    description: str
    source_quote: str = ""
    ambiguity_level: Literal["clear", "vague"] = "clear"
    category: str = "other"


class ChunkingOutput(BaseModel):
    chunk_count: int = 1
    requirements: list[ExtractedRequirement] = Field(default_factory=list)


class ClarifyingQuestion(BaseModel):
    requirement_id: str
    question: str
    why_it_matters: str


class QuestionerOutput(BaseModel):
    questions: list[ClarifyingQuestion] = Field(default_factory=list)


class ProductCapabilityCheck(BaseModel):
    requirement_id: str
    is_built_in: bool
    solution_approach: Literal["built_in_setting", "custom_development", "hybrid"]
    brain_evidence: str
    citation_url: str = ""
    estimated_savings_note: str = ""


class CapabilityCheckOutput(BaseModel):
    brain_reachable: bool = True
    checks: list[ProductCapabilityCheck] = Field(default_factory=list)


class ScopeItem(BaseModel):
    id: str
    title: str
    description: str
    implementation_type: Literal["built_in_config", "custom_code", "hybrid"]
    hours_low: int = Field(ge=1)
    hours_high: int = Field(ge=1)
    price_low: float = 0.0
    price_high: float = 0.0
    brain_citation: str | None = None


class ScopeDraftOutput(BaseModel):
    scope_items: list[ScopeItem] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    out_of_scope: list[str] = Field(default_factory=list)


class ProposalOutput(BaseModel):
    scope_items: list[ScopeItem]
    clarifying_questions: list[ClarifyingQuestion]
    assumptions: list[str]
    out_of_scope: list[str]
    total_hours_low: int
    total_hours_high: int
    total_price_low: float
    total_price_high: float
    proposal_markdown: str


class ScopeDiffItem(BaseModel):
    title: str
    change_type: Literal["changed", "new", "removed", "out_of_scope"]
    details: str
    hours_delta_low: int = 0
    hours_delta_high: int = 0
    extra_cost_estimate: float = 0.0


class ScopeDiffResult(BaseModel):
    previous_scope_id: int
    current_scope_id: int
    changed_items: list[ScopeDiffItem] = Field(default_factory=list)
    new_items: list[ScopeDiffItem] = Field(default_factory=list)
    removed_items: list[ScopeDiffItem] = Field(default_factory=list)
    out_of_scope_items: list[ScopeDiffItem] = Field(default_factory=list)
    extra_quote: float = 0.0


class ProcessMeetingRequest(BaseModel):
    meeting_id: str = Field(..., min_length=1)
    transcript: str = Field(..., min_length=20)
    client_name: str = Field(default="Client")


class FollowUpMeetingRequest(BaseModel):
    transcript: str = Field(..., min_length=20)


class ScopeRecord(BaseModel):
    id: int
    meeting_id: str
    version: int
    transcript: str
    scope_items: list[ScopeItem]
    clarifying_questions: list[ClarifyingQuestion] = Field(default_factory=list)
    assumptions: list[str]
    out_of_scope: list[str] = Field(default_factory=list)
    proposal_markdown: str = ""
    total_hours_low: int
    total_hours_high: int
    total_price_low: float
    total_price_high: float
    is_approved: bool
    created_at: str
