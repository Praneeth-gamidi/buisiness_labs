import fs from "node:fs";
import path from "node:path";

export interface TenantConfig {
  name: string;
  email: {
    tone: string;
    greeting: string;
    sign_off: string;
    company_name: string;
  };
  policies: {
    refund_policy: string;
    support_hours: string;
    escalation_contact: string;
  };
}

export interface ModelAssignmentConfig {
  models: Record<string, { id: string; max_tokens: number }>;
  groqModels: Record<string, { id: string; max_tokens: number }>;
  taskAssignments: {
    classify: string;
    draft: string;
    extract_lesson: string;
  };
}

export interface PromptTemplate {
  version: string;
  modelRole: string;
  body: string;
}

function parseSimpleYamlKeyValues(content: string): Record<string, string> {
  const result: Record<string, string> = {};
  const stack: string[] = [];

  for (const rawLine of content.split(/\r?\n/)) {
    const trimmed = rawLine.trim();
    if (!trimmed || trimmed.startsWith("#")) continue;

    const indent = rawLine.search(/\S/);
    const depth = Math.floor(indent / 2);
    while (stack.length > depth) stack.pop();

    const colonIdx = trimmed.indexOf(":");
    if (colonIdx === -1) continue;

    const key = trimmed.slice(0, colonIdx).trim();
    let val = trimmed.slice(colonIdx + 1).trim();

    if (!val) {
      stack.push(key);
    } else {
      val = val.replace(/^["']|["']$/g, "");
      const fullKey = [...stack, key].join(".");
      result[fullKey] = val;
    }
  }
  return result;
}

function getRepoRoot(): string {
  const cwd = process.cwd();
  if (fs.existsSync(path.join(cwd, "config", "tenant.yaml"))) {
    return cwd;
  }
  const parent = path.resolve(cwd, "..");
  if (fs.existsSync(path.join(parent, "config", "tenant.yaml"))) {
    return parent;
  }
  return cwd;
}

export function getTaskRoot(): string {
  const cwd = process.cwd();
  if (fs.existsSync(path.join(cwd, "prompts"))) {
    return cwd;
  }
  const candidate = path.join(cwd, "task2-inbox");
  if (fs.existsSync(path.join(candidate, "prompts"))) {
    return candidate;
  }
  return cwd;
}

export function loadTenantConfig(): TenantConfig {
  const root = getRepoRoot();
  const filePath = path.join(root, "config", "tenant.yaml");
  const defaults: TenantConfig = {
    name: "Business Labs",
    email: {
      tone: "professional and friendly",
      greeting: "Hi",
      sign_off: "Best regards",
      company_name: "Business Labs",
    },
    policies: {
      refund_policy: "Refunds are processed within 5-7 business days.",
      support_hours: "9 AM - 5 PM EST, Monday through Friday",
      escalation_contact: "support@businesslabs.com",
    },
  };

  if (!fs.existsSync(filePath)) return defaults;
  const kv = parseSimpleYamlKeyValues(fs.readFileSync(filePath, "utf-8"));
  return {
    name: kv["name"] ?? defaults.name,
    email: {
      tone: kv["email.tone"] ?? defaults.email.tone,
      greeting: kv["email.greeting"] ?? defaults.email.greeting,
      sign_off: kv["email.sign_off"] ?? defaults.email.sign_off,
      company_name: kv["email.company_name"] ?? defaults.email.company_name,
    },
    policies: {
      refund_policy: kv["policies.refund_policy"] ?? defaults.policies.refund_policy,
      support_hours: kv["policies.support_hours"] ?? defaults.policies.support_hours,
      escalation_contact: kv["policies.escalation_contact"] ?? defaults.policies.escalation_contact,
    },
  };
}

export function loadModelConfig(): ModelAssignmentConfig {
  const root = getRepoRoot();
  const filePath = path.join(root, "config", "models.yaml");
  const defaults: ModelAssignmentConfig = {
    models: {
      fast: { id: "claude-haiku-5-5", max_tokens: 1024 },
      standard: { id: "claude-sonnet-5-5", max_tokens: 4096 },
      complex: { id: "claude-opus-5-5", max_tokens: 4096 },
    },
    groqModels: {
      fast: { id: "openai/gpt-oss-20b", max_tokens: 1024 },
      standard: { id: "openai/gpt-oss-120b", max_tokens: 4096 },
      complex: { id: "qwen/qwen3.8-27b", max_tokens: 4096 },
    },
    taskAssignments: {
      classify: "fast",
      draft: "standard",
      extract_lesson: "standard",
    },
  };

  if (!fs.existsSync(filePath)) return defaults;
  const kv = parseSimpleYamlKeyValues(fs.readFileSync(filePath, "utf-8"));

  return {
    models: {
      fast: {
        id: kv["models.fast.id"] ?? "claude-haiku-5-5",
        max_tokens: Number(kv["models.fast.max_tokens"] ?? "1024"),
      },
      standard: {
        id: kv["models.standard.id"] ?? "claude-sonnet-5-5",
        max_tokens: Number(kv["models.standard.max_tokens"] ?? "4096"),
      },
      complex: {
        id: kv["models.complex.id"] ?? "claude-opus-5-5",
        max_tokens: Number(kv["models.complex.max_tokens"] ?? "4096"),
      },
    },
    groqModels: {
      fast: {
        id: kv["groq_models.fast.id"] ?? "openai/gpt-oss-20b",
        max_tokens: Number(kv["groq_models.fast.max_tokens"] ?? "1024"),
      },
      standard: {
        id: kv["groq_models.standard.id"] ?? "openai/gpt-oss-120b",
        max_tokens: Number(kv["groq_models.standard.max_tokens"] ?? "4096"),
      },
      complex: {
        id: kv["groq_models.complex.id"] ?? "qwen/qwen3.8-27b",
        max_tokens: Number(kv["groq_models.complex.max_tokens"] ?? "4096"),
      },
    },
    taskAssignments: {
      classify: kv["task_assignments.task2.classify"] ?? "fast",
      draft: kv["task_assignments.task2.draft"] ?? "standard",
      extract_lesson: kv["task_assignments.task2.extract_lesson"] ?? "standard",
    },
  };
}

export type ActiveLlmProvider = "anthropic" | "groq" | "offline";

export function getActiveLlmProvider(): ActiveLlmProvider {
  const env = getEnvConfig();
  const pref = env.llmProvider.toLowerCase().trim();
  if (pref === "anthropic" && env.anthropicApiKey) return "anthropic";
  if (pref === "groq" && env.groqApiKey) return "groq";
  if (env.anthropicApiKey) return "anthropic";
  if (env.groqApiKey) return "groq";
  return "offline";
}

export function getModelForRole(
  role: "classify" | "draft" | "extract_lesson",
  providerOverride?: ActiveLlmProvider
): {
  id: string;
  maxTokens: number;
} {
  const provider = providerOverride ?? getActiveLlmProvider();
  const cfg = loadModelConfig();
  const tier = cfg.taskAssignments[role];
  const map = provider === "groq" ? cfg.groqModels : cfg.models;
  const fallback =
    provider === "groq"
      ? { id: "openai/gpt-oss-120b", max_tokens: 2048 }
      : { id: "claude-sonnet-5-5", max_tokens: 2048 };
  const entry = map[tier] ?? map["standard"] ?? fallback;
  return { id: entry.id, maxTokens: entry.max_tokens };
}

export function loadPromptTemplate(name: string): PromptTemplate {
  const promptPath = path.join(getTaskRoot(), "prompts", `${name}.md`);
  if (!fs.existsSync(promptPath)) {
    throw new Error(`Prompt file not found: ${promptPath}`);
  }
  const raw = fs.readFileSync(promptPath, "utf-8");
  let version = name;
  let modelRole = "standard";
  let body = raw;

  if (raw.startsWith("---")) {
    const parts = raw.split("---");
    if (parts.length >= 3) {
      const header = parts[1] ?? "";
      body = parts.slice(2).join("---").trimStart();
      for (const line of header.split(/\r?\n/)) {
        const idx = line.indexOf(":");
        if (idx === -1) continue;
        const k = line.slice(0, idx).trim();
        const v = line.slice(idx + 1).trim();
        if (k === "version") version = v;
        if (k === "model_role") modelRole = v;
      }
    }
  }
  return { version, modelRole, body };
}

export function renderPrompt(template: PromptTemplate, vars: Record<string, string>): string {
  let out = template.body;
  for (const [k, v] of Object.entries(vars)) {
    out = out.replaceAll(`{{${k}}}`, v);
  }
  return out;
}

function readRootDotEnv(): Record<string, string> {
  if (process.env["VITEST"]) return {};
  const envPath = path.join(getRepoRoot(), ".env");
  const out: Record<string, string> = {};
  if (!fs.existsSync(envPath)) return out;
  for (const rawLine of fs.readFileSync(envPath, "utf-8").split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line || line.startsWith("#")) continue;
    const eq = line.indexOf("=");
    if (eq === -1) continue;
    const k = line.slice(0, eq).trim();
    const v = line.slice(eq + 1).trim().replace(/^["']|["']$/g, "");
    if (k) out[k] = v;
  }
  return out;
}

export function getEnvConfig(): {
  anthropicApiKey: string;
  groqApiKey: string;
  llmProvider: string;
  brainApiUrl: string;
  brainApiKey: string;
} {
  const fileEnv = readRootDotEnv();
  return {
    anthropicApiKey: process.env["ANTHROPIC_API_KEY"] || fileEnv["ANTHROPIC_API_KEY"] || "",
    groqApiKey: process.env["GROQ_API_KEY"] || fileEnv["GROQ_API_KEY"] || "",
    llmProvider: process.env["LLM_PROVIDER"] || fileEnv["LLM_PROVIDER"] || "auto",
    brainApiUrl: process.env["BRAIN_API_URL"] || fileEnv["BRAIN_API_URL"] || "http://localhost:8001",
    brainApiKey: process.env["BRAIN_API_KEY"] || fileEnv["BRAIN_API_KEY"] || "dev-key",
  };
}
