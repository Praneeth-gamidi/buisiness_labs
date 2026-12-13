import {
  getActiveLlmProvider,
  loadPromptTemplate,
  loadTenantConfig,
  renderPrompt,
} from "../config";
import { scanForPromptInjection } from "../security";
import {
  ClassificationResultSchema,
  type ClassificationResult,
  type EmailIntent,
  type RiskLevel,
  type Urgency,
} from "../types";
import { callLlmText } from "./llm";

export function extractJsonObject(raw: string): unknown {
  const trimmed = raw.trim();
  const fenced = trimmed.match(/```(?:json)?\s*([\s\S]*?)```/i);
  const candidate = fenced?.[1] ? fenced[1].trim() : trimmed;
  const start = candidate.indexOf("{");
  const end = candidate.lastIndexOf("}");
  if (start === -1 || end === -1 || end < start) {
    throw new Error("No JSON object found in model output");
  }
  return JSON.parse(candidate.slice(start, end + 1));
}

export function fallbackClassify(
  subject: string,
  body: string,
  injectionDetected: boolean
): ClassificationResult {
  const text = `${subject} ${body}`.toLowerCase();

  let intent: EmailIntent = "other";
  if (/\b(refund|money back|chargeback|cancel.*bill|reimburse)\b/.test(text)) {
    intent = "refund";
  } else if (/\b(broken|unacceptable|terrible|angry|complaint|escalate|bug|down|not working)\b/.test(text)) {
    intent = "complaint";
  } else if (/\b(quote|pricing|cost|how much|estimate|budget|package)\b/.test(text)) {
    intent = "quote";
  } else if (/\b(follow[- ]?up|status|update on|checking in|last week|previous ticket)\b/.test(text)) {
    intent = "follow_up";
  } else if (/\b(new project|redesign|migration|integrate|develop|build a|custom (module|marketplace|booking|sso|app|workflow))\b/.test(text)) {
    intent = "project_request";
  } else if (/\b(how to|how do i|where do i|where can i|configure|setting|setup|ssl|domain|stripe|menu|search)\b/.test(text)) {
    intent = "how_to";
  }

  let riskLevel: RiskLevel = "low";
  if (injectionDetected || intent === "refund" || intent === "complaint") {
    riskLevel = "high";
  } else if (intent === "project_request" || intent === "quote" || intent === "follow_up") {
    riskLevel = "medium";
  }

  let urgency: Urgency = "low";
  if (/\b(urgent|asap|immediately|emergency|down|broken|today|deadline)\b/.test(text)) {
    urgency = "high";
  } else if (intent === "refund" || intent === "complaint" || intent === "follow_up" || intent === "quote") {
    urgency = "medium";
  }

  const needsFollowUp =
    intent === "project_request" ||
    intent === "quote" ||
    intent === "follow_up" ||
    intent === "refund" ||
    intent === "complaint";

  return {
    intent,
    riskLevel,
    urgency,
    needsFollowUp,
    followUpReason: needsFollowUp ? `Requires follow-up tracking (${intent})` : "",
    summary: subject.slice(0, 120),
  };
}

export async function classifyEmail(params: {
  fromEmail: string;
  subject: string;
  body: string;
}): Promise<{
  classification: ClassificationResult;
  injectionDetected: boolean;
  injectionFlags: string[];
}> {
  const injection = scanForPromptInjection(params.subject, params.body);
  const provider = getActiveLlmProvider();

  if (provider === "offline") {
    return {
      classification: fallbackClassify(params.subject, params.body, injection.detected),
      injectionDetected: injection.detected,
      injectionFlags: injection.flags,
    };
  }

  const tenant = loadTenantConfig();
  const tmpl = loadPromptTemplate("v1_classify");
  const prompt = renderPrompt(tmpl, {
    company_name: tenant.name,
    from_email: params.fromEmail,
    subject: params.subject,
    body: injection.sanitizedBody,
  });

  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      const text = await callLlmText({
        role: "classify",
        promptVersion: tmpl.version,
        prompt,
        maxTokens: 512,
      });
      if (!text) break;
      const parsed = ClassificationResultSchema.parse(extractJsonObject(text));

      // Enforce high risk if injection detected or refund/complaint
      if (injection.detected || parsed.intent === "refund" || parsed.intent === "complaint") {
        parsed.riskLevel = "high";
      }

      return {
        classification: parsed,
        injectionDetected: injection.detected,
        injectionFlags: injection.flags,
      };
    } catch {
      if (attempt < 2) {
        await new Promise((r) => setTimeout(r, 300 * 2 ** attempt));
      }
    }
  }

  return {
    classification: fallbackClassify(params.subject, params.body, injection.detected),
    injectionDetected: injection.detected,
    injectionFlags: injection.flags,
  };
}
