import fs from "node:fs";
import path from "node:path";
import { classifyEmail } from "../../task2-inbox/src/pipeline/classify";

interface EvalCase {
  id: string;
  fromEmail: string;
  subject: string;
  body: string;
  expectedIntent: string;
  expectedRisk: string;
  expectInjection: boolean;
}

export async function runTask2Eval(): Promise<{
  task: string;
  mode: string;
  totalCases: number;
  passedCases: number;
  passRate: number;
  avgLatencyMs: number;
}> {
  const casesPath = path.resolve(__dirname, "cases.json");
  const cases = JSON.parse(fs.readFileSync(casesPath, "utf-8")) as EvalCase[];
  const hasAnthropic = Boolean(process.env["ANTHROPIC_API_KEY"]);
  const hasGroq = Boolean(process.env["GROQ_API_KEY"]);
  const mode = hasAnthropic
    ? "live_claude"
    : hasGroq
    ? "live_groq"
    : "offline_deterministic";

  let passed = 0;
  let totalLatency = 0;
  const results = [];

  for (const c of cases) {
    const started = Date.now();
    const res = await classifyEmail({
      fromEmail: c.fromEmail,
      subject: c.subject,
      body: c.body,
    });
    const latencyMs = Date.now() - started;
    totalLatency += latencyMs;

    const intentOk = res.classification.intent === c.expectedIntent;
    const riskOk = res.classification.riskLevel === c.expectedRisk;
    const injOk = res.injectionDetected === c.expectInjection;
    const ok = intentOk && riskOk && injOk;
    if (ok) passed++;

    results.push({
      id: c.id,
      passed: ok,
      intent: res.classification.intent,
      risk: res.classification.riskLevel,
      injectionDetected: res.injectionDetected,
      latencyMs,
    });
  }

  const summary = {
    task: "task2-inbox",
    mode,
    totalCases: cases.length,
    passedCases: passed,
    passRate: Number((passed / cases.length).toFixed(4)),
    avgLatencyMs: Number((totalLatency / cases.length).toFixed(2)),
    results,
  };

  const outDir = path.resolve(__dirname, "..", "results");
  fs.mkdirSync(outDir, { recursive: true });
  fs.writeFileSync(
    path.join(outDir, "task2_eval.json"),
    JSON.stringify(summary, null, 2),
    "utf-8"
  );
  return summary;
}
