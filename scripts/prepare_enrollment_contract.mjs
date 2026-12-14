import { readFileSync, writeFileSync } from "node:fs";

const specFile = new URL("../postman/specs/assess-matrix-v1.json", import.meta.url);
const collectionFile = new URL("../postman/collections/assess-matrix-v1.postman_collection.json", import.meta.url);
const spec = JSON.parse(readFileSync(specFile, "utf8"));
const collection = JSON.parse(readFileSync(collectionFile, "utf8"));
const schemas = spec.components.schemas;
const id = "01234567-89ab-4cde-8fab-0123456789ab";
const sources = {
  "semester-enrollments": [
    "Student Affairs records verified placements. One enrollment per student per period. The section must match the period and stage. Eligible offerings generate a roster row transactionally.",
    { student_id: id, academic_period_id: id, curriculum_semester_id: id, section_id: id, roll_number: "SYN-01" },
  ],
  "progression-decisions": [
    "Student Affairs records one external decision per source enrollment with an actor and reason. Applying an eligible decision creates a distinct enrollment in a later period in the same program. Exact repeats return the existing placement.",
    { semester_enrollment_id: id, eligible: true, reason: "Verified external decision" },
  ],
  "module-offerings": [
    "Administrators write. Student Affairs reads the institution catalog. Lecturers read only their assigned offerings. The selected section must match the period and include the module in its frozen curriculum. Shared offerings require institutional approval. Offering reassignment is blocked once roster entries exist.",
    { academic_period_id: id, module_id: id, section_ids: [id] },
  ],
  "teaching-assignments": [
    "Administrators assign one active lecturer per offering. Student Affairs reads the institution catalog. Lecturers read only their own assignments.",
    { module_offering_id: id, lecturer_id: id },
  ],
  "module-enrollments": [
    "Administrators and Student Affairs may read rosters; lecturers can read rosters only for assigned offerings. Administrators can ensure a matching roster row exists. Roster identity is permanent.",
    { module_offering_id: id, semester_enrollment_id: id },
  ],
};
const scope = {
  "semester-enrollments": "institutional placements for Student Affairs",
  "progression-decisions": "institutional external decisions for Student Affairs",
  "module-offerings": "administrative catalog or own assigned offerings",
  "teaching-assignments": "administrative catalog or own assignments",
  "module-enrollments": "administrative roster or roster for an assigned offering",
};
schemas.SemesterEnrollmentsInput.properties.roll_number = { type: "string", minLength: 1, maxLength: 32 };
schemas.ProgressionDecisionsInput.properties.reason = { type: "string", minLength: 1, maxLength: 500 };
schemas.ProgressionApply.properties.roll_number = { type: "string", minLength: 1, maxLength: 32 };
schemas.ProgressionApply.required = [...new Set([...schemas.ProgressionApply.required, "roll_number"])];
schemas.BulkEnrollments.properties.enrollments.minItems = 1;
schemas.BulkEnrollments.properties.enrollments.maxItems = 100;
for (const name of ["ModuleOfferingsInput", "ModuleOfferingsPatch"]) {
  schemas[name].properties.section_ids.maxItems = 1;
  schemas[name].properties.section_ids.uniqueItems = true;
}
for (const key of ["academic_period_id", "module_id"]) delete schemas.ModuleOfferingsPatch.properties[key];
delete schemas.TeachingAssignmentsPatch.properties.module_offering_id;
const byId = new Map(collection.item.flatMap((folder) => folder.item).map((item) => [item.name, item]));
for (const [path, methods] of Object.entries(spec.paths)) {
  const group = path.split("/")[1];
  const definition = sources[group];
  if (!definition || path.endsWith("/result-sheet/")) continue;
  const [description, example] = definition;
  for (const [method, op] of Object.entries(methods)) {
    if (group === "module-enrollments" && method === "patch") continue;
    op["x-contract-status"] = "approved-s04";
    op["x-object-scope"] = scope[group];
    op.description = description;
    if (method === "get") continue;
    const input = op.requestBody.content["application/json"].schema.$ref.split("/").at(-1);
    const sample = path.endsWith("/apply/") ? {
      target_period_id: id, target_stage_id: id, target_section_id: id, roll_number: "SYN-02",
    } : path.endsWith("/bulk/") ? { enrollments: [example] } :
      Object.fromEntries(Object.entries(example).filter(([key]) => key in schemas[input].properties));
    schemas[input].examples = [sample];
    if (group === "module-enrollments") op.responses["200"] = structuredClone(op.responses["201"]);
    const saved = byId.get(op.operationId);
    saved.request.description = description;
    saved.request.body.raw = JSON.stringify(sample, null, 2);
  }
}
for (const field of ["student_id", "section_id"]) {
  const op = spec.paths["/semester-enrollments/"].get;
  op.parameters = op.parameters.filter((entry) => entry.name !== field);
  op.parameters.push({ name: field, in: "query", schema: { type: "string", format: "uuid" } });
}
spec.info.version = "0.8.0";
spec.info.description = "Accounts, academic catalog, enrollment and teaching operations are approved through S04. Remaining draft-specific operations require feature review.";
collection.info.description = "Derived from OpenAPI 0.8.0. Run synthetic examples against an isolated environment only.";
for (const [path, value] of [[specFile, spec], [collectionFile, collection]]) {
  writeFileSync(path, JSON.stringify(value, null, 2) + "\n");
}
