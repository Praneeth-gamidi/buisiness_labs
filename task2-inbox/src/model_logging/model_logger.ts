import type { ModelCallLog } from "../types";

const MODEL_PRICING_INR_PER_1M: Record<string, { input: number; output: number }> = {
  haiku: { input: 85, output: 425 },
  sonnet: { input: 255, output: 1275 },
  opus: { input: 1275, output: 6375 },
};

export function estimateCostInr(
  modelId: string,
  promptTokens: number,
  completionTokens: number
): number {
  const lowered = modelId.toLowerCase();
  let rates = MODEL_PRICING_INR_PER_1M["sonnet"] ?? { input: 255, output: 1275 };
  for (const [family, familyRates] of Object.entries(MODEL_PRICING_INR_PER_1M)) {
    if (lowered.includes(family)) {
      rates = familyRates;
      break;
    }
  }
  const cost =
    (promptTokens / 1_000_000) * rates.input +
    (completionTokens / 1_000_000) * rates.output;
  return Number(cost.toFixed(4));
}

export type ModelLogSink = (entry: Omit<ModelCallLog, "id">) => Promise<ModelCallLog>;

let activeSink: ModelLogSink | null = null;
const memoryLogs: ModelCallLog[] = [];

export function setModelLogSink(sink: ModelLogSink | null): void {
  activeSink = sink;
}

export async function logModelCall(params: {
  task?: string;
  modelId: string;
  promptVersion: string;
  promptTokens: number;
  completionTokens: number;
  latencyMs: number;
}): Promise<ModelCallLog> {
  const entry: Omit<ModelCallLog, "id"> = {
    task: params.task ?? "inbox",
    modelId: params.modelId,
    promptVersion: params.promptVersion,
    promptTokens: params.promptTokens,
    completionTokens: params.completionTokens,
    costInr: estimateCostInr(params.modelId, params.promptTokens, params.completionTokens),
    latencyMs: params.latencyMs,
    createdAt: new Date().toISOString(),
  };

  if (activeSink) {
    return activeSink(entry);
  }
  const saved: ModelCallLog = { id: memoryLogs.length + 1, ...entry };
  memoryLogs.push(saved);
  return saved;
}

export function getInMemoryModelLogs(): ModelCallLog[] {
  return [...memoryLogs];
}
