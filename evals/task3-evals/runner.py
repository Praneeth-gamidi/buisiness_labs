import asyncio
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "task3-scope" / "src"))
sys.path.insert(0, str(ROOT / "evals"))

from agents.orchestrator import ScopePipelineOrchestrator  # noqa: E402
from common.models import EvalCaseResult, ModelComparisonSummary  # noqa: E402
from common.runner import print_summary, save_summary  # noqa: E402
from config import settings  # noqa: E402
from db.repository import ScopeRepository  # noqa: E402


async def fake_brain_search(query: str):
    low = query.lower()
    builtin_keywords = [
        "domain", "stripe", "phone", "recaptcha", "priority", "featured",
        "coupon", "promo", "gdpr", "review", "blog", "recurring event", "export", "csv",
    ]
    if any(k in low for k in builtin_keywords) and "migrate" not in low:
        return True, [
            {
                "url": "https://support.brilliantdirectories.com/solutions/builtin",
                "title": "Built-in Admin Feature",
                "snippet": "Available natively via Admin Settings.",
                "score": 0.89,
            }
        ]
    return True, []


async def run_eval() -> ModelComparisonSummary:
    cases_path = Path(__file__).parent / "cases.json"
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    provider = settings.get_active_provider()
    mode = "live_claude" if provider == "anthropic" else ("live_groq" if provider == "groq" else "offline_deterministic")

    results: list[EvalCaseResult] = []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        repo = ScopeRepository(sqlite_path=Path(tmp) / "eval_scope.db")
        repo.use_postgres = False
        repo.pg = None
        await repo.init()

        orchestrator = ScopePipelineOrchestrator(repo=repo)
        if mode == "offline_deterministic":
            for agent in (
                orchestrator.chunker,
                orchestrator.questioner,
                orchestrator.checker,
                orchestrator.scoper,
                orchestrator.estimator,
            ):
                agent.client = None
                agent.groq_api_key = ""

        with patch.object(orchestrator.checker, "_query_brain", side_effect=fake_brain_search):
            for c in cases:
                start = time.perf_counter()
                trace = await orchestrator.process_meeting(
                    meeting_id=c["id"],
                    transcript=c["transcript"],
                    client_name="EvalClient",
                )
                latency = int((time.perf_counter() - start) * 1000)

                has_builtin = any(
                    item.implementation_type == "built_in_config"
                    for item in trace.scope.scope_items
                )
                has_questions = len(trace.scope.clarifying_questions) > 0
                builtin_ok = has_builtin == c["expectBuiltIn"]
                q_ok = (has_questions == c["expectQuestions"]) if c["expectQuestions"] else True
                passed = builtin_ok and q_ok and trace.scope.total_hours_low > 0

                results.append(
                    EvalCaseResult(
                        case_id=c["id"],
                        model_id=(
                            orchestrator.scoper.client and "claude-sonnet-5-5"
                            or ("llama-3.3-70b-versatile" if mode == "live_groq" else "deterministic-agents")
                        ),
                        passed=passed,
                        score=1.0 if passed else 0.0,
                        latency_ms=latency,
                        cost_inr=0.0,
                        details=f"items={len(trace.scope.scope_items)}, builtin={has_builtin}",
                    )
                )

    passed_count = sum(1 for r in results if r.passed)
    summary = ModelComparisonSummary(
        task_name="task3-scope",
        model_id=results[0].model_id if results else "unknown",
        mode=mode,
        total_cases=len(results),
        passed_cases=passed_count,
        pass_rate=round(passed_count / max(1, len(results)), 4),
        avg_score=round(sum(r.score for r in results) / max(1, len(results)), 4),
        avg_latency_ms=round(sum(r.latency_ms for r in results) / max(1, len(results)), 2),
        total_cost_inr=round(sum(r.cost_inr for r in results), 4),
        results=results,
    )
    print_summary(summary)
    save_summary(summary, ROOT / "evals" / "results" / "task3_eval.json")
    return summary


if __name__ == "__main__":
    asyncio.run(run_eval())
