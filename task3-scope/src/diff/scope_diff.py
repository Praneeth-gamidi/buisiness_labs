import re

from config import settings
from models import ScopeDiffItem, ScopeDiffResult, ScopeItem, ScopeRecord

_WORD_RE = re.compile(r"[a-z0-9]{2,}")


def _token_jaccard(a: str, b: str) -> float:
    ta = set(_WORD_RE.findall(a.lower()))
    tb = set(_WORD_RE.findall(b.lower()))
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


class ScopeDiffAnalyzer:
    """Computes what changed, what is new, what was removed, and what falls outside agreed scope."""

    def compute_diff(
        self,
        previous: ScopeRecord,
        current: ScopeRecord,
    ) -> ScopeDiffResult:
        rate_low, rate_high, _ = settings.get_rates()
        mid_rate = (rate_low + rate_high) / 2.0

        prev_items = list(previous.scope_items)
        curr_items = list(current.scope_items)
        matched_prev_indices: set[int] = set()

        changed_items: list[ScopeDiffItem] = []
        new_items: list[ScopeDiffItem] = []
        removed_items: list[ScopeDiffItem] = []
        out_of_scope_items: list[ScopeDiffItem] = []
        extra_quote = 0.0

        for curr in curr_items:
            best_idx = -1
            best_sim = 0.0
            for idx, prev in enumerate(prev_items):
                if idx in matched_prev_indices:
                    continue
                sim = max(
                    _token_jaccard(curr.title, prev.title),
                    _token_jaccard(
                        f"{curr.title} {curr.description}",
                        f"{prev.title} {prev.description}",
                    ),
                )
                if sim > best_sim:
                    best_sim = sim
                    best_idx = idx

            if best_idx >= 0 and best_sim >= 0.35:
                matched_prev_indices.add(best_idx)
                prev = prev_items[best_idx]
                delta_low = curr.hours_low - prev.hours_low
                delta_high = curr.hours_high - prev.hours_high
                if (
                    delta_low != 0
                    or delta_high != 0
                    or curr.implementation_type != prev.implementation_type
                    or curr.description.strip() != prev.description.strip()
                ):
                    extra_cost = max(0.0, ((delta_low + delta_high) / 2.0) * mid_rate)
                    changed_items.append(
                        ScopeDiffItem(
                            title=curr.title,
                            change_type="changed",
                            details=(
                                f"Updated from '{prev.title}' ({prev.hours_low}-{prev.hours_high}h) "
                                f"to ({curr.hours_low}-{curr.hours_high}h)"
                            ),
                            hours_delta_low=delta_low,
                            hours_delta_high=delta_high,
                            extra_cost_estimate=round(extra_cost, 2),
                        )
                    )
                    if previous.is_approved and extra_cost > 0:
                        extra_quote += extra_cost
            else:
                # Newly requested item in follow-up meeting
                mid_hours = (curr.hours_low + curr.hours_high) / 2.0
                est_cost = round(mid_hours * mid_rate, 2)
                if previous.is_approved:
                    # Baseline scope was already agreed -> treat additions as out-of-scope change order
                    out_of_scope_items.append(
                        ScopeDiffItem(
                            title=curr.title,
                            change_type="out_of_scope",
                            details=f"Added after approved v{previous.version} scope — quote as change order.",
                            hours_delta_low=curr.hours_low,
                            hours_delta_high=curr.hours_high,
                            extra_cost_estimate=est_cost,
                        )
                    )
                    extra_quote += est_cost
                else:
                    new_items.append(
                        ScopeDiffItem(
                            title=curr.title,
                            change_type="new",
                            details=f"New item added in follow-up meeting ({curr.hours_low}-{curr.hours_high}h).",
                            hours_delta_low=curr.hours_low,
                            hours_delta_high=curr.hours_high,
                            extra_cost_estimate=est_cost,
                        )
                    )

        for idx, prev in enumerate(prev_items):
            if idx not in matched_prev_indices:
                removed_items.append(
                    ScopeDiffItem(
                        title=prev.title,
                        change_type="removed",
                        details=f"Dropped from v{previous.version} ({prev.hours_low}-{prev.hours_high}h).",
                        hours_delta_low=-prev.hours_low,
                        hours_delta_high=-prev.hours_high,
                        extra_cost_estimate=0.0,
                    )
                )

        return ScopeDiffResult(
            previous_scope_id=previous.id,
            current_scope_id=current.id,
            changed_items=changed_items,
            new_items=new_items,
            removed_items=removed_items,
            out_of_scope_items=out_of_scope_items,
            extra_quote=round(extra_quote, 2),
        )
