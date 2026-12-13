import type { InboxAdapter } from "../adapter";
import type { EmailIntent, Lesson } from "../types";

export async function getRelevantLessons(
  adapter: InboxAdapter,
  intent: EmailIntent
): Promise<Lesson[]> {
  const active = await adapter.listLessons(true);
  return active.filter(
    (l) => l.appliesToIntent === "all" || l.appliesToIntent === intent
  );
}

export function formatLessonsForPrompt(lessons: Lesson[]): string {
  if (lessons.length === 0) {
    return "None yet.";
  }
  return lessons
    .slice(0, 10)
    .map((l, idx) => `${idx + 1}. [${l.lessonType}] ${l.content}`)
    .join("\n");
}

/**
 * Measure whether a lesson improves or maintains draft alignment against human replies.
 * If evalScore drops below threshold (0.60), deactivate the lesson automatically (eval guard).
 */
export async function evaluateAndGuardLesson(params: {
  adapter: InboxAdapter;
  lessonId: number;
  beforeScore: number;
  afterScore: number;
}): Promise<{ lesson: Lesson | null; kept: boolean }> {
  const lesson = await params.adapter.getLesson(params.lessonId);
  if (!lesson) {
    return { lesson: null, kept: false };
  }
  const kept = params.afterScore >= params.beforeScore && params.afterScore >= 0.6;
  const updated = await params.adapter.saveLesson({
    ...lesson,
    evalScore: Number(params.afterScore.toFixed(2)),
    isActive: kept,
  });
  return { lesson: updated, kept };
}
