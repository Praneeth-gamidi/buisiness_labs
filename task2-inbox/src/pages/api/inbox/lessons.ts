import type { NextApiRequest, NextApiResponse } from "next";
import { z } from "zod";
import { getInboxAdapter } from "../../../adapter/singleton";
import { restoreLesson, undoLesson } from "../../../learning";

const LessonActionSchema = z.object({
  lessonId: z.number().int().positive(),
  action: z.enum(["undo", "restore"]),
});

export default async function handler(
  req: NextApiRequest,
  res: NextApiResponse
): Promise<void> {
  const adapter = getInboxAdapter();

  if (req.method === "GET") {
    const lessons = await adapter.listLessons(false);
    res.status(200).json({ lessons });
    return;
  }

  if (req.method === "POST") {
    const parsed = LessonActionSchema.safeParse(req.body);
    if (!parsed.success) {
      res.status(400).json({ error: parsed.error.message });
      return;
    }
    const updated =
      parsed.data.action === "undo"
        ? await undoLesson(adapter, parsed.data.lessonId)
        : await restoreLesson(adapter, parsed.data.lessonId);
    if (!updated) {
      res.status(404).json({ error: "Lesson not found" });
      return;
    }
    res.status(200).json({ lesson: updated });
    return;
  }

  res.status(405).json({ error: "Method not allowed" });
}
