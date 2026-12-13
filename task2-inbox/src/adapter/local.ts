import fs from "node:fs";
import path from "node:path";
import { getTaskRoot } from "../config";
import {
  AutoSendRuleSchema,
  InboxItemSchema,
  LessonSchema,
  ModelCallLogSchema,
  RawEmailInputSchema,
  type AutoSendRule,
  type EmailIntent,
  type InboxItem,
  type InboxStatus,
  type Lesson,
  type ModelCallLog,
  type RawEmailInput,
} from "../types";
import type { InboxAdapter } from "./index";

interface StoreState {
  nextInboxId: number;
  nextLessonId: number;
  nextRuleId: number;
  nextLogId: number;
  rawEmails: RawEmailInput[];
  inboxItems: InboxItem[];
  lessons: Lesson[];
  autoSendRules: AutoSendRule[];
  modelLogs: ModelCallLog[];
}

export class LocalInboxAdapter implements InboxAdapter {
  private readonly stateFile: string;

  constructor(stateFile?: string) {
    const dataDir = path.join(getTaskRoot(), "data");
    if (!fs.existsSync(dataDir)) {
      fs.mkdirSync(dataDir, { recursive: true });
    }
    this.stateFile = stateFile ?? path.join(dataDir, "inbox_state.json");
  }

  private readState(): StoreState {
    if (!fs.existsSync(this.stateFile)) {
      return {
        nextInboxId: 1,
        nextLessonId: 1,
        nextRuleId: 1,
        nextLogId: 1,
        rawEmails: [],
        inboxItems: [],
        lessons: [],
        autoSendRules: [],
        modelLogs: [],
      };
    }
    const raw = JSON.parse(fs.readFileSync(this.stateFile, "utf-8")) as StoreState;
    return raw;
  }

  private writeState(state: StoreState): void {
    const dir = path.dirname(this.stateFile);
    if (!fs.existsSync(dir)) {
      fs.mkdirSync(dir, { recursive: true });
    }
    fs.writeFileSync(this.stateFile, JSON.stringify(state, null, 2), "utf-8");
  }

  async seedRawEmails(emails: RawEmailInput[]): Promise<RawEmailInput[]> {
    const state = this.readState();
    const existingIds = new Set(state.rawEmails.map((e) => e.externalId));
    for (const email of emails) {
      const validated = RawEmailInputSchema.parse(email);
      if (!existingIds.has(validated.externalId)) {
        state.rawEmails.push(validated);
        existingIds.add(validated.externalId);
      }
    }
    this.writeState(state);
    return state.rawEmails;
  }

  async getRawEmails(): Promise<RawEmailInput[]> {
    const state = this.readState();
    if (state.rawEmails.length > 0) {
      return state.rawEmails;
    }
    const defaultSeedPath = path.join(getTaskRoot(), "data", "emails.json");
    if (fs.existsSync(defaultSeedPath)) {
      const parsed = JSON.parse(fs.readFileSync(defaultSeedPath, "utf-8")) as unknown[];
      const validated = parsed.map((item) => RawEmailInputSchema.parse(item));
      state.rawEmails = validated;
      this.writeState(state);
      return validated;
    }
    return [];
  }

  async listInboxItems(status?: InboxStatus): Promise<InboxItem[]> {
    const state = this.readState();
    const items = status
      ? state.inboxItems.filter((item) => item.status === status)
      : state.inboxItems;
    return [...items].sort((a, b) => b.id - a.id);
  }

  async getInboxItem(id: number): Promise<InboxItem | null> {
    const state = this.readState();
    return state.inboxItems.find((item) => item.id === id) ?? null;
  }

  async getInboxItemByExternalId(externalId: string): Promise<InboxItem | null> {
    const state = this.readState();
    return state.inboxItems.find((item) => item.externalId === externalId) ?? null;
  }

  async saveInboxItem(item: Omit<InboxItem, "id"> | InboxItem): Promise<InboxItem> {
    const state = this.readState();
    if ("id" in item) {
      const validated = InboxItemSchema.parse(item);
      const idx = state.inboxItems.findIndex((i) => i.id === validated.id);
      if (idx >= 0) {
        state.inboxItems[idx] = validated;
      } else {
        state.inboxItems.push(validated);
      }
      this.writeState(state);
      return validated;
    }

    const created = InboxItemSchema.parse({ ...item, id: state.nextInboxId++ });
    state.inboxItems.push(created);
    this.writeState(state);
    return created;
  }

  async listLessons(activeOnly = false): Promise<Lesson[]> {
    const state = this.readState();
    const list = activeOnly
      ? state.lessons.filter((l) => l.isActive)
      : state.lessons;
    return [...list].sort((a, b) => b.id - a.id);
  }

  async getLesson(id: number): Promise<Lesson | null> {
    const state = this.readState();
    return state.lessons.find((l) => l.id === id) ?? null;
  }

  async saveLesson(lesson: Omit<Lesson, "id"> | Lesson): Promise<Lesson> {
    const state = this.readState();
    if ("id" in lesson) {
      const validated = LessonSchema.parse(lesson);
      const idx = state.lessons.findIndex((l) => l.id === validated.id);
      if (idx >= 0) {
        state.lessons[idx] = validated;
      } else {
        state.lessons.push(validated);
      }
      this.writeState(state);
      return validated;
    }

    const created = LessonSchema.parse({ ...lesson, id: state.nextLessonId++ });
    state.lessons.push(created);
    this.writeState(state);
    return created;
  }

  async listAutoSendRules(): Promise<AutoSendRule[]> {
    const state = this.readState();
    return state.autoSendRules;
  }

  async getAutoSendRule(intent: EmailIntent): Promise<AutoSendRule | null> {
    const state = this.readState();
    return state.autoSendRules.find((r) => r.intent === intent) ?? null;
  }

  async saveAutoSendRule(
    rule: Omit<AutoSendRule, "id"> | AutoSendRule
  ): Promise<AutoSendRule> {
    const state = this.readState();
    if ("id" in rule) {
      const validated = AutoSendRuleSchema.parse(rule);
      const idx = state.autoSendRules.findIndex((r) => r.id === validated.id);
      if (idx >= 0) {
        state.autoSendRules[idx] = validated;
      } else {
        state.autoSendRules.push(validated);
      }
      this.writeState(state);
      return validated;
    }

    const existing = state.autoSendRules.find((r) => r.intent === rule.intent);
    if (existing) {
      const updated = AutoSendRuleSchema.parse({ ...rule, id: existing.id });
      const idx = state.autoSendRules.findIndex((r) => r.id === existing.id);
      state.autoSendRules[idx] = updated;
      this.writeState(state);
      return updated;
    }

    const created = AutoSendRuleSchema.parse({ ...rule, id: state.nextRuleId++ });
    state.autoSendRules.push(created);
    this.writeState(state);
    return created;
  }

  async saveModelLog(log: Omit<ModelCallLog, "id">): Promise<ModelCallLog> {
    const state = this.readState();
    const created = ModelCallLogSchema.parse({ ...log, id: state.nextLogId++ });
    state.modelLogs.push(created);
    this.writeState(state);
    return created;
  }

  async listModelLogs(): Promise<ModelCallLog[]> {
    const state = this.readState();
    return [...state.modelLogs].sort((a, b) => b.id - a.id);
  }
}
