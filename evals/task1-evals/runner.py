import asyncio
import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "task1-brain" / "src"))
sys.path.insert(0, str(ROOT / "evals"))

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine  # noqa: E402

from answers.generator import AnswerGenerator  # noqa: E402
from common.models import EvalCaseResult, ModelComparisonSummary  # noqa: E402
from common.runner import print_summary, save_summary  # noqa: E402
from db import schema as _schema  # noqa: E402, F401
from db.connection import Base, db  # noqa: E402
from db.schema import Article, Image  # noqa: E402
from retrieval.vector import VectorSearch  # noqa: E402

SEED_ARTICLES = [
    ("How to Connect a Custom Domain Name", "https://support.brilliantdirectories.com/solutions/1", "Open Settings -> Domain Manager and enter your CNAME record to connect a live custom domain.", "Screenshot showing Domain Manager screen with Save Primary Domain button."),
    ("Enabling Stripe Recurring Subscriptions", "https://support.brilliantdirectories.com/solutions/2", "Navigate to Finance -> Payment Settings and connect Stripe to enable recurring subscriptions.", ""),
    ("Search Results Grid View Layout", "https://support.brilliantdirectories.com/solutions/3", "Go to Settings -> Design Settings and toggle Search Results Layout to Grid View.", ""),
    ("Hide Member Phone Numbers", "https://support.brilliantdirectories.com/solutions/4", "Edit Membership Plan Privacy settings to hide phone numbers from logged-out visitors.", ""),
    ("Enable Google reCAPTCHA on Forms", "https://support.brilliantdirectories.com/solutions/5", "Paste your Google reCAPTCHA keys under Settings -> General Settings -> Integrations.", ""),
    ("Lead Price Per Category", "https://support.brilliantdirectories.com/solutions/6", "Configure per-category lead pricing under Leads -> Lead Management settings.", ""),
    ("Email Deliverability SPF and DKIM", "https://support.brilliantdirectories.com/solutions/7", "Add SPF and DKIM DNS records so welcome emails do not land in spam folders.", ""),
    ("Member Portfolio Video Embeds", "https://support.brilliantdirectories.com/solutions/8", "Members can embed YouTube or Vimeo video URLs in the Portfolio feature.", ""),
    ("Translating Text Labels", "https://support.brilliantdirectories.com/solutions/9", "Use Settings -> Text Labels to translate dashboard strings into any language.", ""),
    ("Export Active Members to CSV", "https://support.brilliantdirectories.com/solutions/10", "Filter active members in Search Members and click Export to CSV.", ""),
    ("Form Manager Custom Dropdowns", "https://support.brilliantdirectories.com/solutions/11", "Open Toolbox -> Form Manager to add custom dropdown fields to signup forms.", ""),
    ("Google Maps Location Autocomplete", "https://support.brilliantdirectories.com/solutions/12", "Enable Places API and Maps JavaScript API in Google Cloud for location autocomplete.", ""),
    ("Featured Listings Search Results Priority", "https://support.brilliantdirectories.com/solutions/13", "Use Search Results Priority on a Membership Plan to pin Featured listings at top.", ""),
    ("Creating Coupon Promo Codes", "https://support.brilliantdirectories.com/solutions/14", "Create percentage or fixed promo codes under Finance -> Coupon Codes.", ""),
    ("Disable Member Reviews", "https://support.brilliantdirectories.com/solutions/15", "Turn off the Reviews feature per Membership Plan or globally in Advanced Settings.", ""),
    ("Restrict Blog Publishing", "https://support.brilliantdirectories.com/solutions/16", "Uncheck Publish Blog Articles inside the Free Membership Plan permissions.", ""),
    ("GDPR Consent Checkbox on Forms", "https://support.brilliantdirectories.com/solutions/17", "Add a required GDPR consent checkbox field in Form Manager.", ""),
    ("Recurring Events Calendar", "https://support.brilliantdirectories.com/solutions/18", "Enable Recurring Events under Toolbox -> Post Settings for Events.", ""),
]


async def run_eval(model_id_override: str | None = None) -> ModelComparisonSummary:
    cases_path = Path(__file__).parent / "cases.json"
    cases = json.loads(cases_path.read_text(encoding="utf-8"))

    with tempfile.TemporaryDirectory() as tmp:
        db_file = Path(tmp) / "eval_brain.db"
        engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)
        maker = async_sessionmaker(engine, expire_on_commit=False)
        db.engine = engine
        db.async_session_maker = maker
        db.is_sqlite = True
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        vs = VectorSearch()
        async with db.session() as session:
            for idx, (title, url, content, img_desc) in enumerate(SEED_ARTICLES, start=1):
                art = Article(
                    url=url,
                    title=title,
                    content=content,
                    content_hash=f"h-{idx}",
                    is_removed=False,
                    embedding_json=json.dumps(await vs.get_embedding(f"{title}\n{content}")),
                )
                session.add(art)
                await session.flush()
                if img_desc:
                    session.add(
                        Image(
                            article_id=art.id,
                            image_url=f"https://example.com/img/{idx}.png",
                            image_hash=f"ih-{idx}",
                            position=0,
                            description=img_desc,
                        )
                    )

        gen = AnswerGenerator()
        if model_id_override:
            gen.model_id = model_id_override
        if gen.client is not None:
            mode = "live_claude"
        elif gen.provider == "groq" and gen.groq_api_key:
            mode = "live_groq"
        else:
            mode = "offline_deterministic"
            gen.client = None
            gen.groq_api_key = ""

        results: list[EvalCaseResult] = []
        for c in cases:
            start = time.perf_counter()
            ans = await gen.generate(c["query"])
            latency = int((time.perf_counter() - start) * 1000)

            low_text = ans.text.lower()
            if c["should_know"]:
                hits = sum(1 for kw in c["expected_keywords"] if kw.lower() in low_text)
                score = hits / max(1, len(c["expected_keywords"]))
                passed = score >= 0.5 and len(ans.citations) > 0
            else:
                passed = "don't know" in low_text or "do not know" in low_text
                score = 1.0 if passed else 0.0

            results.append(
                EvalCaseResult(
                    case_id=c["id"],
                    model_id=gen.model_id if mode != "offline_deterministic" else "extractive-fallback",
                    passed=passed,
                    score=round(score, 2),
                    latency_ms=latency,
                    cost_inr=0.0,
                    details=f"conf={ans.confidence:.2f}",
                )
            )

        await engine.dispose()

    passed_count = sum(1 for r in results if r.passed)
    summary = ModelComparisonSummary(
        task_name="task1-brain",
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
    save_summary(summary, ROOT / "evals" / "results" / "task1_eval.json")
    return summary


if __name__ == "__main__":
    asyncio.run(run_eval())
