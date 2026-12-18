import type { AcademicImportCount, AcademicImportPreview } from "@/shared/api/generated/types.gen";

export type Term = AcademicImportPreview["term"];
export const workbookMime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";

export const resourceLabels: Record<string, string> = {
  years: "Academic years", terms: "Academic terms", students: "Students", lecturers: "Lecturers",
  modules: "Modules", programs: "Programs", program_enrollments: "Program enrollments",
  enrollments: "Term enrollments", offerings: "Module offerings", assignments: "Module assignments",
  rosters: "Roster entries",
};

export function totals(rows: AcademicImportCount[]) {
  return rows.reduce((sum, row) => ({
    created: sum.created + row.created, updated: sum.updated + row.updated, skipped: sum.skipped + row.skipped,
  }), { created: 0, updated: 0, skipped: 0 });
}

export function canConfirm(preview: AcademicImportPreview, term: Term) {
  return preview.term === term && !!preview.preview_token && preview.issues.length === 0
    && preview.summary.some((row) => row.created > 0 || row.updated > 0);
}
