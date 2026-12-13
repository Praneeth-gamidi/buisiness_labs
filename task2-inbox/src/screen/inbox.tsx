import React, { useCallback, useEffect, useState } from "react";
import type { AutoSendRule, InboxItem, Lesson } from "../types";

interface ItemsResponse {
  items: InboxItem[];
  seededCount: number;
  modelLogsCount: number;
  totalCostInr: number;
}

export function InboxScreen(): React.JSX.Element {
  const [items, setItems] = useState<InboxItem[]>([]);
  const [lessons, setLessons] = useState<Lesson[]>([]);
  const [rules, setRules] = useState<AutoSendRule[]>([]);
  const [threshold, setThreshold] = useState<number>(20);
  const [seededCount, setSeededCount] = useState<number>(0);
  const [totalCostInr, setTotalCostInr] = useState<number>(0);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [draftEditor, setDraftEditor] = useState<string>("");
  const [filterStatus, setFilterStatus] = useState<string>("all");
  const [activeTab, setActiveTab] = useState<"queue" | "lessons" | "autosend">("queue");
  const [busy, setBusy] = useState<boolean>(false);
  const [banner, setBanner] = useState<string>("");

  const refreshAll = useCallback(async () => {
    const [itemsRes, lessonsRes, autoRes] = await Promise.all([
      fetch(`/api/inbox/items?status=${encodeURIComponent(filterStatus)}`),
      fetch("/api/inbox/lessons"),
      fetch("/api/inbox/auto-send"),
    ]);
    if (itemsRes.ok) {
      const data = (await itemsRes.json()) as ItemsResponse;
      setItems(data.items);
      setSeededCount(data.seededCount);
      setTotalCostInr(data.totalCostInr);
      if (data.items.length > 0 && selectedId === null) {
        const first = data.items[0];
        if (first) {
          setSelectedId(first.id);
          setDraftEditor(first.finalResponse ?? first.draftResponse ?? "");
        }
      }
    }
    if (lessonsRes.ok) {
      const lData = (await lessonsRes.json()) as { lessons: Lesson[] };
      setLessons(lData.lessons);
    }
    if (autoRes.ok) {
      const aData = (await autoRes.json()) as {
        rules: AutoSendRule[];
        threshold: number;
      };
      setRules(aData.rules);
      setThreshold(aData.threshold);
    }
  }, [filterStatus, selectedId]);

  useEffect(() => {
    void refreshAll();
  }, [refreshAll]);

  const selectedItem = items.find((i) => i.id === selectedId) ?? null;

  const selectItem = (item: InboxItem): void => {
    setSelectedId(item.id);
    setDraftEditor(item.finalResponse ?? item.draftResponse ?? "");
  };

  const handleProcessBatch = async (limit: number): Promise<void> => {
    setBusy(true);
    setBanner("");
    try {
      const res = await fetch("/api/inbox/items", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ limit }),
      });
      const data = (await res.json()) as { count?: number; error?: string };
      if (!res.ok) {
        setBanner(data.error ?? "Failed to process emails");
      } else {
        setBanner(`Processed ${data.count ?? 0} emails via Knowledge Brain.`);
      }
      await refreshAll();
    } finally {
      setBusy(false);
    }
  };

  const handleSend = async (action: "send" | "skip"): Promise<void> => {
    if (!selectedItem) return;
    setBusy(true);
    setBanner("");
    try {
      const res = await fetch("/api/inbox/send", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          inboxId: selectedItem.id,
          action,
          finalReply: draftEditor,
        }),
      });
      const data = (await res.json()) as {
        learnedLesson?: Lesson | null;
        error?: string;
      };
      if (!res.ok) {
        setBanner(data.error ?? "Send failed");
      } else if (data.learnedLesson) {
        setBanner(
          `Reply sent & lesson learned (${data.learnedLesson.lessonType}): "${data.learnedLesson.content}"`
        );
      } else {
        setBanner(action === "skip" ? "Email skipped." : "Reply sent as drafted (+1 toward auto-send).");
      }
      await refreshAll();
    } finally {
      setBusy(false);
    }
  };

  const handleToggleLesson = async (
    lessonId: number,
    action: "undo" | "restore"
  ): Promise<void> => {
    await fetch("/api/inbox/lessons", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ lessonId, action }),
    });
    await refreshAll();
  };

  const handleRevokeRule = async (intent: string): Promise<void> => {
    await fetch("/api/inbox/auto-send", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        intent,
        reason: "Manually revoked by operator due to quality check",
      }),
    });
    await refreshAll();
  };

  return (
    <div style={{ fontFamily: "system-ui, sans-serif", maxWidth: 1200, margin: "0 auto", padding: 24 }}>
      <header style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 }}>
        <div>
          <h1 style={{ margin: 0 }}>Inbox Agent (Task 2)</h1>
          <p style={{ margin: "4px 0", color: "#555" }}>
            Drafts grounded in Task 1 Brain • Seeded emails: {seededCount} • Processed: {items.length} • Cost: ₹{totalCostInr.toFixed(2)}
          </p>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          <button
            disabled={busy}
            onClick={() => void handleProcessBatch(10)}
            style={{ padding: "8px 14px", cursor: "pointer", background: "#111", color: "#fff", border: "none", borderRadius: 6 }}
          >
            {busy ? "Working..." : "Process Next 10 Emails"}
          </button>
          <button
            disabled={busy}
            onClick={() => void handleProcessBatch(54)}
            style={{ padding: "8px 14px", cursor: "pointer", background: "#333", color: "#fff", border: "none", borderRadius: 6 }}
          >
            Process All Seeded
          </button>
        </div>
      </header>

      {banner && (
        <div style={{ padding: 12, background: "#eef6ff", border: "1px solid #b6d4fe", borderRadius: 6, marginBottom: 16 }}>
          {banner}
        </div>
      )}

      <nav style={{ display: "flex", gap: 8, marginBottom: 16 }}>
        {(["queue", "lessons", "autosend"] as const).map((tab) => (
          <button
            key={tab}
            onClick={() => setActiveTab(tab)}
            style={{
              padding: "8px 16px",
              borderRadius: 6,
              border: "1px solid #ccc",
              background: activeTab === tab ? "#111" : "#fff",
              color: activeTab === tab ? "#fff" : "#111",
              cursor: "pointer",
            }}
          >
            {tab === "queue"
              ? `Inbox Queue (${items.length})`
              : tab === "lessons"
              ? `Learned Lessons (${lessons.filter((l) => l.isActive).length})`
              : `Auto-Send Rules (${rules.filter((r) => r.isActive).length} active)`}
          </button>
        ))}
      </nav>

      {activeTab === "queue" && (
        <div style={{ display: "grid", gridTemplateColumns: "360px 1fr", gap: 16 }}>
          <div style={{ border: "1px solid #ddd", borderRadius: 8, padding: 12, maxHeight: 650, overflowY: "auto" }}>
            <div style={{ marginBottom: 10 }}>
              <label htmlFor="status-filter">Filter: </label>
              <select
                id="status-filter"
                value={filterStatus}
                onChange={(e) => setFilterStatus(e.target.value)}
              >
                <option value="all">All</option>
                <option value="pending">Pending Review</option>
                <option value="sent">Sent by Human</option>
                <option value="auto_sent">Auto-Sent</option>
                <option value="skipped">Skipped</option>
              </select>
            </div>
            {items.length === 0 && (
              <p style={{ color: "#666" }}>No processed emails yet. Click &quot;Process Next 10 Emails&quot;.</p>
            )}
            {items.map((item) => (
              <div
                key={item.id}
                onClick={() => selectItem(item)}
                style={{
                  padding: 10,
                  marginBottom: 8,
                  borderRadius: 6,
                  cursor: "pointer",
                  border: item.id === selectedId ? "2px solid #111" : "1px solid #e5e5e5",
                  background: item.injectionDetected ? "#fff5f5" : "#fafafa",
                }}
              >
                <div style={{ fontWeight: 600, fontSize: 14 }}>{item.subject}</div>
                <div style={{ fontSize: 12, color: "#666" }}>{item.fromEmail}</div>
                <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginTop: 6, fontSize: 11 }}>
                  <span style={{ background: "#e9ecef", padding: "2px 6px", borderRadius: 4 }}>{item.intent}</span>
                  <span style={{ background: item.riskLevel === "high" ? "#ffd6d6" : "#e9ecef", padding: "2px 6px", borderRadius: 4 }}>
                    risk: {item.riskLevel}
                  </span>
                  <span style={{ background: "#e2f0d9", padding: "2px 6px", borderRadius: 4 }}>{item.status}</span>
                  {item.injectionDetected && (
                    <span style={{ background: "#c92a2a", color: "#fff", padding: "2px 6px", borderRadius: 4 }}>
                      INJECTION ALERT
                    </span>
                  )}
                </div>
              </div>
            ))}
          </div>

          <div style={{ border: "1px solid #ddd", borderRadius: 8, padding: 16 }}>
            {!selectedItem ? (
              <p style={{ color: "#666" }}>Select an email to inspect the draft and citations.</p>
            ) : (
              <div>
                <h2 style={{ marginTop: 0 }}>{selectedItem.subject}</h2>
                <p style={{ color: "#555", fontSize: 13 }}>
                  From: {selectedItem.fromEmail} • Intent: <b>{selectedItem.intent}</b> • Risk: <b>{selectedItem.riskLevel}</b> • Urgency: <b>{selectedItem.urgency}</b>
                  {selectedItem.needsFollowUp ? ` • Follow-up: ${selectedItem.followUpReason}` : ""}
                </p>

                {selectedItem.injectionDetected && (
                  <div style={{ padding: 10, background: "#fff0f0", border: "1px solid #ff8787", borderRadius: 6, marginBottom: 12 }}>
                    Prompt injection pattern detected ({selectedItem.injectionFlags.join(", ")}). Auto-send blocked.
                  </div>
                )}

                <div style={{ background: "#f8f9fa", padding: 12, borderRadius: 6, marginBottom: 12, whiteSpace: "pre-wrap" }}>
                  {selectedItem.body}
                </div>

                <div style={{ marginBottom: 12 }}>
                  <strong>Knowledge Brain Citations (confidence: {selectedItem.brainConfidence.toFixed(2)})</strong>
                  {selectedItem.citations.length === 0 ? (
                    <div style={{ color: "#777", fontSize: 13 }}>No citations returned (or Brain offline).</div>
                  ) : (
                    <ul style={{ margin: "6px 0" }}>
                      {selectedItem.citations.map((c, idx) => (
                        <li key={idx} style={{ fontSize: 13 }}>
                          <a href={c.url} target="_blank" rel="noreferrer">{c.title}</a> ({c.relevance.toFixed(2)})
                        </li>
                      ))}
                    </ul>
                  )}
                </div>

                <label htmlFor="draft-box" style={{ display: "block", fontWeight: 600, marginBottom: 6 }}>
                  Draft Reply (Edit to teach the agent, or send as-is to build auto-send trust):
                </label>
                <textarea
                  id="draft-box"
                  rows={10}
                  value={draftEditor}
                  onChange={(e) => setDraftEditor(e.target.value)}
                  style={{ width: "100%", padding: 10, fontFamily: "inherit", borderRadius: 6, border: "1px solid #ccc" }}
                />

                <div style={{ display: "flex", gap: 8, marginTop: 12 }}>
                  <button
                    disabled={busy}
                    onClick={() => void handleSend("send")}
                    style={{ padding: "8px 16px", background: "#0b7285", color: "#fff", border: "none", borderRadius: 6, cursor: "pointer" }}
                  >
                    Send Reply (One-Click / Learn from Edit)
                  </button>
                  <button
                    disabled={busy}
                    onClick={() => void handleSend("skip")}
                    style={{ padding: "8px 16px", background: "#868e96", color: "#fff", border: "none", borderRadius: 6, cursor: "pointer" }}
                  >
                    Skip
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {activeTab === "lessons" && (
        <div style={{ border: "1px solid #ddd", borderRadius: 8, padding: 16 }}>
          <h2 style={{ marginTop: 0 }}>Learned Lessons (With Undo)</h2>
          {lessons.length === 0 && <p style={{ color: "#666" }}>No lessons learned yet. Edit a draft and send to extract one.</p>}
          {lessons.map((lesson) => (
            <div
              key={lesson.id}
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                padding: 12,
                borderBottom: "1px solid #eee",
                opacity: lesson.isActive ? 1 : 0.55,
              }}
            >
              <div>
                <strong>[{lesson.lessonType}]</strong> ({lesson.appliesToIntent}) — {lesson.content}
                {lesson.evalScore !== null && (
                  <span style={{ marginLeft: 8, fontSize: 12, color: "#555" }}>
                    Eval score: {lesson.evalScore}
                  </span>
                )}
              </div>
              <button
                onClick={() => void handleToggleLesson(lesson.id, lesson.isActive ? "undo" : "restore")}
                style={{ padding: "6px 12px", cursor: "pointer" }}
              >
                {lesson.isActive ? "Undo" : "Restore"}
              </button>
            </div>
          ))}
        </div>
      )}

      {activeTab === "autosend" && (
        <div style={{ border: "1px solid #ddd", borderRadius: 8, padding: 16 }}>
          <h2 style={{ marginTop: 0 }}>Earned Auto-Send Freedom ({threshold} Unmodified Sends Required)</h2>
          {rules.length === 0 && <p style={{ color: "#666" }}>Send drafts without edits to start building streaks per intent.</p>}
          {rules.map((rule) => (
            <div
              key={rule.id}
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                padding: 12,
                borderBottom: "1px solid #eee",
              }}
            >
              <div>
                <strong>{rule.intent}</strong>: {rule.consecutiveSends} / {threshold} consecutive unmodified sends —{" "}
                <span style={{ color: rule.isActive ? "#2b8a3e" : "#555" }}>
                  {rule.isActive ? "AUTO-SEND ENABLED" : "Human Review Required"}
                </span>
                {rule.revokedReason && (
                  <div style={{ fontSize: 12, color: "#c92a2a" }}>
                    Last revoked: {rule.revokedReason} ({rule.revokedAt})
                  </div>
                )}
              </div>
              {rule.isActive && (
                <button
                  onClick={() => void handleRevokeRule(rule.intent)}
                  style={{ padding: "6px 12px", background: "#c92a2a", color: "#fff", border: "none", borderRadius: 4, cursor: "pointer" }}
                >
                  Revoke Freedom
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
