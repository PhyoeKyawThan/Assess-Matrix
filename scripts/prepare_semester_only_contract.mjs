import { readFileSync, writeFileSync } from "node:fs";

const specFile = new URL("../postman/specs/assess-matrix-v1.json", import.meta.url);
const collectionFile = new URL("../postman/collections/assess-matrix-v1.postman_collection.json", import.meta.url);
const spec = JSON.parse(readFileSync(specFile, "utf8"));
const collection = JSON.parse(readFileSync(collectionFile, "utf8"));
const schemas = spec.components.schemas;
const refId = "01234567-89ab-4cde-8fab-0123456789ab";
const staffRoles = ["ADMIN", "STUDENT_AFFAIRS"];

function requestFor(operationId) {
  const found = collection.item.flatMap((folder) => folder.item)
    .find((item) => item.name === operationId);
  if (!found) throw new Error(`Missing Postman request: ${operationId}`);
  return found;
}

function replaceSchema(name, schema) {
  schemas[name] = schema;
}

const enrollmentExample = {
  student_id: refId,
  academic_period_id: refId,
  program_code: "CS",
  semester: 3,
  roll_number: "SYN-01",
};
replaceSchema("SemesterEnrollmentsInput", {
  type: "object",
  properties: {
    student_id: { type: "string", format: "uuid" },
    academic_period_id: { type: "string", format: "uuid" },
    program_code: { type: "string", enum: ["CS", "CT", "CST"] },
    semester: { type: "integer", minimum: 1, maximum: 10 },
    curriculum_semester_id: { type: "string", format: "uuid", description: "Optional legacy curriculum-stage reference." },
    section_id: { type: "string", format: "uuid", description: "Optional legacy section assignment." },
    roll_number: { type: "string", minLength: 1, maxLength: 32 },
  },
  required: ["student_id", "academic_period_id", "roll_number"],
  anyOf: [
    { required: ["program_code", "semester"] },
    { required: ["curriculum_semester_id"] },
  ],
  additionalProperties: false,
  examples: [enrollmentExample],
});
replaceSchema("SemesterEnrollmentsRecord", {
  type: "object",
  properties: {
    id: { type: "string", format: "uuid" },
    student_id: { type: "string", format: "uuid" },
    academic_period_id: { type: "string", format: "uuid" },
    program_code: { type: "string", description: "Program code, including legacy catalog values." },
    semester: { type: "integer", minimum: 1, maximum: 10 },
    curriculum_semester_id: { type: ["string", "null"], format: "uuid" },
    section_id: { type: ["string", "null"], format: "uuid" },
    roll_number: { type: "string" },
  },
  required: ["id", "student_id", "academic_period_id", "program_code", "semester", "curriculum_semester_id", "section_id", "roll_number"],
  additionalProperties: false,
});
replaceSchema("BulkEnrollments", {
  type: "object",
  properties: {
    enrollments: { type: "array", items: { $ref: "#/components/schemas/SemesterEnrollmentsInput" }, minItems: 1, maxItems: 100 },
  },
  required: ["enrollments"],
  additionalProperties: false,
  examples: [{ enrollments: [enrollmentExample] }],
});
replaceSchema("EnrollmentDirectoryRow", {
  type: "object",
  properties: {
    ...schemas.EnrollmentDirectoryRow.properties,
    program_code: { type: "string", description: "Program code, including legacy catalog values." },
    curriculum_semester_id: { type: ["string", "null"], format: "uuid" },
    section_id: { type: ["string", "null"], format: "uuid" },
    section_name: { type: ["string", "null"] },
  },
  required: schemas.EnrollmentDirectoryRow.required,
  additionalProperties: false,
});

replaceSchema("TermPreparationRow", {
  type: "object",
  properties: {
    source_enrollment_id: { type: "string", format: "uuid" },
    student_name: { type: "string" },
    username: { type: "string" },
    program: { type: "string", description: "Program code from the student's enrollment." },
    semester: { type: "integer", minimum: 1, maximum: 10 },
    roll_number: { type: "string" },
    target_program_options: { type: "array", items: { type: "string", enum: ["CS", "CT", "CST"] } },
    saved_outcome: { enum: ["PROMOTE", "REPEAT", "PENDING", null] },
    target_enrollment_id: { type: ["string", "null"], format: "uuid" },
  },
  required: ["source_enrollment_id", "student_name", "username", "program", "semester", "roll_number", "target_program_options", "saved_outcome", "target_enrollment_id"],
  additionalProperties: false,
});
replaceSchema("TermPreparationChoice", {
  type: "object",
  properties: {
    source_enrollment_id: { type: "string", format: "uuid" },
    outcome: { type: "string", enum: ["PROMOTE", "PENDING"] },
    target_program_code: { type: "string", enum: ["CS", "CT"] },
  },
  required: ["source_enrollment_id", "outcome"],
  additionalProperties: false,
});
schemas.TermPreparationInput.examples = [{
  source_period_id: refId,
  target_period_id: refId,
  choices: [{ source_enrollment_id: refId, outcome: "PROMOTE" }],
}];

for (const name of ["ModuleOfferingsInput", "ModuleOfferingsPatch"]) {
  schemas[name].properties.section_ids.minItems = 0;
  schemas[name].properties.section_ids.maxItems = 1;
  if (name === "ModuleOfferingsInput") {
    schemas[name].required = schemas[name].required.filter((field) => field !== "section_ids");
    schemas[name].examples = [{ academic_period_id: refId, module_id: refId, section_ids: [] }];
  } else {
    schemas[name].examples = [{ section_ids: [] }];
  }
}
schemas.ModuleOfferingsRecord.properties.section_ids.minItems = 0;
schemas.ModuleOfferingsRecord.examples = [{
  id: refId, academic_period_id: refId, module_id: refId, section_ids: [],
  label: "SYN-101 · Semester 3", module_code: "SYN-101",
}];

for (const [path, method] of [
  ["/semester-enrollments/", "get"],
  ["/semester-enrollments/", "post"],
  ["/semester-enrollments/bulk/", "post"],
  ["/semester-enrollments/student-options/", "get"],
  ["/term-preparation/", "get"],
  ["/term-preparation/", "post"],
]) {
  const operation = spec.paths[path][method];
  operation["x-roles"] = staffRoles;
  operation["x-contract-status"] = "approved-s04";
}

spec.paths["/semester-enrollments/"].get.description =
  "List student placements with program, semester, academic period and optional legacy section. Search and filters apply before pagination.";
spec.paths["/semester-enrollments/"].post.description =
  "Administrators and Student Affairs place an active student in a program, semester and academic period. Section assignment is optional. The server creates module offerings and roster entries for the matching program and semester atomically.";
spec.paths["/semester-enrollments/bulk/"].post.description =
  "Apply the same semester-only placement rules as single enrollment in an atomic batch of up to 100 rows. A validation failure rolls back the entire batch.";
spec.paths["/semester-enrollments/student-options/"].get.description =
  "Administrators and Student Affairs search active student accounts by case-insensitive username or full-name substring. Only the account ID, username and full name are returned.";
spec.paths["/term-preparation/"].get.description =
  "Administrators and Student Affairs preview students from a source period for a later target period. Promotion options are limited to the next semester when its program has modules in the catalog. Each advancement remains a manual staff decision; no grade or calendar rule advances students automatically.";
spec.paths["/term-preparation/"].post.description =
  "Administrators and Student Affairs manually advance up to 100 reviewed students atomically. The next semester is derived by the server and must have modules in the catalog; CST semester 2 requires choosing CS or CT. Pending rows remain in the source period. Successful identical retries return the existing placement.";

spec.paths["/semester-enrollments/"].get.parameters =
  spec.paths["/semester-enrollments/"].get.parameters.filter(
    (parameter) => !["section_id", "program_code", "semester"].includes(parameter.name),
  );
spec.paths["/semester-enrollments/"].get.parameters.push({
  name: "section_id", in: "query", schema: { type: "string", format: "uuid" },
  description: "Optional legacy section filter.",
});
spec.paths["/semester-enrollments/"].get.parameters.push(
  { name: "program_code", in: "query", schema: { type: "string", enum: ["CS", "CT", "CST"] }, description: "Filter by program code." },
  { name: "semester", in: "query", schema: { type: "integer", minimum: 1, maximum: 10 }, description: "Filter by semester number." },
);
const termStatusParameter = spec.paths["/term-preparation/"].get.parameters
  .find((parameter) => parameter.name === "status");
if (termStatusParameter) {
  termStatusParameter.schema.enum = ["UNREVIEWED", "PROMOTE", "PENDING", "ENROLLED"];
  termStatusParameter.description = "Filter by saved staff decision or target-term enrollment.";
}

const modulePost = spec.paths["/module-offerings/"].post;
modulePost.description =
  "Administrators create a module offering for an academic period. `section_ids` can be omitted or empty for semester-level delivery; when supplied, it must contain one compatible section. Module eligibility is validated against its stored program and semester or its legacy curriculum mapping.";
const modulePatch = spec.paths["/module-offerings/{id}/"].patch;
modulePatch.description =
  "Administrators may assign or remove the section from an empty offering without an assessment plan. Existing roster or assessment data blocks reassignment.";

const examples = new Map([
  ["postSemesterEnrollments", enrollmentExample],
  ["postSemesterEnrollmentsBulk", { enrollments: [enrollmentExample] }],
  ["postTermPreparation", { source_period_id: refId, target_period_id: refId, choices: [{ source_enrollment_id: refId, outcome: "PROMOTE" }] }],
  ["postModuleOfferings", { academic_period_id: refId, module_id: refId, section_ids: [] }],
  ["patchModuleOfferingsById", { section_ids: [] }],
]);
for (const [operationId, body] of examples) {
  const operation = Object.values(spec.paths).flatMap((methods) => Object.values(methods))
    .find((candidate) => candidate.operationId === operationId);
  if (!operation) throw new Error(`Missing OpenAPI operation: ${operationId}`);
  operation.requestBody.content["application/json"].schema.examples = [body];
  const request = requestFor(operationId);
  request.request.description = operation.description;
  request.request.body.raw = JSON.stringify(body, null, 2);
}

for (const operationId of ["getSemesterEnrollments", "postSemesterEnrollments", "postSemesterEnrollmentsBulk", "getEnrollmentStudentOptions", "getTermPreparation", "postTermPreparation"]) {
  requestFor(operationId).request.description = Object.values(spec.paths).flatMap((methods) => Object.values(methods))
    .find((operation) => operation.operationId === operationId).description;
}

spec.info.version = "0.29.0";
spec.info.description = "OpenAPI 0.29.0 adds section-optional semester placements, semester-level module offerings and audited manual next-term advancement for Administrators and Student Affairs.";
collection.info.description = "Derived from OpenAPI 0.29.0. Run synthetic examples against an isolated environment only.";

writeFileSync(specFile, JSON.stringify(spec, null, 2) + "\n");
writeFileSync(collectionFile, JSON.stringify(collection, null, 2) + "\n");
