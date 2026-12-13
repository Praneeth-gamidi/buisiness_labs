import Anthropic from "@anthropic-ai/sdk";
import { getActiveLlmProvider, getEnvConfig, getModelForRole } from "../config";
import { logModelCall } from "../model_logging";

interface GroqChatResponse {
  choices?: Array<{ message?: { content?: string } }>;
  usage?: { prompt_tokens?: number; completion_tokens?: number };
}

export async function callLlmText(params: {
  role: "classify" | "draft" | "extract_lesson";
  promptVersion: string;
  prompt: string;
  maxTokens?: number;
}): Promise<string | null> {
  const provider = getActiveLlmProvider();
  if (provider === "offline") {
    return null;
  }

  const env = getEnvConfig();
  const model = getModelForRole(params.role, provider);
  const limit = Math.min(model.maxTokens, params.maxTokens ?? 1500);

  if (provider === "anthropic" && env.anthropicApiKey) {
    const client = new Anthropic({ apiKey: env.anthropicApiKey });
    const started = Date.now();
    const msg = await client.messages.create({
      model: model.id,
      max_tokens: limit,
      messages: [{ role: "user", content: params.prompt }],
    });
    await logModelCall({
      task: "inbox",
      modelId: model.id,
      promptVersion: params.promptVersion,
      promptTokens: msg.usage.input_tokens,
      completionTokens: msg.usage.output_tokens,
      latencyMs: Date.now() - started,
    });
    const first = msg.content[0];
    return first && first.type === "text" ? first.text : "";
  }

  if (provider === "groq" && env.groqApiKey) {
    const started = Date.now();
    const res = await fetch("https://api.groq.com/openai/v1/chat/completions", {
      method: "POST",
      headers: {
        Authorization: `Bearer ${env.groqApiKey}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        model: model.id,
        max_tokens: limit,
        temperature: 0.2,
        messages: [{ role: "user", content: params.prompt }],
      }),
      signal: AbortSignal.timeout(30000),
    });
    if (!res.ok) {
      throw new Error(`Groq API returned HTTP ${res.status}`);
    }
    const data = (await res.json()) as GroqChatResponse;
    await logModelCall({
      task: "inbox",
      modelId: model.id,
      promptVersion: params.promptVersion,
      promptTokens: data.usage?.prompt_tokens ?? 0,
      completionTokens: data.usage?.completion_tokens ?? 0,
      latencyMs: Date.now() - started,
    });
    return data.choices?.[0]?.message?.content ?? "";
  }

  return null;
}
