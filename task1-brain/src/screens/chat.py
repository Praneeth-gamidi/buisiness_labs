import os
from typing import Any

import httpx
import streamlit as st

BRAIN_API_URL = os.getenv("BRAIN_API_URL", "http://localhost:8001")
BRAIN_API_KEY = os.getenv("BRAIN_API_KEY", "dev-key")
HEADERS = {"X-API-Key": BRAIN_API_KEY}

st.set_page_config(page_title="AI Tech Consultant — Knowledge Brain", page_icon="🧠", layout="wide")
st.title("Knowledge Brain (Task 1)")
st.caption("Ask product questions with citations, resolve expert tasks, and monitor knowledge freshness.")


def api_get(path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    with httpx.Client(timeout=30.0) as client:
        resp = client.get(f"{BRAIN_API_URL}{path}", headers=HEADERS, params=params)
        resp.raise_for_status()
        return dict(resp.json())


def api_post(path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    with httpx.Client(timeout=60.0) as client:
        resp = client.post(f"{BRAIN_API_URL}{path}", headers=HEADERS, json=payload or {})
        resp.raise_for_status()
        return dict(resp.json())


tab_chat, tab_expert, tab_ops = st.tabs(
    ["💬 Knowledge Chat", "🧑‍💻 Expert Queue & Memory", "🔄 Crawl, Sync & Metrics"]
)

with tab_chat:
    try:
        kb_stats = api_get("/api/stats")
        if kb_stats.get("articles_active", 0) == 0:
            st.warning(
                "Knowledge Base is currently empty (0 articles). Go to the **Crawl, Sync & Metrics** tab "
                "and click **Run Polite Crawl** before asking product questions."
            )
        else:
            st.caption(
                f"Indexed: {kb_stats['articles_active']} articles | "
                f"{kb_stats['images_indexed']} screenshots | "
                f"{kb_stats['expert_answers_active']} expert answers"
            )
    except Exception:
        pass

    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg.get("meta"):
                meta = msg["meta"]
                st.caption(
                    f"Confidence: {meta['confidence']:.2f} | "
                    f"Source: {'Expert Memory' if meta['is_from_expert'] else 'Help Center'}"
                )
                for cit in meta.get("citations", []):
                    st.markdown(f"- [{cit['title']}]({cit['url']}) (score: {cit['relevance']:.2f})")

    prompt = st.chat_input("Ask anything about the product, settings, or policies...")
    if prompt:
        st.session_state.chat_history.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            try:
                history_payload = [
                    {"role": m["role"], "content": m["content"]}
                    for m in st.session_state.chat_history[:-1]
                ]
                res = api_post(
                    "/api/answer",
                    {"question": prompt, "conversation_history": history_payload},
                )
                st.markdown(res["answer"])
                st.caption(
                    f"Confidence: {res['confidence']:.2f} | "
                    f"Source: {'Expert Memory' if res.get('is_from_expert') else 'Help Center'}"
                )
                for cit in res.get("citations", []):
                    st.markdown(f"- [{cit['title']}]({cit['url']}) (score: {cit['relevance']:.2f})")
                if res.get("expert_task_id"):
                    st.info(
                        f"Question added to Expert Queue as Task #{res['expert_task_id']}."
                    )
                st.session_state.chat_history.append(
                    {"role": "assistant", "content": res["answer"], "meta": res}
                )
            except Exception as exc:
                st.error(f"Failed to query Brain API at {BRAIN_API_URL}: {exc}")

    col_fb1, col_fb2 = st.columns([1, 3])
    with col_fb1:
        rating = st.slider("Rate last answer", 1, 5, 5)
    with col_fb2:
        fb_comment = st.text_input("Optional feedback note")
    if st.button("Submit Feedback"):
        try:
            api_post("/api/feedback", {"rating": rating, "comment": fb_comment})
            st.success("Feedback saved!")
        except Exception as exc:
            st.error(f"Could not save feedback: {exc}")

with tab_expert:
    st.subheader("Unanswered Questions Queue")
    show_resolved = st.checkbox("Show resolved tasks", value=False)
    try:
        data = api_get("/api/expert-tasks", params={"resolved": show_resolved})
        tasks = data.get("tasks", [])
        if not tasks:
            st.info("No tasks in this view.")
        for task in tasks:
            with st.expander(f"Task #{task['id']}: {task['question']}", expanded=not task["resolved"]):
                st.caption(f"Created: {task['created_at']} | Resolved: {task['resolved']}")
                if not task["resolved"]:
                    answer_text = st.text_area(
                        "Expert answer (flows immediately back into Brain memory)",
                        key=f"ans_{task['id']}",
                    )
                    if st.button("Save Expert Answer", key=f"save_{task['id']}"):
                        if answer_text.strip():
                            resp = api_post(
                                "/api/expert-tasks",
                                {"task_id": task["id"], "answer": answer_text.strip()},
                            )
                            st.success(f"{resp['message']} (v{resp['version']})")
                            st.rerun()
                        else:
                            st.warning("Please enter an answer first.")
    except Exception as exc:
        st.error(f"Failed to load expert tasks: {exc}")

with tab_ops:
    st.subheader("Knowledge Base Status & Costs")
    try:
        stats = api_get("/api/stats")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Active Articles", stats["articles_active"])
        c2.metric("Images Indexed", stats["images_indexed"])
        c3.metric("Open Expert Tasks", stats["open_expert_tasks"])
        c4.metric("Total Cost (INR)", f"₹{stats['model_usage']['total_cost_inr']:.2f}")
    except Exception as exc:
        st.warning(f"Stats unavailable: {exc}")

    col1, col2 = st.columns(2)
    with col1:
        max_pages = st.number_input("Max pages to crawl (0 = all)", min_value=0, value=10, step=5)
        if st.button("Run Polite Crawl"):
            try:
                mp = int(max_pages) if max_pages > 0 else None
                with httpx.Client(timeout=300.0) as client:
                    r = client.post(
                        f"{BRAIN_API_URL}/crawl",
                        headers=HEADERS,
                        params={"resume": True, **({"max_pages": mp} if mp else {})},
                    )
                    r.raise_for_status()
                    st.success(f"Crawl complete: {r.json()}")
            except Exception as exc:
                st.error(f"Crawl failed: {exc}")
    with col2:
        if st.button("Run Daily Sync Now"):
            try:
                with httpx.Client(timeout=300.0) as client:
                    r = client.post(f"{BRAIN_API_URL}/api/sync", headers=HEADERS)
                    r.raise_for_status()
                    st.success(f"Sync complete: {r.json()}")
            except Exception as exc:
                st.error(f"Sync failed: {exc}")
