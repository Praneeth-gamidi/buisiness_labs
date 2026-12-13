import type { InboxAdapter } from "../adapter";
import { normalizedSimilarity } from "../learning/extract";
import type { AutoSendRule, EmailIntent, RiskLevel } from "../types";

export const AUTO_SEND_THRESHOLD = 20;
export const UNMODIFIED_SIMILARITY_THRESHOLD = 0.98;

const DISALLOWED_AUTO_SEND_INTENTS: ReadonlySet<EmailIntent> = new Set([
  "refund",
  "complaint",
]);

export function isIntentEligibleForAutoSend(
  intent: EmailIntent,
  riskLevel: RiskLevel,
  injectionDetected: boolean
): boolean {
  if (injectionDetected) return false;
  if (riskLevel === "high") return false;
  if (DISALLOWED_AUTO_SEND_INTENTS.has(intent)) return false;
  return true;
}

export async function recordHumanSendForAutoSend(params: {
  adapter: InboxAdapter;
  intent: EmailIntent;
  riskLevel: RiskLevel;
  injectionDetected: boolean;
  originalDraft: string;
  finalReply: string;
}): Promise<AutoSendRule> {
  const existing = await params.adapter.getAutoSendRule(params.intent);
  const unmodified =
    params.originalDraft.trim().length > 0 &&
    normalizedSimilarity(params.originalDraft, params.finalReply) >=
      UNMODIFIED_SIMILARITY_THRESHOLD;

  if (
    !isIntentEligibleForAutoSend(
      params.intent,
      params.riskLevel,
      params.injectionDetected
    )
  ) {
    return params.adapter.saveAutoSendRule({
      ...(existing ? { id: existing.id } : {}),
      intent: params.intent,
      consecutiveSends: 0,
      isActive: false,
      revokedAt: existing?.isActive ? new Date().toISOString() : existing?.revokedAt ?? null,
      revokedReason: existing?.isActive
        ? "High-risk email prevented auto-send"
        : existing?.revokedReason ?? null,
    });
  }

  if (!unmodified) {
    const wasActive = existing?.isActive ?? false;
    return params.adapter.saveAutoSendRule({
      ...(existing ? { id: existing.id } : {}),
      intent: params.intent,
      consecutiveSends: 0,
      isActive: false,
      revokedAt: wasActive ? new Date().toISOString() : existing?.revokedAt ?? null,
      revokedReason: wasActive
        ? "Human edited draft — auto-send freedom revoked until 20 new unmodified sends"
        : existing?.revokedReason ?? null,
    });
  }

  const nextCount = (existing?.consecutiveSends ?? 0) + 1;
  const isNowActive = nextCount >= AUTO_SEND_THRESHOLD;

  return params.adapter.saveAutoSendRule({
    ...(existing ? { id: existing.id } : {}),
    intent: params.intent,
    consecutiveSends: nextCount,
    isActive: isNowActive,
    revokedAt: existing?.revokedAt ?? null,
    revokedReason: existing?.revokedReason ?? null,
  });
}

export async function canAutoSendEmail(params: {
  adapter: InboxAdapter;
  intent: EmailIntent;
  riskLevel: RiskLevel;
  injectionDetected: boolean;
  brainConfidence: number;
}): Promise<boolean> {
  if (
    !isIntentEligibleForAutoSend(
      params.intent,
      params.riskLevel,
      params.injectionDetected
    )
  ) {
    return false;
  }
  if (params.brainConfidence < 0.45) {
    return false;
  }
  const rule = await params.adapter.getAutoSendRule(params.intent);
  return Boolean(rule?.isActive && rule.consecutiveSends >= AUTO_SEND_THRESHOLD);
}
