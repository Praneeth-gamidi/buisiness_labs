import type { NextApiRequest, NextApiResponse } from "next";
import { z } from "zod";
import { getInboxAdapter } from "../../../adapter/singleton";
import { InboxPipeline } from "../../../pipeline";

const SendRequestSchema = z.object({
  inboxId: z.number().int().positive(),
  action: z.enum(["send", "skip"]),
  finalReply: z.string().optional(),
});

export default async function handler(
  req: NextApiRequest,
  res: NextApiResponse
): Promise<void> {
  if (req.method !== "POST") {
    res.status(405).json({ error: "Method not allowed" });
    return;
  }

  const parsed = SendRequestSchema.safeParse(req.body);
  if (!parsed.success) {
    res.status(400).json({ error: parsed.error.message });
    return;
  }

  const adapter = getInboxAdapter();
  const pipeline = new InboxPipeline(adapter);

  try {
    if (parsed.data.action === "skip") {
      const skipped = await pipeline.skipItem(parsed.data.inboxId);
      res.status(200).json({ item: skipped, learnedLesson: null });
      return;
    }

    if (!parsed.data.finalReply || !parsed.data.finalReply.trim()) {
      res.status(400).json({ error: "finalReply is required when sending" });
      return;
    }

    const result = await pipeline.sendHumanReply({
      inboxId: parsed.data.inboxId,
      finalReply: parsed.data.finalReply,
    });
    res.status(200).json(result);
  } catch (err) {
    const msg = err instanceof Error ? err.message : String(err);
    res.status(404).json({ error: msg });
  }
}
