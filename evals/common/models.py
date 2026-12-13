from dataclasses import dataclass, field


@dataclass
class EvalCaseResult:
    case_id: str
    model_id: str
    passed: bool
    score: float
    latency_ms: int
    cost_inr: float
    details: str = ""


@dataclass
class ModelComparisonSummary:
    task_name: str
    model_id: str
    mode: str  # "offline_deterministic" or "live_claude"
    total_cases: int
    passed_cases: int
    pass_rate: float
    avg_score: float
    avg_latency_ms: float
    total_cost_inr: float
    results: list[EvalCaseResult] = field(default_factory=list)
