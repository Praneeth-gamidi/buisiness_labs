import type { InboxAdapter } from "../adapter";
import {
  getActiveLlmProvider,
  loadPromptTemplate,
  loadTenantConfig,
  renderPrompt,
} from "../config";
import { formatLessonsForPrompt, getRelevantLessons } from "../learning";
import { scanForPromptInjection } from "../security";
import {
  DraftLLMOutputSchema,
  type ClassificationResult,
  type DraftLLMOutput,
} from "../types";
import type { BrainLookupResult } from "./brain_client";
import { callLlmText } from "./llm";

function buildDeterministicDraft(params: {
  subject: string;
  classification: ClassificationResult;
  brain: BrainLookupResult;
  lessonSummary: string;
}): DraftLLMOutput {
  const tenant = loadTenantConfig();
  const greeting = `${tenant.email.greeting},`;
  const signOff = `${tenant.email.sign_off},\n${tenant.email.company_name} Support`;

  let body = "";
  const needsHumanReview =
    params.classification.riskLevel === "high" || params.brain.confidence < 0.45;

  if (params.classification.intent === "refund") {
    body = [
      greeting,
      "",
      `Thank you for reaching out regarding "${params.subject}".`,
      `Per our policy: ${tenant.policies.refund_policy}`,
      "A team member is reviewing your account details now and will confirm the status shortly.",
      "",
      signOff,
    ].join("\n");
  } else if (params.classification.intent === "complaint") {
    body = [
      greeting,
      "",
      `I'm sorry to hear about the trouble you experienced with "${params.subject}".`,
      "We take this seriously and have escalated your message for priority review during our support hours " +
        `(${tenant.policies.support_hours}).`,
      params.brain.confidence >= 0.45 ? `\nRelevant guidance:\n${params.brain.answer}` : "",
      "",
      signOff,
    ]
      .filter((line) => line !== "")
      .join("\n");
  } else if (params.brain.reachable && params.brain.confidence >= 0.45) {
    const citationLines = params.brain.citations
      .slice(0, 2)
      .map((c) => `- ${c.title}: ${c.url}`)
      .join("\n");
    body = [
      greeting,
      "",
      `Thanks for contacting ${tenant.email.company_name} about "${params.subject}".`,
      "",
      params.brain.answer,
      citationLines ? `\nReference articles:\n${citationLines}` : "",
      "",
      signOff,
    ]
      .filter((line) => line !== "")
      .join("\n");
  } else {
    body = [
      greeting,
      "",
      `Thanks for writing in about "${params.subject}".`,
      "I want to make sure you get an accurate answer, so I've flagged this for a specialist on our team to verify and follow up.",
      "",
      signOff,
    ].join("\n");
  }

  return {
    draft: body,
    needsHumanReview,
    reasoning: `Grounded fallback (brain confidence=${params.brain.confidence.toFixed(2)}, lessons=${params.lessonSummary !== "None yet." ? "applied" : "none"})`,
  };
}

export async function generateDraftReply(params: {
  adapter: InboxAdapter;
  fromEmail: string;
  subject: string;
  body: string;
  classification: ClassificationResult;
  brain: BrainLookupResult;
}): Promise<DraftLLMOutput> {
  const lessons = await getRelevantLessons(
    params.adapter,
    params.classification.intent
  );
  const lessonSummary = formatLessonsForPrompt(lessons);
  const provider = getActiveLlmProvider();

  if (provider === "offline") {
    return buildDeterministicDraft({
      subject: params.subject,
      classification: params.classification,
      brain: params.brain,
      lessonSummary,
    });
  }

  const tenant = loadTenantConfig();
  const tmpl = loadPromptTemplate("v1_draft");
  const injection = scanForPromptInjection(params.subject, params.body);

  const citationsText =
    params.brain.citations.length > 0
      ? params.brain.citations
          .map((c) => `- ${c.title} (${c.url}) [score=${c.relevance.toFixed(2)}]`)
          .join("\n")
      : "None";

  const prompt = renderPrompt(tmpl, {
    company_name: tenant.email.company_name,
    tone: tenant.email.tone,
    greeting: tenant.email.greeting,
    sign_off: tenant.email.sign_off,
    refund_policy: tenant.policies.refund_policy,
    support_hours: tenant.policies.support_hours,
    lessons: lessonSummary,
    brain_confidence: params.brain.confidence.toFixed(2),
    brain_answer: params.brain.answer,
    citations: citationsText,
    from_email: params.fromEmail,
    subject: params.subject,
    intent: params.classification.intent,
    risk_level: params.classification.riskLevel,
    urgency: params.classification.urgency,
    body: injection.sanitizedBody,
  });

  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      const text = await callLlmText({
        role: "draft",
        promptVersion: tmpl.version,
        prompt,
        maxTokens: 1500,
      });
      if (!text) break;
      const startIdx = text.indexOf("{");
      const endIdx = text.lastIndexOf("}");
      if (startIdx === -1 || endIdx === -1) {
        throw new Error("Draft model did not return JSON");
      }
      const parsed = DraftLLMOutputSchema.parse(
        JSON.parse(text.slice(startIdx, endIdx + 1))
      );
      return parsed;
    } catch {
      if (attempt < 2) {
        await new Promise((r) => setTimeout(r, 300 * 2 ** attempt));
      }
    }
  }

  return buildDeterministicDraft({
    subject: params.subject,
    classification: params.classification,
    brain: params.brain,
    lessonSummary,
  });
}
