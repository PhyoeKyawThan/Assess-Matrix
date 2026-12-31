import { afterEach, describe, expect, it, vi } from "vitest";
import { apiData } from "./client";

vi.mock("react-native", () => ({ Platform: { OS: "web" } }));
vi.mock("expo-secure-store", () => ({}));

describe("API no-content responses", () => {
  afterEach(() => vi.unstubAllGlobals());
  it("treats a successful 204 as success, not a malformed JSON envelope", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(null, { status: 204 })));
    await expect(apiData<void>("/auth/logout", { method: "POST", body: "{}" })).resolves.toBeUndefined();
  });
  it("still rejects malformed successful JSON", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response("{}", { status: 200 })));
    await expect(apiData("/me")).rejects.toThrow("unexpected response");
  });
});
