import { expect, it } from "vitest";

import type { AcademicImportPreview } from "@/shared/api/generated/types.gen";
import { NAV_BY_ROLE } from "../../shell/domain/navigation";
import { canConfirm, totals } from "./workbook";

const result: AcademicImportPreview = {
  academic_year: "2026–27", term: 1, changes: [], preview_token: "signed", issues: [],
  summary: [{ resource: "enrollments", created: 5, updated: 1, skipped: 3 },
    { resource: "students", created: 4, updated: 1, skipped: 4 }],
};

it("summarizes records and requires a matching error-free preview with changes", () => {
  expect(totals(result.summary)).toEqual({ created: 9, updated: 2, skipped: 7 });
  expect(canConfirm(result, 1)).toBe(true);
  expect(canConfirm(result, 2)).toBe(false);
  expect(canConfirm({ ...result, summary: [] }, 1)).toBe(false);
  expect(canConfirm({ ...result, preview_token: null }, 1)).toBe(false);
  expect(canConfirm({ ...result, issues: [{ sheet: "Students", row: 7, field: "email", message: "Invalid" }] }, 1)).toBe(false);
});

it("only lists the global importer for administrators", () => {
  for (const [role, items] of Object.entries(NAV_BY_ROLE)) {
    expect(items.some(({ href }) => href === "/admin/academic-setup")).toBe(role === "ADMIN");
  }
});
