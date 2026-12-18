export type CatalogResource =
  | "academic-years" | "academic-periods" | "modules"
  | "users" | "semester-enrollments" | "progression-decisions"
  | "module-offerings" | "teaching-assignments" | "module-enrollments"
  | "assessment-plans" | "assessment-categories" | "assessment-items" | "assessment-extensions";

type Field = {
  key: string;
  label: string;
  kind?: "date" | "datetime" | "integer" | "boolean" | "one-id-array" | "select";
  related?: CatalogResource;
  choices?: readonly string[];
  multiple?: boolean;
  optional?: boolean;
  edit?: boolean;
};

type Resource = { label: string; fields: readonly Field[]; display: readonly string[] };

export const catalog: Record<CatalogResource, Resource> = {
  "academic-years": {
    label: "Academic years",
    display: ["name", "starts_on", "ends_on"],
    fields: [
      { key: "name", label: "Academic year", edit: true },
      { key: "starts_on", label: "Start date", kind: "date", edit: true },
      { key: "ends_on", label: "End date", kind: "date", edit: true },
    ],
  },
  "academic-periods": {
    label: "Academic periods",
    display: ["term", "starts_at", "ends_at"],
    fields: [
      { key: "academic_year_id", label: "Academic year", related: "academic-years" },
      { key: "term", label: "Term (1 or 2)", kind: "integer" },
      { key: "starts_at", label: "Start time", kind: "datetime", edit: true },
      { key: "ends_at", label: "End time", kind: "datetime", edit: true },
    ],
  },
  modules: {
    label: "Modules",
    display: ["code", "title", "semester"],
    fields: [
      { key: "code", label: "Module code" },
      { key: "title", label: "Module name", edit: true },
      { key: "semester", label: "Semester", kind: "integer", choices: Array.from({ length: 10 }, (_, index) => String(index + 1)), edit: true },
    ],
  },
  users: { label: "Users", display: ["username", "role"], fields: [] },
  "semester-enrollments": {
    label: "Semester enrollments", display: ["username", "student_name", "academic_year", "term", "program_code", "section", "semester", "roll_number"],
    fields: [
      { key: "student_id", label: "Student account UUID" },
      { key: "academic_period_id", label: "Period", related: "academic-periods" },
      { key: "program_code", label: "Program", kind: "select" },
      { key: "semester", label: "Available semester", kind: "integer",
        choices: [] },
      { key: "roll_number", label: "Roll number" },
      { key: "section", label: "Section (optional)", optional: true, edit: true },
    ],
  },
  "progression-decisions": {
    label: "Progression decisions", display: ["reason"],
    fields: [
      { key: "semester_enrollment_id", label: "Source enrollment", related: "semester-enrollments" },
      { key: "eligible", label: "External eligibility", kind: "boolean" },
      { key: "reason", label: "Decision reason" },
    ],
  },
  "module-offerings": {
    label: "Module offerings", display: ["label"],
    fields: [
      { key: "academic_period_id", label: "Academic period", related: "academic-periods" },
      { key: "module_id", label: "Module", related: "modules" },
      { key: "program_code", label: "Program", choices: ["CST", "CS", "CT"] },
      { key: "section", label: "Section (optional)", optional: true },
    ],
  },
  "teaching-assignments": {
    label: "Teaching assignments", display: ["id"],
    fields: [
      { key: "module_offering_id", label: "Module offering", related: "module-offerings" },
      { key: "lecturer_id", label: "Lecturer", related: "users", edit: true },
    ],
  },
  "module-enrollments": {
    label: "Module rosters", display: ["program_code", "section", "roll_number", "student_name"], fields: [],
  },
  "assessment-plans": {
    label: "Plans", display: ["module_offering_id", "revision", "allocated_mark", "state"],
    fields: [
      { key: "module_offering_id", label: "Module offering", related: "module-offerings" },
      { key: "allocated_mark", label: "Allocated marks", edit: true },
    ],
  },
  "assessment-categories": {
    label: "Categories", display: ["title", "allocated_mark"],
    fields: [
      { key: "assessment_plan_id", label: "Draft plan", related: "assessment-plans" },
      { key: "title", label: "Category title", edit: true },
      { key: "allocated_mark", label: "Allocated marks", edit: true },
    ],
  },
  "assessment-items": {
    label: "Items", display: ["title", "state", "starts_at"],
    fields: [
      { key: "category_id", label: "Assessment category", related: "assessment-categories" },
      { key: "title", label: "Item title", edit: true },
      { key: "description", label: "Description (optional)", optional: true, edit: true },
      { key: "instructions", label: "Instructions (optional)", optional: true, edit: true },
      { key: "delivery_mode", label: "Delivery mode", choices: ["ONLINE", "IN_PERSON", "HYBRID"], edit: true },
      { key: "submission_types", label: "Allowed submission types", choices: ["FILE", "TEXT", "LINK"], multiple: true, optional: true, edit: true },
      { key: "raw_max_mark", label: "Maximum raw mark", edit: true },
      { key: "allocated_mark", label: "Allocated marks", edit: true },
      { key: "starts_at", label: "Opens at", kind: "datetime", edit: true },
      { key: "ends_at", label: "Closes at", kind: "datetime", edit: true },
    ],
  },
  "assessment-extensions": {
    label: "Extensions", display: ["ends_at", "reason"],
    fields: [
      { key: "assessment_item_id", label: "Published assessment", related: "assessment-items" },
      { key: "module_enrollment_id", label: "Student roster entry", related: "module-enrollments" },
      { key: "ends_at", label: "Extended deadline", kind: "datetime", edit: true },
      { key: "reason", label: "Reason", edit: true },
    ],
  },
};

export const resources = [
  "academic-years", "academic-periods", "modules",
] as const satisfies readonly CatalogResource[];
