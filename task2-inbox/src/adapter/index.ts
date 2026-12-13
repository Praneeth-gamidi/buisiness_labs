import type {
  AutoSendRule,
  EmailIntent,
  InboxItem,
  InboxStatus,
  Lesson,
  ModelCallLog,
  RawEmailInput,
} from "../types";

export interface InboxAdapter {
  seedRawEmails(emails: RawEmailInput[]): Promise<RawEmailInput[]>;
  getRawEmails(): Promise<RawEmailInput[]>;
  listInboxItems(status?: InboxStatus): Promise<InboxItem[]>;
  getInboxItem(id: number): Promise<InboxItem | null>;
  getInboxItemByExternalId(externalId: string): Promise<InboxItem | null>;
  saveInboxItem(item: Omit<InboxItem, "id"> | InboxItem): Promise<InboxItem>;
  listLessons(activeOnly?: boolean): Promise<Lesson[]>;
  getLesson(id: number): Promise<Lesson | null>;
  saveLesson(lesson: Omit<Lesson, "id"> | Lesson): Promise<Lesson>;
  listAutoSendRules(): Promise<AutoSendRule[]>;
  getAutoSendRule(intent: EmailIntent): Promise<AutoSendRule | null>;
  saveAutoSendRule(rule: Omit<AutoSendRule, "id"> | AutoSendRule): Promise<AutoSendRule>;
  saveModelLog(log: Omit<ModelCallLog, "id">): Promise<ModelCallLog>;
  listModelLogs(): Promise<ModelCallLog[]>;
}
