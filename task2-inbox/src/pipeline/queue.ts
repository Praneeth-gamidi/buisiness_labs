import type { InboxAdapter } from "../adapter";
import { canAutoSendEmail, recordHumanSendForAutoSend } from "../auto_send";
import { extractLessonFromEdit } from "../learning";
import type { InboxItem, Lesson, RawEmailInput } from "../types";
import { BrainClient } from "./brain_client";
import { classifyEmail } from "./classify";
import { generateDraftReply } from "./draft";

export class InboxPipeline {
  private readonly adapter: InboxAdapter;
  private readonly brainClient: BrainClient;

  constructor(adapter: InboxAdapter, brainClient?: BrainClient) {
    this.adapter = adapter;
    this.brainClient = brainClient ?? new BrainClient();
  }

  async processEmail(raw: RawEmailInput): Promise<InboxItem> {
    const existing = await this.adapter.getInboxItemByExternalId(raw.externalId);
    if (existing) {
      return existing;
    }

    const { classification, injectionDetected, injectionFlags } =
      await classifyEmail({
        fromEmail: raw.fromEmail,
        subject: raw.subject,
        body: raw.body,
      });

    const brain = await this.brainClient.lookup(`${raw.subject}\n${raw.body}`);

    const draftResult = await generateDraftReply({
      adapter: this.adapter,
      fromEmail: raw.fromEmail,
      subject: raw.subject,
      body: raw.body,
      classification,
      brain,
    });

    const eligibleAutoSend = await canAutoSendEmail({
      adapter: this.adapter,
      intent: classification.intent,
      riskLevel: classification.riskLevel,
      injectionDetected,
      brainConfidence: brain.confidence,
    });

    const autoSendNow = eligibleAutoSend && !draftResult.needsHumanReview;

    return this.adapter.saveInboxItem({
      externalId: raw.externalId,
      fromEmail: raw.fromEmail,
      subject: raw.subject,
      body: raw.body,
      intent: classification.intent,
      riskLevel: classification.riskLevel,
      urgency: classification.urgency,
      needsFollowUp: classification.needsFollowUp,
      followUpReason: classification.followUpReason,
      summary: classification.summary,
      injectionDetected,
      injectionFlags,
      draftResponse: draftResult.draft,
      finalResponse: autoSendNow ? draftResult.draft : null,
      citations: brain.citations,
      brainConfidence: brain.confidence,
      status: autoSendNow ? "auto_sent" : "pending",
      autoSend: autoSendNow,
      createdAt: new Date().toISOString(),
      sentAt: autoSendNow ? new Date().toISOString() : null,
    });
  }

  async sendHumanReply(params: {
    inboxId: number;
    finalReply: string;
  }): Promise<{ item: InboxItem; learnedLesson: Lesson | null }> {
    const item = await this.adapter.getInboxItem(params.inboxId);
    if (!item) {
      throw new Error(`Inbox item ${params.inboxId} not found`);
    }

    const originalDraft = item.draftResponse ?? "";
    const learnedLesson = await extractLessonFromEdit({
      adapter: this.adapter,
      inboxId: item.id,
      intent: item.intent,
      subject: item.subject,
      originalDraft,
      humanReply: params.finalReply,
    });

    await recordHumanSendForAutoSend({
      adapter: this.adapter,
      intent: item.intent,
      riskLevel: item.riskLevel,
      injectionDetected: item.injectionDetected,
      originalDraft,
      finalReply: params.finalReply,
    });

    const updated = await this.adapter.saveInboxItem({
      ...item,
      finalResponse: params.finalReply,
      status: "sent",
      sentAt: new Date().toISOString(),
    });

    return { item: updated, learnedLesson };
  }

  async skipItem(inboxId: number): Promise<InboxItem> {
    const item = await this.adapter.getInboxItem(inboxId);
    if (!item) {
      throw new Error(`Inbox item ${inboxId} not found`);
    }
    return this.adapter.saveInboxItem({
      ...item,
      status: "skipped",
    });
  }
}
