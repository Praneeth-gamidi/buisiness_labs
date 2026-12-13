import { z } from "zod";
import { CitationSchema } from "../types";

export const BrainSearchResultSchema = z.object({
  url: z.string(),
  title: z.string(),
  snippet: z.string(),
  score: z.number(),
  image_descriptions: z.array(z.string()).optional().default([]),
});
export type BrainSearchResult = z.infer<typeof BrainSearchResultSchema>;

export const BrainSearchResponseSchema = z.object({
  results: z.array(BrainSearchResultSchema),
});
export type BrainSearchResponse = z.infer<typeof BrainSearchResponseSchema>;

export const BrainAnswerResponseSchema = z.object({
  answer: z.string(),
  citations: z.array(CitationSchema),
  confidence: z.number().min(0).max(1),
  is_from_expert: z.boolean().optional().default(false),
  expert_task_id: z.number().nullable().optional().default(null),
});
export type BrainAnswerResponse = z.infer<typeof BrainAnswerResponseSchema>;

export const BrainExpertTaskResponseSchema = z.object({
  id: z.number(),
  question: z.string(),
  created_at: z.string(),
  resolved: z.boolean(),
});

export class BrainApiClient {
  private readonly baseUrl: string;
  private readonly apiKey: string;
  private readonly timeoutMs: number;

  constructor(baseUrl: string, apiKey: string, timeoutMs = 15000) {
    this.baseUrl = baseUrl.replace(/\/$/, "");
    this.apiKey = apiKey;
    this.timeoutMs = timeoutMs;
  }

  async health(): Promise<boolean> {
    try {
      const res = await fetch(`${this.baseUrl}/health`, {
        signal: AbortSignal.timeout(3000),
      });
      return res.ok;
    } catch {
      return false;
    }
  }

  async search(query: string, topK = 5): Promise<BrainSearchResponse> {
    return this.requestWithRetry(
      "/api/search",
      { query, top_k: topK },
      BrainSearchResponseSchema
    );
  }

  async answer(
    question: string,
    conversationHistory: Array<{ role: string; content: string }> = []
  ): Promise<BrainAnswerResponse> {
    return this.requestWithRetry(
      "/api/answer",
      { question, conversation_history: conversationHistory },
      BrainAnswerResponseSchema
    );
  }

  async listExpertTasks(resolved?: boolean): Promise<Array<z.infer<typeof BrainExpertTaskResponseSchema>>> {
    const query = resolved === undefined ? "" : `?resolved=${String(resolved)}`;
    const res = await fetch(`${this.baseUrl}/api/expert-tasks${query}`, {
      headers: { "X-API-Key": this.apiKey },
      signal: AbortSignal.timeout(this.timeoutMs),
    });
    if (!res.ok) {
      throw new Error(`Brain API /api/expert-tasks failed: ${res.status}`);
    }
    const json: unknown = await res.json();
    const parsed = z.object({ tasks: z.array(BrainExpertTaskResponseSchema) }).parse(json);
    return parsed.tasks;
  }

  private async requestWithRetry<T>(
    path: string,
    body: unknown,
    schema: z.ZodType<T, z.ZodTypeDef, unknown>,
    maxAttempts = 3
  ): Promise<T> {
    let lastError: unknown;
    for (let attempt = 0; attempt < maxAttempts; attempt++) {
      try {
        const res = await fetch(`${this.baseUrl}${path}`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-API-Key": this.apiKey,
          },
          body: JSON.stringify(body),
          signal: AbortSignal.timeout(this.timeoutMs),
        });
        if (!res.ok) {
          throw new Error(`Brain API ${path} returned HTTP ${res.status}`);
        }
        const json: unknown = await res.json();
        return schema.parse(json);
      } catch (err) {
        lastError = err;
        if (attempt < maxAttempts - 1) {
          await new Promise((r) => setTimeout(r, 300 * 2 ** attempt));
        }
      }
    }
    throw lastError instanceof Error ? lastError : new Error(String(lastError));
  }
}
