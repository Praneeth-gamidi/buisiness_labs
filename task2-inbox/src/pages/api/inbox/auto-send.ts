import type { NextApiRequest, NextApiResponse } from "next";
import { z } from "zod";
import { getInboxAdapter } from "../../../adapter/singleton";
import { AUTO_SEND_THRESHOLD, revokeAutoSend } from "../../../auto_send";
import { EmailIntentSchema } from "../../../types";

const RevokeSchema = z.object({
  intent: EmailIntentSchema,
  reason: z.string().min(3),
});

export default async function handler(
  req: NextApiRequest,
  res: NextApiResponse
): Promise<void> {
  const adapter = getInboxAdapter();

  if (req.method === "GET") {
    const rules = await adapter.listAutoSendRules();
    res.status(200).json({ rules, threshold: AUTO_SEND_THRESHOLD });
    return;
  }

  if (req.method === "POST") {
    const parsed = RevokeSchema.safeParse(req.body);
    if (!parsed.success) {
      res.status(400).json({ error: parsed.error.message });
      return;
    }
    const rule = await revokeAutoSend({
      adapter,
      intent: parsed.data.intent,
      reason: parsed.data.reason,
    });
    res.status(200).json({ rule });
    return;
  }

  res.status(405).json({ error: "Method not allowed" });
}
