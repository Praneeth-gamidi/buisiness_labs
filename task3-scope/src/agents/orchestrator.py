import uuid
from dataclasses import dataclass

from agents.checker import Task1CapabilityCheckerAgent
from agents.chunker import TranscriptChunkerAgent
from agents.estimator import EstimatorAndProposalAgent
from agents.questioner import ClarifyingQuestionerAgent
from agents.scoper import ScopeWriterAgent
from db.repository import ScopeRepository, scope_repo
from diff.scope_diff import ScopeDiffAnalyzer
from handoff.protocol import AgentHandoff
from models import (
    CapabilityCheckOutput,
    ChunkingOutput,
    ProposalOutput,
    QuestionerOutput,
    ScopeDiffResult,
    ScopeDraftOutput,
    ScopeRecord,
)


@dataclass
class PipelineTrace:
    trace_id: str
    handoffs: list[dict[str, str]]
    scope: ScopeRecord
    diff: ScopeDiffResult | None = None


class ScopePipelineOrchestrator:
    def __init__(
        self,
        repo: ScopeRepository | None = None,
        brain_api_url: str | None = None,
        brain_api_key: str | None = None,
    ) -> None:
        self.repo = repo or scope_repo
        self.chunker = TranscriptChunkerAgent()
        self.questioner = ClarifyingQuestionerAgent()
        self.checker = Task1CapabilityCheckerAgent(
            brain_api_url=brain_api_url,
            brain_api_key=brain_api_key,
        )
        self.scoper = ScopeWriterAgent()
        self.estimator = EstimatorAndProposalAgent()
        self.diff_analyzer = ScopeDiffAnalyzer()

    async def process_meeting(
        self,
        meeting_id: str,
        transcript: str,
        client_name: str = "Client",
    ) -> PipelineTrace:
        trace_id = str(uuid.uuid4())[:8]
        handoffs: list[dict[str, str]] = []

        # 1. TranscriptChunkerAgent -> ChunkingOutput
        chunked = await self.chunker.run(transcript)
        h1 = AgentHandoff[ChunkingOutput](
            from_agent="chunker",
            to_agent="questioner+checker",
            meeting_id=meeting_id,
            trace_id=trace_id,
            payload=chunked,
        )
        handoffs.append({"from": h1.from_agent, "to": h1.to_agent, "items": str(len(chunked.requirements))})

        # 2 & 3. ClarifyingQuestionerAgent + Task1CapabilityCheckerAgent
        questions = await self.questioner.run(h1.payload)
        checks = await self.checker.run(h1.payload)
        h2 = AgentHandoff[QuestionerOutput](
            from_agent="questioner",
            to_agent="scoper",
            meeting_id=meeting_id,
            trace_id=trace_id,
            payload=questions,
        )
        h3 = AgentHandoff[CapabilityCheckOutput](
            from_agent="checker",
            to_agent="scoper",
            meeting_id=meeting_id,
            trace_id=trace_id,
            payload=checks,
        )
        handoffs.append({"from": "checker", "to": "scoper", "brain_reachable": str(checks.brain_reachable)})

        # 4. ScopeWriterAgent -> ScopeDraftOutput
        draft = await self.scoper.run(h1.payload, h3.payload, h2.payload)
        h4 = AgentHandoff[ScopeDraftOutput](
            from_agent="scoper",
            to_agent="estimator",
            meeting_id=meeting_id,
            trace_id=trace_id,
            payload=draft,
        )
        handoffs.append({"from": h4.from_agent, "to": h4.to_agent, "items": str(len(draft.scope_items))})

        # 5. EstimatorAndProposalAgent -> ProposalOutput
        proposal: ProposalOutput = await self.estimator.run(client_name, h4.payload, h2.payload)

        previous = await self.repo.get_latest_scope_for_meeting(meeting_id)
        next_version = (previous.version + 1) if previous else 1

        saved = await self.repo.create_scope(
            meeting_id=meeting_id,
            version=next_version,
            transcript=transcript,
            scope_items=proposal.scope_items,
            clarifying_questions=proposal.clarifying_questions,
            assumptions=proposal.assumptions,
            out_of_scope=proposal.out_of_scope,
            proposal_markdown=proposal.proposal_markdown,
            total_hours_low=proposal.total_hours_low,
            total_hours_high=proposal.total_hours_high,
            total_price_low=proposal.total_price_low,
            total_price_high=proposal.total_price_high,
        )

        diff: ScopeDiffResult | None = None
        if previous is not None:
            diff = self.diff_analyzer.compute_diff(previous, saved)
            await self.repo.save_diff(diff)

        return PipelineTrace(trace_id=trace_id, handoffs=handoffs, scope=saved, diff=diff)
