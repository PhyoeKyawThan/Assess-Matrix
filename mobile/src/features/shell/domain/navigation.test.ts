import { describe, expect, it } from "vitest";

import { NAV_BY_ROLE } from "./navigation";

describe("role navigation", () => {
  it("keeps separate four-item mobile navigation for every role", () => {
    expect(Object.keys(NAV_BY_ROLE)).toEqual([
      "ADMIN",
      "LECTURER",
      "STUDENT_AFFAIRS",
      "STUDENT",
    ]);
    for (const items of Object.values(NAV_BY_ROLE)) {
      expect(items).toHaveLength(4);
      expect(new Set(items.map((item) => item.href)).size).toBe(4);
    }
  });
});
