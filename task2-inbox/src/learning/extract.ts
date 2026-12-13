import type { InboxAdapter } from "../adapter";
import {
  getActiveLlmProvider,
  loadPromptTemplate,
  renderPrompt,
} from "../config";
import { extractJsonObject } from "../pipeline/classify";
import { callLlmText } from "../pipeline/llm";
import {
  ExtractedLessonOutputSchema,
  type EmailIntent,
  type ExtractedLessonOutput,
  type Lesson,
} from "../types";

export function normalizedSimilarity(a: string, b: string): number {
  const normA = a.toLowerCase().replace(/\s+/g, " ").trim();
  const normB = b.toLowerCase().replace(/\s+/g, " ").trim();
  if (normA === normB) return 1.0;
  if (!normA || !normB) return 0.0;

  const wordsA = new Set(normA.split(" "));
  const wordsB = new Set(normB.split(" "));
  let overlap = 0;
  for (const w of wordsA) {
    if (wordsB.has(w)) overlap++;
  }
  const union = new Set([...wordsA, ...wordsB]).size;
  return union === 0 ? 0 : overlap / union;
}

function heuristicExtractLesson(
  originalDraft: string,
  humanReply: string,
  intent: EmailIntent
): ExtractedLessonOutput {
  const origLow = originalDraft.toLowerCase();
  const humLow = humanReply.toLowerCase();

  if (/\b(refund|business days|policy|credit|cancel)\b/.test(humLow) && !origLow.includes("business days")) {
    return {
      lessonType: "policy",
      content: "State exact refund/cancellation policy timelines clearly when handling billing inquiries.",
      appliesToIntent: intent,
    };
  }
  if (humanReply.includes("\n-") || humanReply.includes("\n1.")) {
    return {
      lessonType: "structure",
      content: "Use clear numbered or bulleted steps when explaining configuration or next actions.",
      appliesToIntent: intent,
    };
  }
  if (/\b(sorry|apologize|understand|appreciate)\b/.test(humLow) && !/\b(sorry|apologize)\b/.test(origLow)) {
    return {
      lessonType: "tone",
      content: "Open with sincere empathy and acknowledgment before explaining next steps.",
      appliesToIntent: intent,
    };
  }
  if (humanReply.length < originalDraft.length * 0.7) {
    return {
      lessonType: "tone",
      content: "Keep replies concise and direct, avoiding unnecessary filler sentences.",
      appliesToIntent: intent,
    };
  }

  return {
    lessonType: "fact",
    content: `When handling '${intent}' emails, incorporate specific verified details like: "${humanReply.slice(0, 140).replace(/\s+/g, " ").trim()}"`,
    appliesToIntent: intent,
  };
}

export async function extractLessonFromEdit(params: {
  adapter: InboxAdapter;
  inboxId: number;
  intent: EmailIntent;
  subject: string;
  originalDraft: string;
  humanReply: string;
}): Promise<Lesson | null> {
  const similarity = normalizedSimilarity(params.originalDraft, params.humanReply);
  if (similarity >= 0.98) {
    return null;
  }

  const provider = getActiveLlmProvider();
  let extracted: ExtractedLessonOutput | null = null;

  if (provider !== "offline") {
    const tmpl = loadPromptTemplate("v1_extract_lesson");
    const prompt = renderPrompt(tmpl, {
      intent: params.intent,
      subject: params.subject,
      original_draft: params.originalDraft || "(Human wrote reply from scratch)",
      human_reply: params.humanReply,
    });

    for (let attempt = 0; attempt < 2; attempt++) {
      try {
        const text = await callLlmText({
          role: "extract_lesson",
          promptVersion: tmpl.version,
          prompt,
          maxTokens: 512,
        });
        if (!text) break;
        extracted = ExtractedLessonOutputSchema.parse(extractJsonObject(text));
        break;
      } catch {
        // retry once
      }
    }
  }

  const finalExtracted =
    extracted ??
    heuristicExtractLesson(params.originalDraft, params.humanReply, params.intent);

  const saved = await params.adapter.saveLesson({
    lessonType: finalExtracted.lessonType,
    content: finalExtracted.content,
    appliesToIntent: finalExtracted.appliesToIntent,
    sourceInboxId: params.inboxId,
    isActive: true,
    evalScore: null,
    createdAt: new Date().toISOString(),
  });

  return saved;
}
