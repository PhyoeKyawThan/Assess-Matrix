import { beforeEach, describe, expect, it, vi } from "vitest";
import { apiData } from "../client";
import { clearWorkflowCache, listAll, loadWorkflow, pagePath, peekWorkflow, writeWorkflow } from "./data";

vi.mock("react-native", () => ({ Platform: { OS: "web" } }));
vi.mock("expo-document-picker", () => ({}));
vi.mock("expo-file-system", () => ({}));
vi.mock("expo-sharing", () => ({}));
vi.mock("../client", () => ({ apiData: vi.fn(), apiRequest: vi.fn(), idempotencyKey: () => "workflow-test-idempotency" }));


describe("scoped workflow data", () => {
  beforeEach(() => { clearWorkflowCache(); vi.clearAllMocks(); });
  it("preserves existing search parameters and bounds page size", () => {
    expect(pagePath("/me/tasks", 2, 50)).toBe("/me/tasks?page=2&page_size=50");
    expect(pagePath("/assessment-plans?term_id=3", 1)).toBe("/assessment-plans?term_id=3&page=1&page_size=100");
  });
  it("deduplicates the same scoped read and clears cache across sessions", async () => {
    const load = vi.fn(async () => ({ rows: [1] }));
    const results = await Promise.all([loadWorkflow("student-a/tasks", load), loadWorkflow("student-a/tasks", load)]);
    expect(results[0]).toEqual(results[1]);
    expect(load).toHaveBeenCalledTimes(1);
    await loadWorkflow("student-b/tasks", load);
    expect(load).toHaveBeenCalledTimes(2);
    expect(peekWorkflow("student-a/tasks")).toEqual({ rows: [1] });
    clearWorkflowCache();
    expect(peekWorkflow("student-a/tasks")).toBeUndefined();
  });
  it("collects all available paginated choices", async () => {
    vi.mocked(apiData).mockImplementation(async (path) => ({
      results: [path.includes("page=1&") ? "a" : "b"],
      page: { total: 101, number: 1, size: 100, next: null, previous: null },
    }) as never);
    expect(await listAll("/me/offerings")).toEqual(["a", "b"]);
  });
  it("reuses the idempotency key after an ambiguous network failure", async () => {
    vi.mocked(apiData).mockRejectedValueOnce(new Error("network failed")).mockResolvedValueOnce({ id: "1" });
    const payload = { value: "same" };
    await expect(writeWorkflow("/action", "POST", payload, 1)).rejects.toThrow("network failed");
    await writeWorkflow("/action", "POST", payload, 1);
    expect(vi.mocked(apiData).mock.calls[0]?.[1]?.headers).toEqual(vi.mocked(apiData).mock.calls[1]?.[1]?.headers);
  });
  it("passes exact revision and idempotency headers, without changing request values", async () => {
    vi.mocked(apiData).mockResolvedValue({ id: "7" });
    await writeWorkflow("/assessment-items/7/marks", "PUT", { marks: [{ student_id: "8", total_mark: "9.00", grading_state: "graded" }] }, 2);
    expect(apiData).toHaveBeenCalledWith("/assessment-items/7/marks", {
      method: "PUT", headers: { "Idempotency-Key": "workflow-test-idempotency", "If-Match": '"2"' },
      body: JSON.stringify({ marks: [{ student_id: "8", total_mark: "9.00", grading_state: "graded" }] }),
    });
  });
});
