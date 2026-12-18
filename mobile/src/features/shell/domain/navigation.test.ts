import { describe, expect, it } from "vitest";

import { NAV_BY_ROLE } from "./navigation";

describe("role navigation", () => {
  it("keeps separate role navigation and exposes all implemented native routes", () => {
    expect(Object.keys(NAV_BY_ROLE)).toEqual([
      "ADMIN",
      "LECTURER",
      "STUDENT_AFFAIRS",
      "STUDENT",
    ]);
    expect(NAV_BY_ROLE.ADMIN.find((item) => item.href === "/admin/yearly-lecturers")?.label).toBe("Module assignments");
    expect(NAV_BY_ROLE.ADMIN.map((item) => item.href)).toContain("/admin/students");
    expect(NAV_BY_ROLE.STUDENT_AFFAIRS.map((item) => item.href)).toContain("/student-affairs/prepare-next-term");
    expect(NAV_BY_ROLE.STUDENT_AFFAIRS.map((item) => item.href)).toContain("/student-affairs/students");
    expect(NAV_BY_ROLE.STUDENT_AFFAIRS.map((item) => item.href)).toContain("/student-affairs/publication");
    expect(NAV_BY_ROLE.STUDENT.map((item) => item.href)).toContain("/student/results");
    for (const items of Object.values(NAV_BY_ROLE)) {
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
