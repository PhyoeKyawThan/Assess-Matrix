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
      expect(items.filter((item) => !item.mobileHeader)).toHaveLength(4);
      expect(new Set(items.map((item) => item.href)).size).toBe(items.length);
    }
  });

  it("offers the Modules sidebar and mobile header link only to academic administrators", () => {
    expect(NAV_BY_ROLE.ADMIN.filter((item) => item.mobileHeader).map((item) => item.href))
      .toEqual(["/admin/modules"]);
    expect(NAV_BY_ROLE.STUDENT_AFFAIRS.filter((item) => item.mobileHeader).map((item) => item.href))
      .toEqual(["/student-affairs/modules"]);
    expect(NAV_BY_ROLE.LECTURER.some((item) => item.label === "Modules")).toBe(false);
    expect(NAV_BY_ROLE.STUDENT.some((item) => item.label === "Modules")).toBe(false);
  });
});
