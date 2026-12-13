import { z } from "zod";

export const EmailIntentSchema = z.enum([
  "how_to",
  "project_request",
  "refund",
  "complaint",
  "quote",
  "follow_up",
  "other",
]);
export type EmailIntent = z.infer<typeof EmailIntentSchema>;

export const RiskLevelSchema = z.enum(["low", "medium", "high"]);
export type RiskLevel = z.infer<typeof RiskLevelSchema>;

export const UrgencySchema = z.enum(["low", "medium", "high"]);
export type Urgency = z.infer<typeof UrgencySchema>;

export const InboxStatusSchema = z.enum([
  "pending",
  "reviewed",
  "sent",
  "auto_sent",
  "skipped",
]);
export type InboxStatus = z.infer<typeof InboxStatusSchema>;

export const LessonTypeSchema = z.enum(["tone", "fact", "policy", "structure"]);
export type LessonType = z.infer<typeof LessonTypeSchema>;

export const CitationSchema = z.object({
  url: z.string(),
  title: z.string(),
  relevance: z.number(),
});
export type Citation = z.infer<typeof CitationSchema>;

export const ClassificationResultSchema = z.object({
  intent: EmailIntentSchema,
  riskLevel: RiskLevelSchema,
  urgency: UrgencySchema,
  needsFollowUp: z.boolean(),
  followUpReason: z.string().default(""),
  summary: z.string().default(""),
});
export type ClassificationResult = z.infer<typeof ClassificationResultSchema>;

export const DraftLLMOutputSchema = z.object({
  draft: z.string().min(1),
  needsHumanReview: z.boolean(),
  reasoning: z.string().default(""),
});
export type DraftLLMOutput = z.infer<typeof DraftLLMOutputSchema>;

export const ExtractedLessonOutputSchema = z.object({
  lessonType: LessonTypeSchema,
  content: z.string().min(5),
  appliesToIntent: z.string().default("all"),
});
export type ExtractedLessonOutput = z.infer<typeof ExtractedLessonOutputSchema>;

export const RawEmailInputSchema = z.object({
  externalId: z.string().min(1),
  fromEmail: z.string().email(),
  subject: z.string().min(1),
  body: z.string().min(1),
});
export type RawEmailInput = z.infer<typeof RawEmailInputSchema>;

export const InboxItemSchema = z.object({
  id: z.number(),
  externalId: z.string(),
  fromEmail: z.string(),
  subject: z.string(),
  body: z.string(),
  intent: EmailIntentSchema,
  riskLevel: RiskLevelSchema,
  urgency: UrgencySchema,
  needsFollowUp: z.boolean().default(false),
  followUpReason: z.string().default(""),
  summary: z.string().default(""),
  injectionDetected: z.boolean().default(false),
  injectionFlags: z.array(z.string()).default([]),
  draftResponse: z.string().nullable(),
  finalResponse: z.string().nullable().default(null),
  citations: z.array(CitationSchema).default([]),
  brainConfidence: z.number().default(0),
  status: InboxStatusSchema,
  autoSend: z.boolean().default(false),
  createdAt: z.string(),
  sentAt: z.string().nullable().default(null),
});
export type InboxItem = z.infer<typeof InboxItemSchema>;

export const LessonSchema = z.object({
  id: z.number(),
  lessonType: LessonTypeSchema,
  content: z.string(),
  appliesToIntent: z.string().default("all"),
  sourceInboxId: z.number().nullable(),
  isActive: z.boolean().default(true),
  evalScore: z.number().nullable().default(null),
  createdAt: z.string(),
});
export type Lesson = z.infer<typeof LessonSchema>;

export const AutoSendRuleSchema = z.object({
  id: z.number(),
  intent: EmailIntentSchema,
  consecutiveSends: z.number().default(0),
  isActive: z.boolean().default(false),
  revokedAt: z.string().nullable().default(null),
  revokedReason: z.string().nullable().default(null),
});
export type AutoSendRule = z.infer<typeof AutoSendRuleSchema>;

export const ModelCallLogSchema = z.object({
  id: z.number(),
  task: z.string(),
  modelId: z.string(),
  promptVersion: z.string(),
  promptTokens: z.number(),
  completionTokens: z.number(),
  costInr: z.number(),
  latencyMs: z.number(),
  createdAt: z.string(),
});
export type ModelCallLog = z.infer<typeof ModelCallLogSchema>;
