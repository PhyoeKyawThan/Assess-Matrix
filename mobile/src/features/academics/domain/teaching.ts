import type { ModuleAssignmentModule } from "@/shared/api/generated";

type Cohort = Pick<ModuleAssignmentModule, "module_id" | "program_code" | "section">;

export function assignmentKey(row: Cohort) {
  return [row.module_id, row.program_code, row.section].join("/");
}

export function cohortParams(params: URLSearchParams, program: string, section: string) {
  if (program) params.set("program_code", program);
  const label = section.trim().toUpperCase();
  if (label) params.set("section", label === "*" ? "" : label);
}
