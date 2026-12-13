from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException

from agents.orchestrator import ScopePipelineOrchestrator
from config import settings
from db.repository import scope_repo
from models import FollowUpMeetingRequest, ProcessMeetingRequest, ScopeDiffResult, ScopeRecord

router = APIRouter()
orchestrator = ScopePipelineOrchestrator()


@router.get("/sample-transcripts")
async def list_sample_transcripts() -> list[dict[str, str]]:
    """List bundled role-played client meeting transcripts."""
    t_dir = settings.base_dir / "data" / "transcripts"
    if not t_dir.exists():
        return []
    out: list[dict[str, str]] = []
    for path in sorted(t_dir.glob("*.txt")):
        out.append({"filename": path.name, "transcript": path.read_text(encoding="utf-8")})
    return out


@router.post("/process-meeting")
async def process_meeting(request: ProcessMeetingRequest) -> dict[str, Any]:
    """Run the 5-agent scoping team on a meeting transcript."""
    trace = await orchestrator.process_meeting(
        meeting_id=request.meeting_id,
        transcript=request.transcript,
        client_name=request.client_name,
    )
    return {
        "trace_id": trace.trace_id,
        "handoffs": trace.handoffs,
        "scope": trace.scope.model_dump(),
        "diff": trace.diff.model_dump() if trace.diff else None,
    }


@router.post("/meetings/{meeting_id}/diff")
async def process_followup_meeting(
    meeting_id: str,
    request: FollowUpMeetingRequest,
) -> dict[str, Any]:
    """Process a follow-up meeting transcript and compute scope diff against the previous version."""
    previous = await scope_repo.get_latest_scope_for_meeting(meeting_id)
    if not previous:
        raise HTTPException(
            status_code=404,
            detail=f"No existing scope found for meeting_id '{meeting_id}'. Process initial meeting first.",
        )

    trace = await orchestrator.process_meeting(
        meeting_id=meeting_id,
        transcript=request.transcript,
    )
    return {
        "trace_id": trace.trace_id,
        "handoffs": trace.handoffs,
        "scope": trace.scope.model_dump(),
        "diff": trace.diff.model_dump() if trace.diff else None,
    }


@router.get("/scopes", response_model=list[ScopeRecord])
async def list_scopes() -> list[ScopeRecord]:
    return await scope_repo.list_scopes()


@router.get("/scopes/{scope_id}", response_model=ScopeRecord)
async def get_scope(scope_id: int) -> ScopeRecord:
    scope = await scope_repo.get_scope(scope_id)
    if not scope:
        raise HTTPException(status_code=404, detail="Scope not found")
    return scope


@router.get("/scopes/{scope_id}/diff", response_model=ScopeDiffResult)
async def get_scope_diff(scope_id: int) -> ScopeDiffResult:
    diff = await scope_repo.get_diff_for_scope(scope_id)
    if not diff:
        raise HTTPException(status_code=404, detail="No diff recorded for this scope version")
    return diff


@router.post("/scopes/{scope_id}/approve", response_model=ScopeRecord)
async def approve_scope(scope_id: int) -> ScopeRecord:
    scope = await scope_repo.approve_scope(scope_id)
    if not scope:
        raise HTTPException(status_code=404, detail="Scope not found")
    return scope


@router.get("/scopes/{scope_id}/export")
async def export_proposal(scope_id: int) -> dict[str, Any]:
    """Export client-ready proposal ONLY after human approval."""
    scope = await scope_repo.get_scope(scope_id)
    if not scope:
        raise HTTPException(status_code=404, detail="Scope not found")
    if not scope.is_approved:
        raise HTTPException(
            status_code=403,
            detail="Human approval required before anything reaches the client.",
        )
    return {
        "scope_id": scope.id,
        "meeting_id": scope.meeting_id,
        "version": scope.version,
        "total_hours": f"{scope.total_hours_low}-{scope.total_hours_high}",
        "total_price": f"${scope.total_price_low:,.2f}-${scope.total_price_high:,.2f}",
        "proposal_markdown": scope.proposal_markdown,
    }
