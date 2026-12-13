import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { LocalInboxAdapter } from "../src/adapter/local";
import { InboxPipeline } from "../src/pipeline";
import type { BrainLookupResult, BrainClient } from "../src/pipeline/brain_client";

class MockBrainClient {
  async lookup(_query: string): Promise<BrainLookupResult> {
    return {
      reachable: true,
      answer: "Open Settings -> Domain Manager and enter your CNAME record.",
      confidence: 0.91,
      isFromExpert: false,
      expertTaskId: null,
      citations: [
        {
          url: "https://support.brilliantdirectories.com/solutions/articles/12000065940",
          title: "How to Connect a Live Domain Name",
          relevance: 0.91,
        },
      ],
      searchSnippets: [],
    };
  }
}

describe("InboxPipeline End-to-End", () => {
  it("processes an email via Brain API, generates grounded draft, and handles human send", async () => {
    const prevKey = process.env["ANTHROPIC_API_KEY"];
    delete process.env["ANTHROPIC_API_KEY"];
    try {
      const dir = fs.mkdtempSync(path.join(os.tmpdir(), "inbox-pipe-"));
      const adapter = new LocalInboxAdapter(path.join(dir, "state.json"));
      const pipeline = new InboxPipeline(
        adapter,
        new MockBrainClient() as unknown as BrainClient
      );

      const item = await pipeline.processEmail({
        externalId: "em-e2e-1",
        fromEmail: "client@example.com",
        subject: "How to connect domain?",
        body: "Where do I add CNAME records for my domain?",
      });

      expect(item.intent).toBe("how_to");
      expect(item.status).toBe("pending");
      expect(item.citations).toHaveLength(1);
      expect(item.draftResponse).toContain("Domain Manager");

      const sent = await pipeline.sendHumanReply({
        inboxId: item.id,
        finalReply: item.draftResponse ?? "",
      });
      expect(sent.item.status).toBe("sent");
      expect(sent.learnedLesson).toBeNull();
    } finally {
      if (prevKey) process.env["ANTHROPIC_API_KEY"] = prevKey;
    }
  });

  it("loads at least 50 realistic seeded customer emails", async () => {
    const adapter = new LocalInboxAdapter(
      path.join(os.tmpdir(), `seed-check-${Date.now()}.json`)
    );
    const seeded = await adapter.getRawEmails();
    expect(seeded.length).toBeGreaterThanOrEqual(50);
  });
});
