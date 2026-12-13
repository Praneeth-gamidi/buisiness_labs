import type { InboxAdapter } from "../adapter";
import type { AutoSendRule, EmailIntent } from "../types";

export async function revokeAutoSend(params: {
  adapter: InboxAdapter;
  intent: EmailIntent;
  reason: string;
}): Promise<AutoSendRule> {
  const existing = await params.adapter.getAutoSendRule(params.intent);
  return params.adapter.saveAutoSendRule({
    ...(existing ? { id: existing.id } : {}),
    intent: params.intent,
    consecutiveSends: 0,
    isActive: false,
    revokedAt: new Date().toISOString(),
    revokedReason: params.reason,
  });
}

export async function checkQualityDropAndRevoke(params: {
  adapter: InboxAdapter;
  intent: EmailIntent;
  qualityScore: number;
  threshold?: number;
}): Promise<{ revoked: boolean; rule: AutoSendRule | null }> {
  const limit = params.threshold ?? 0.7;
  const existing = await params.adapter.getAutoSendRule(params.intent);
  if (!existing || !existing.isActive) {
    return { revoked: false, rule: existing };
  }
  if (params.qualityScore < limit) {
    const updated = await revokeAutoSend({
      adapter: params.adapter,
      intent: params.intent,
      reason: `Quality score dropped to ${params.qualityScore.toFixed(2)} (< ${limit.toFixed(2)})`,
    });
    return { revoked: true, rule: updated };
  }
  return { revoked: false, rule: existing };
}
