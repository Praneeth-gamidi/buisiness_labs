import type { NextApiRequest, NextApiResponse } from "next";
import { z } from "zod";
import { getInboxAdapter } from "../../../adapter/singleton";
import { InboxPipeline } from "../../../pipeline";
import { InboxStatusSchema, RawEmailInputSchema } from "../../../types";

const ProcessBatchSchema = z.object({
  limit: z.number().int().min(1).max(100).optional(),
  email: RawEmailInputSchema.optional(),
});

export default async function handler(
  req: NextApiRequest,
  res: NextApiResponse
): Promise<void> {
  const adapter = getInboxAdapter();

  if (req.method === "GET") {
    const rawStatus = req.query["status"];
    const status =
      typeof rawStatus === "string" && rawStatus !== "all"
        ? InboxStatusSchema.parse(rawStatus)
        : undefined;
    const items = await adapter.listInboxItems(status);
    const rawEmails = await adapter.getRawEmails();
    const modelLogs = await adapter.listModelLogs();
    res.status(200).json({
      items,
      seededCount: rawEmails.length,
      modelLogsCount: modelLogs.length,
      totalCostInr: Number(
        modelLogs.reduce((sum, l) => sum + l.costInr, 0).toFixed(4)
      ),
    });
    return;
  }

  if (req.method === "POST") {
    const parsed = ProcessBatchSchema.safeParse(req.body ?? {});
    if (!parsed.success) {
      res.status(400).json({ error: parsed.error.message });
      return;
    }

    const pipeline = new InboxPipeline(adapter);
    if (parsed.data.email) {
      await adapter.seedRawEmails([parsed.data.email]);
      const processed = await pipeline.processEmail(parsed.data.email);
      res.status(200).json({ processed: [processed] });
      return;
    }

    const rawEmails = await adapter.getRawEmails();
    const limit = parsed.data.limit ?? 10;
    const processed = [];
    for (const raw of rawEmails) {
      const existing = await adapter.getInboxItemByExternalId(raw.externalId);
      if (existing) continue;
      processed.push(await pipeline.processEmail(raw));
      if (processed.length >= limit) break;
    }
    res.status(200).json({ processed, count: processed.length });
    return;
  }

  res.status(405).json({ error: "Method not allowed" });
}
