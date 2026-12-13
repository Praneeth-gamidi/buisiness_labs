import { getEnvConfig } from "../config";
import {
  BrainApiClient,
  type BrainAnswerResponse,
  type BrainSearchResponse,
} from "../openapi/brain-client";

export interface BrainLookupResult {
  reachable: boolean;
  answer: string;
  confidence: number;
  isFromExpert: boolean;
  expertTaskId: number | null;
  citations: Array<{ url: string; title: string; relevance: number }>;
  searchSnippets: Array<{ title: string; url: string; snippet: string }>;
}

export class BrainClient {
  private readonly client: BrainApiClient;

  constructor(baseUrl?: string, apiKey?: string) {
    const env = getEnvConfig();
    this.client = new BrainApiClient(
      baseUrl ?? env.brainApiUrl,
      apiKey ?? env.brainApiKey
    );
  }

  async lookup(query: string): Promise<BrainLookupResult> {
    try {
      const answerRes: BrainAnswerResponse = await this.client.answer(query);
      let searchSnippets: Array<{ title: string; url: string; snippet: string }> = [];
      try {
        const searchRes: BrainSearchResponse = await this.client.search(query, 3);
        searchSnippets = searchRes.results.map((r) => ({
          title: r.title,
          url: r.url,
          snippet: r.snippet,
        }));
      } catch {
        searchSnippets = [];
      }

      return {
        reachable: true,
        answer: answerRes.answer,
        confidence: answerRes.confidence,
        isFromExpert: answerRes.is_from_expert,
        expertTaskId: answerRes.expert_task_id ?? null,
        citations: answerRes.citations,
        searchSnippets,
      };
    } catch {
      return {
        reachable: false,
        answer:
          "Knowledge Brain service is currently unreachable. Flagging for human verification.",
        confidence: 0,
        isFromExpert: false,
        expertTaskId: null,
        citations: [],
        searchSnippets: [],
      };
    }
  }
}
