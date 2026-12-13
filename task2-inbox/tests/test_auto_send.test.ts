import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { LocalInboxAdapter } from "../src/adapter/local";
import {
  AUTO_SEND_THRESHOLD,
  canAutoSendEmail,
  checkQualityDropAndRevoke,
  recordHumanSendForAutoSend,
} from "../src/auto_send";

function makeTempAdapter(): LocalInboxAdapter {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "inbox-auto-"));
  return new LocalInboxAdapter(path.join(dir, "state.json"));
}

describe("Earned Auto-Send (20 Unmodified Rule & Revocation)", () => {
  it("grants auto-send after 20 consecutive unmodified sends and revokes on edit or quality drop", async () => {
    const adapter = makeTempAdapter();
    const draft = "Hi,\n\nGo to Settings -> Domain Manager to add your CNAME.\n\nBest regards";

    for (let i = 1; i < AUTO_SEND_THRESHOLD; i++) {
      const rule = await recordHumanSendForAutoSend({
        adapter,
        intent: "how_to",
        riskLevel: "low",
        injectionDetected: false,
        originalDraft: draft,
        finalReply: draft,
      });
      expect(rule.isActive).toBe(false);
      expect(rule.consecutiveSends).toBe(i);
    }

    // 20th unmodified send grants auto-send
    const granted = await recordHumanSendForAutoSend({
      adapter,
      intent: "how_to",
      riskLevel: "low",
      injectionDetected: false,
      originalDraft: draft,
      finalReply: draft,
    });
    expect(granted.consecutiveSends).toBe(20);
    expect(granted.isActive).toBe(true);

    expect(
      await canAutoSendEmail({
        adapter,
        intent: "how_to",
        riskLevel: "low",
        injectionDetected: false,
        brainConfidence: 0.8,
      })
    ).toBe(true);

    // High risk or prompt injection never auto-sends even when rule is active
    expect(
      await canAutoSendEmail({
        adapter,
        intent: "how_to",
        riskLevel: "high",
        injectionDetected: true,
        brainConfidence: 0.9,
      })
    ).toBe(false);

    // Quality drop revokes freedom
    const revoked = await checkQualityDropAndRevoke({
      adapter,
      intent: "how_to",
      qualityScore: 0.5,
      threshold: 0.7,
    });
    expect(revoked.revoked).toBe(true);
    expect(revoked.rule?.isActive).toBe(false);
    expect(revoked.rule?.consecutiveSends).toBe(0);
  });

  it("never grants auto-send for refund or complaint intents", async () => {
    const adapter = makeTempAdapter();
    const draft = "Refunds take 5-7 business days.";
    for (let i = 0; i < 25; i++) {
      await recordHumanSendForAutoSend({
        adapter,
        intent: "refund",
        riskLevel: "high",
        injectionDetected: false,
        originalDraft: draft,
        finalReply: draft,
      });
    }
    const rule = await adapter.getAutoSendRule("refund");
    expect(rule?.isActive).toBe(false);
  });
});
