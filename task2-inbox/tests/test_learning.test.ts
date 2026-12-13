import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { LocalInboxAdapter } from "../src/adapter/local";
import {
  evaluateAndGuardLesson,
  extractLessonFromEdit,
  undoLesson,
} from "../src/learning";

function makeTempAdapter(): LocalInboxAdapter {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "inbox-learn-"));
  return new LocalInboxAdapter(path.join(dir, "state.json"));
}

describe("Learning Loop & Undo", () => {
  it("extracts a lesson from a human edit and supports undo", async () => {
    const prevKey = process.env["ANTHROPIC_API_KEY"];
    delete process.env["ANTHROPIC_API_KEY"];
    try {
      const adapter = makeTempAdapter();
      const item = await adapter.saveInboxItem({
        externalId: "em-test-1",
        fromEmail: "user@example.com",
        subject: "Need a refund",
        body: "Please refund my plan.",
        intent: "refund",
        riskLevel: "high",
        urgency: "medium",
        needsFollowUp: true,
        followUpReason: "refund",
        summary: "Refund",
        injectionDetected: false,
        injectionFlags: [],
        draftResponse: "Hi, we got your message and will look into it.",
        finalResponse: null,
        citations: [],
        brainConfidence: 0.7,
        status: "pending",
        autoSend: false,
        createdAt: new Date().toISOString(),
        sentAt: null,
      });

      const lesson = await extractLessonFromEdit({
        adapter,
        inboxId: item.id,
        intent: item.intent,
        subject: item.subject,
        originalDraft: item.draftResponse ?? "",
        humanReply:
          "Hi, refunds are processed within 5-7 business days per our policy. We have initiated yours.",
      });

      expect(lesson).not.toBeNull();
      expect(lesson?.lessonType).toBe("policy");
      expect(lesson?.isActive).toBe(true);

      const undone = await undoLesson(adapter, lesson!.id);
      expect(undone?.isActive).toBe(false);
    } finally {
      if (prevKey) process.env["ANTHROPIC_API_KEY"] = prevKey;
    }
  });

  it("deactivates a lesson automatically when eval guard detects quality drop", async () => {
    const adapter = makeTempAdapter();
    const saved = await adapter.saveLesson({
      lessonType: "tone",
      content: "Keep replies ultra short.",
      appliesToIntent: "how_to",
      sourceInboxId: null,
      isActive: true,
      evalScore: null,
      createdAt: new Date().toISOString(),
    });

    const guarded = await evaluateAndGuardLesson({
      adapter,
      lessonId: saved.id,
      beforeScore: 0.85,
      afterScore: 0.55,
    });

    expect(guarded.kept).toBe(false);
    expect(guarded.lesson?.isActive).toBe(false);
  });
});
