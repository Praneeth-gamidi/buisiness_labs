import json
from dataclasses import asdict
from pathlib import Path

from common.models import ModelComparisonSummary


def save_summary(summary: ModelComparisonSummary, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(asdict(summary), indent=2), encoding="utf-8")


def print_summary(summary: ModelComparisonSummary) -> None:
    print(
        f"[{summary.task_name}] model={summary.model_id} mode={summary.mode} "
        f"passed={summary.passed_cases}/{summary.total_cases} ({summary.pass_rate:.1%}) "
        f"avg_score={summary.avg_score:.2f} avg_latency={summary.avg_latency_ms:.1f}ms "
        f"total_cost=INR {summary.total_cost_inr:.4f}"
    )
