"""Minimal stdio MCP server exposing Task 1 Knowledge Brain tools."""

import asyncio
import json
import sys
from typing import Any

from answers import AnswerGenerator
from db.connection import db
from expert import ExpertAnswerManager, ExpertQueue
from retrieval.rank_fusion import RankFusion

TOOLS: list[dict[str, Any]] = [
    {
        "name": "search_knowledge_base",
        "description": "Search the Knowledge Brain help center articles using hybrid vector + fulltext search.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query"},
                "top_k": {"type": "integer", "default": 5, "minimum": 1, "maximum": 20},
            },
            "required": ["query"],
        },
    },
    {
        "name": "ask_knowledge_brain",
        "description": "Ask a customer or product question and get a grounded answer with citations or an expert task.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "question": {"type": "string", "description": "Question to answer"},
            },
            "required": ["question"],
        },
    },
    {
        "name": "list_expert_tasks",
        "description": "List unanswered questions waiting for a human expert.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "resolved": {"type": "boolean", "description": "Optional resolved filter"},
            },
        },
    },
    {
        "name": "submit_expert_answer",
        "description": "Record an expert's answer to an open task so it flows back into Brain memory.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "integer"},
                "answer": {"type": "string"},
                "article_id": {"type": "integer"},
            },
            "required": ["task_id", "answer"],
        },
    },
]


async def handle_tool_call(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if name == "search_knowledge_base":
        rf = RankFusion()
        results = await rf.search(str(arguments["query"]), top_k=int(arguments.get("top_k", 5)))
        payload = [
            {
                "title": r.title,
                "url": r.url,
                "snippet": r.snippet,
                "score": r.score,
                "image_descriptions": r.image_descriptions,
            }
            for r in results
        ]
        return {"content": [{"type": "text", "text": json.dumps(payload, indent=2)}]}

    if name == "ask_knowledge_brain":
        gen = AnswerGenerator()
        ans = await gen.generate(str(arguments["question"]))
        payload = {
            "answer": ans.text,
            "confidence": ans.confidence,
            "is_from_expert": ans.is_from_expert,
            "expert_task_id": ans.expert_task_id,
            "citations": [
                {"title": c.title, "url": c.url, "relevance": c.relevance} for c in ans.citations
            ],
        }
        return {"content": [{"type": "text", "text": json.dumps(payload, indent=2)}]}

    if name == "list_expert_tasks":
        queue = ExpertQueue()
        resolved = arguments.get("resolved")
        tasks = await queue.get_all(resolved=resolved if isinstance(resolved, bool) else None)
        payload = [
            {
                "id": t.id,
                "question": t.question,
                "created_at": t.created_at,
                "resolved": t.resolved,
            }
            for t in tasks
        ]
        return {"content": [{"type": "text", "text": json.dumps(payload, indent=2)}]}

    if name == "submit_expert_answer":
        queue = ExpertQueue()
        mgr = ExpertAnswerManager()
        task_id = int(arguments["task_id"])
        task = await queue.get_by_id(task_id)
        if not task:
            return {
                "isError": True,
                "content": [{"type": "text", "text": f"Task {task_id} not found"}],
            }
        saved = await mgr.add(
            question=task.question,
            answer=str(arguments["answer"]),
            article_id=arguments.get("article_id"),
        )
        await queue.mark_resolved(task_id)
        return {
            "content": [
                {"type": "text", "text": f"Recorded expert answer v{saved.version} for task {task_id}"}
            ]
        }

    return {"isError": True, "content": [{"type": "text", "text": f"Unknown tool: {name}"}]}


async def handle_rpc_request(req: dict[str, Any]) -> dict[str, Any] | None:
    req_id = req.get("id")
    method = req.get("method", "")
    params = req.get("params") or {}

    if method == "initialize":
        result: dict[str, Any] = {
            "protocolVersion": "2024-11-05",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "task1-knowledge-brain", "version": "1.0.0"},
        }
    elif method == "notifications/initialized":
        return None
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        result = await handle_tool_call(
            str(params.get("name", "")),
            dict(params.get("arguments") or {}),
        )
    else:
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }

    return {"jsonrpc": "2.0", "id": req_id, "result": result}


async def main() -> None:
    await db.init_tables()
    loop = asyncio.get_running_loop()
    while True:
        line = await loop.run_in_executor(None, sys.stdin.readline)
        if not line:
            break
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            resp = await handle_rpc_request(req)
            if resp is not None:
                sys.stdout.write(json.dumps(resp) + "\n")
                sys.stdout.flush()
        except Exception as exc:
            sys.stdout.write(
                json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32603, "message": str(exc)}})
                + "\n"
            )
            sys.stdout.flush()


if __name__ == "__main__":
    asyncio.run(main())
