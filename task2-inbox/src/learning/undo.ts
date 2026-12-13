import type { InboxAdapter } from "../adapter";
import type { Lesson } from "../types";

export async function undoLesson(
  adapter: InboxAdapter,
  lessonId: number
): Promise<Lesson | null> {
  const existing = await adapter.getLesson(lessonId);
  if (!existing) return null;
  return adapter.saveLesson({
    ...existing,
    isActive: false,
  });
}

export async function restoreLesson(
  adapter: InboxAdapter,
  lessonId: number
): Promise<Lesson | null> {
  const existing = await adapter.getLesson(lessonId);
  if (!existing) return null;
  return adapter.saveLesson({
    ...existing,
    isActive: true,
  });
}
