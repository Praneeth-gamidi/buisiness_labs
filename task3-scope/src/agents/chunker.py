import re

from agents.base import BaseAgent
from models import ChunkingOutput, ExtractedRequirement
from prompts_loader import load_prompt

_REQUEST_HINTS = re.compile(
    r"\b(need|want|would like|should|must|can we|make sure|add|build|change|update|enable|hide|fix|replace|integrate|connect|migrate|remove|drop|cancel)\b",
    re.IGNORECASE,
)
_VAGUE_HINTS = re.compile(
    r"\b(better|faster|nicer|modern|clean|improve|easier|smart|ai|optimize|smoother)\b",
    re.IGNORECASE,
)


def split_transcript_chunks(transcript: str, max_chars: int = 4500) -> list[str]:
    """Split long transcripts along line/speaker boundaries with light overlap."""
    lines = [ln.strip() for ln in transcript.splitlines() if ln.strip()]
    if not lines:
        return [transcript]

    chunks: list[str] = []
    current: list[str] = []
    current_len = 0

    for line in lines:
        if current and current_len + len(line) + 1 > max_chars:
            chunks.append("\n".join(current))
            # Keep last 2 lines as overlap for speaker continuity
            current = current[-2:]
            current_len = sum(len(x) + 1 for x in current)
        current.append(line)
        current_len += len(line) + 1

    if current:
        chunks.append("\n".join(current))
    return chunks


def _categorize(text: str) -> str:
    low = text.lower()
    if any(k in low for k in ("search", "filter", "grid", "autocomplete", "zip")):
        return "search"
    if any(k in low for k in ("stripe", "paypal", "payment", "refund", "invoice", "billing", "coupon")):
        return "payments"
    if any(k in low for k in ("login", "sso", "okta", "privacy", "phone", "captcha", "permission")):
        return "auth"
    if any(k in low for k in ("design", "layout", "header", "mobile", "theme", "profile", "badge")):
        return "design"
    if any(k in low for k in ("webhook", "api", "zapier", "hubspot", "crm", "calendar")):
        return "integration"
    if any(k in low for k in ("import", "export", "csv", "migrat")):
        return "migration"
    return "other"


class TranscriptChunkerAgent(BaseAgent):
    name = "chunker"

    async def run(self, transcript: str) -> ChunkingOutput:
        chunks = split_transcript_chunks(transcript)
        all_reqs: list[ExtractedRequirement] = []
        seen_titles: set[str] = set()
        tmpl = load_prompt("v1_chunk")

        for chunk in chunks:
            prompt = tmpl.render(transcript_chunk=chunk)
            parsed = await self.call_claude_json(
                role="chunk",
                prompt_version=tmpl.version,
                prompt_text=prompt,
                schema=ChunkingOutput,
            )
            reqs = parsed.requirements if parsed else self._heuristic_extract(chunk)
            for req in reqs:
                norm = req.title.lower().strip()
                if norm not in seen_titles:
                    seen_titles.add(norm)
                    idx = len(all_reqs) + 1
                    all_reqs.append(req.model_copy(update={"id": f"REQ-{idx}"}))

        return ChunkingOutput(chunk_count=len(chunks), requirements=all_reqs)

    def _heuristic_extract(self, chunk: str) -> list[ExtractedRequirement]:
        reqs: list[ExtractedRequirement] = []
        for raw_line in chunk.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            # Prefer client lines if speaker labels are present
            speaker_low = line.lower()
            if speaker_low.startswith("consultant:") or speaker_low.startswith("developer:"):
                continue

            clean_line = re.sub(r"^[A-Za-z0-9 _-]+:\s*", "", line)
            for sentence in re.split(r"(?<=[.!?])\s+", clean_line):
                sent = sentence.strip()
                if len(sent) < 15:
                    continue
                if _REQUEST_HINTS.search(sent):
                    ambiguity = "vague" if _VAGUE_HINTS.search(sent) else "clear"
                    words = [w for w in re.findall(r"[A-Za-z0-9-]+", sent) if len(w) > 2]
                    title = " ".join(words[:7]).strip().capitalize() or sent[:50]
                    reqs.append(
                        ExtractedRequirement(
                            id=f"REQ-{len(reqs) + 1}",
                            title=title,
                            description=sent,
                            source_quote=sent[:180],
                            ambiguity_level=ambiguity,  # type: ignore[arg-type]
                            category=_categorize(sent),
                        )
                    )
        if not reqs:
            reqs.append(
                ExtractedRequirement(
                    id="REQ-1",
                    title="General site improvements",
                    description=chunk[:240],
                    source_quote=chunk[:140],
                    ambiguity_level="vague",
                    category=_categorize(chunk),
                )
            )
        return reqs
