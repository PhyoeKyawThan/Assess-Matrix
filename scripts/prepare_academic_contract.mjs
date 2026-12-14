// Synchronize the S03 portion of the canonical spec and existing smoke collection.
import { readFileSync, writeFileSync } from "node:fs";

const specFile = new URL("../postman/specs/assess-matrix-v1.json", import.meta.url);
const collectionFile = new URL("../postman/collections/assess-matrix-v1.postman_collection.json", import.meta.url);
const spec = JSON.parse(readFileSync(specFile, "utf8"));
const collection = JSON.parse(readFileSync(collectionFile, "utf8"));
const schemas = spec.components.schemas;
const ref = (name) => ({ $ref: `#/components/schemas/${name}` });
const uuid = { type: "string", format: "uuid" };
const sampleId = "01234567-89ab-4cde-8fab-0123456789ab";
const table = {
  "academic-years": ["AcademicYears", { name: "2027–2028", starts_on: "2027-06-01", ends_on: "2028-05-31" }, ["name", "starts_on", "ends_on"]],
  "academic-periods": ["AcademicPeriods", { academic_year_id: sampleId, term: 1, starts_at: "2027-06-01T00:00:00Z", ends_at: "2027-09-30T12:00:00Z" }, ["starts_at", "ends_at"]],
  programs: ["Programs", { code: "CS", name: "Computer Science" }, ["name"]],
  curricula: ["Curricula", { program_id: sampleId, version: "2027" }, ["is_frozen"]],
  "curriculum-semesters": ["CurriculumSemesters", { curriculum_id: sampleId, study_year: 1, term: 1 }, ["study_year", "term"]],
  modules: ["Modules", { code: "CS101", title: "Programming Fundamentals" }, ["title"]],
  sections: ["Sections", { academic_period_id: sampleId, curriculum_semester_id: sampleId, name: "Section A" }, ["name"]],
  "curriculum-semester-modules": ["CurriculumSemesterModules", { curriculum_semester_id: sampleId, module_id: sampleId }, ["module_id"]],
};
const rules = {
  "academic-years": "Names are unique. End dates cannot precede start dates. Changes must preserve the containment of existing periods.",
  "academic-periods": "Term 1 or 2 is unique per academic year. Periods are half-open, non-overlapping within a year, and contained in the academic year in Asia/Yangon.",
  programs: "Program codes are canonical uppercase identifiers and cannot be edited.",
  curricula: "Version is unique per program. PATCH with is_frozen=true freezes the version permanently. A version must have at least one stage, with at least one module per stage.",
  "curriculum-semesters": "Study year and term are unique per version. Stages may be added or changed only while the version is editable.",
  modules: "Module codes are canonical uppercase identifiers. A title linked to any frozen version is preserved; use a new module code for a replacement.",
  sections: "Names are unique within a period and stage. Sections require a frozen curriculum version and matching academic-period and curriculum-stage terms.",
  "curriculum-semester-modules": "A module can be mapped once per stage. Mapping writes require an editable curriculum version.",
};

function copyMappingOperations() {
  for (const suffix of ["", "{id}/"]) {
    const source = spec.paths[`/curriculum-semesters/${suffix}`];
    const target = `/curriculum-semester-modules/${suffix}`;
    spec.paths[target] ??= JSON.parse(
      JSON.stringify(source).replaceAll("CurriculumSemesters", "CurriculumSemesterModules")
        .replaceAll("/curriculum-semesters/", "/curriculum-semester-modules/"),
    );
  }
}

schemas.CurriculumSemesterModulesInput = {
  type: "object",
  properties: { curriculum_semester_id: uuid, module_id: uuid },
  required: ["curriculum_semester_id", "module_id"],
  additionalProperties: false,
};
schemas.CurriculumSemesterModulesRecord = {
  ...structuredClone(schemas.CurriculumSemesterModulesInput),
  properties: { id: uuid, curriculum_semester_id: uuid, module_id: uuid },
  required: ["id", "curriculum_semester_id", "module_id"],
};
schemas.CurriculumSemesterModulesPage = JSON.parse(
  JSON.stringify(schemas.CurriculumSemestersPage).replaceAll("CurriculumSemesters", "CurriculumSemesterModules"),
);
copyMappingOperations();

const smoke = collection.item.flatMap((folder) => folder.item);
const addedRequests = [];
for (const [slug, [name, example, fields]] of Object.entries(table)) {
  const input = schemas[`${name}Input`];
  const record = schemas[`${name}Record`];
  for (const entry of [input, record]) {
    for (const [key, field] of Object.entries(entry.properties)) {
      if (field.type === "string" && !field.format) {
        field.minLength = 1;
        field.maxLength = key === "code" || key === "version" ? 32 : 150;
        if (key === "code") field.pattern = "^[A-Z0-9][A-Z0-9_-]*$";
      }
      if (key === "study_year") field.maximum = 32767;
    }
  }
  if (slug === "curricula") {
    record.properties.is_frozen = { type: "boolean" };
    record.required = [...new Set([...record.required, "is_frozen"])];
  }
  input.examples = [example];
  record.examples = [{ id: sampleId, ...example, ...(slug === "curricula" ? { is_frozen: false } : {}) }];
  const patchExample = Object.fromEntries(fields.map((field) => [field, field === "is_frozen" ? true : example[field]]));
  schemas[`${name}Patch`] = {
    type: "object",
    properties: Object.fromEntries(fields.map((field) => [
      field, field === "is_frozen" ? { const: true, type: "boolean" } : input.properties[field],
    ])),
    minProperties: 1,
    additionalProperties: false,
    examples: [patchExample],
  };
  for (const suffix of ["", "{id}/"]) {
    const path = `/${slug}/${suffix}`;
    for (const [method, operation] of Object.entries(spec.paths[path])) {
      const reading = method === "get";
      operation["x-contract-status"] = "approved-s03";
      operation["x-object-scope"] = reading ? "institutional academic catalog" : "administrative academic catalog";
      operation.description = `${rules[slug]} ${reading ? "Administrators and Student Affairs may read." : "Administrators may write. Web clients require CSRF."}`;
      const success = method === "post" ? "201" : "200";
      const result = reading && !suffix ? `${name}Page` : `${name}Record`;
      operation.responses[success].content["application/json"].schema = ref(result);
      if (!reading) {
        operation.responses["409"].description = "Duplicate identifier or operation conflicts with existing catalog history.";
        operation.responses["415"] = structuredClone(operation.responses["400"]);
        operation.responses["415"].description = "The request body must use application/json.";
      }
      const request = smoke.find((item) => item.name === operation.operationId)
        ?? { name: operation.operationId, request: { method: method.toUpperCase(), url: "{{base_url}}" + path.replace("{id}", "{{resource_id}}"), header: [{ key: "Accept", value: "application/json" }] } };
      request.request.description = operation.description;
      if (!reading) {
        request.request.header ??= [];
        if (!request.request.header.some(({ key }) => key.toLowerCase() === "content-type")) {
          request.request.header.push({ key: "Content-Type", value: "application/json" });
        }
        request.request.body = {
          mode: "raw",
          raw: JSON.stringify(method === "post" ? example : patchExample, null, 2),
          options: { raw: { language: "json" } },
        };
      }
      if (!smoke.includes(request)) addedRequests.push(request);
    }
  }
}
if (addedRequests.length) collection.item.push({ name: "curriculum-semester-modules", item: addedRequests });
spec.info.version = "0.7.0";
spec.info.description = "S02 accounts and S03 academic catalog are approved. Later-sprint operations remain draft-specific.";
collection.info.description = "Derived from OpenAPI 0.7.0. S02 accounts and S03 academic catalog operations are approved. Run synthetic examples against an isolated environment only.";
for (const [path, value] of [[specFile, spec], [collectionFile, collection]]) {
  writeFileSync(path, JSON.stringify(value, null, 2) + "\n");
}
