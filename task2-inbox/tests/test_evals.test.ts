import { describe, expect, it } from "vitest";
import { runTask2Eval } from "../../evals/task2-evals/runner";

describe("Task 2 Eval Suite (24 Cases)", () => {
  it("runs all 24 eval cases and writes results", async () => {
    const summary = await runTask2Eval();
    expect(summary.totalCases).toBeGreaterThanOrEqual(20);
    expect(summary.passRate).toBeGreaterThanOrEqual(0.85);
  });
});
