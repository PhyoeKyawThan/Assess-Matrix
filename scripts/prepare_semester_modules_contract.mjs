import { readFileSync, writeFileSync } from "node:fs";

const specFile = new URL("../postman/specs/assess-matrix-v1.json", import.meta.url);
const collectionFile = new URL("../postman/collections/assess-matrix-v1.postman_collection.json", import.meta.url);
const spec = JSON.parse(readFileSync(specFile, "utf8"));
const collection = JSON.parse(readFileSync(collectionFile, "utf8"));
const schemas = spec.components.schemas;
const ref = (name) => ({ $ref: `#/components/schemas/${name}` });
const roles = ["ADMIN", "STUDENT_AFFAIRS"];
const programName = { type: "string", enum: ["CS", "CT", "CST"] };

for (const suffix of ["Input", "Record"]) {
  const schema = structuredClone(schemas[`Modules${suffix}`]);
  schema.properties.semester = { type: "integer", minimum: 1, maximum: 10 };
  schema.properties.program_name = suffix === "Record"
    ? { anyOf: [programName, { type: "null" }], description: "Null for an older module awaiting classification." }
    : programName;
  schema.required.push("semester", "program_name");
  schema.examples = schema.examples.map((example) => ({
    ...example, code: "SYN-101", semester: 1, program_name: "CST",
  }));
  schemas[`SemesterModules${suffix}`] = schema;
}
schemas.SemesterModulesPage = structuredClone(schemas.ModulesPage);
schemas.SemesterModulesPage.properties.results.items = ref("SemesterModulesRecord");
schemas.SemesterModulesInput.if = { properties: { semester: { maximum: 2 } } };
schemas.SemesterModulesInput.then = { properties: { program_name: { const: "CST" } } };
schemas.SemesterModulesInput.else = { properties: { program_name: { enum: ["CS", "CT"] } } };

const path = "/semester-modules/";
const operations = {};
const moduleFolder = collection.item.find((group) => group.name === "modules");
const requests = [];
for (const [method, status, schema, summary, description] of [
  ["get", 200, "SemesterModulesPage", "List standalone semester modules",
    "Administrators and Student Affairs can list standalone modules, ordered by semester and code."],
  ["post", 201, "SemesterModulesRecord", "Add a standalone semester module",
    "Administrators and Student Affairs can add a module by code, title, semester number (1–10) and program_name. Semesters 1–2 require CST (common first year). Semesters 3–10 require CS or CT. The code is unique across the module catalog. The module can be offered in a section at that semester. Web clients require CSRF."],
]) {
  const operation = structuredClone(spec.paths["/modules/"][method]);
  const template = moduleFolder.item.find((item) => item.name === operation.operationId);
  operation.operationId = `${method}SemesterModules`;
  operation["x-roles"] = roles;
  operation.summary = summary;
  operation.description = description;
  operation["x-object-scope"] = "institutional semester module catalog";
  operation.responses[status].content["application/json"].schema = ref(schema);
  if (method === "post") {
    operation.requestBody.content["application/json"].schema = ref("SemesterModulesInput");
  }
  operations[method] = operation;
  const request = structuredClone(template);
  request.name = operation.operationId;
  request.request.url = `{{base_url}}${path}`;
  request.request.description = description;
  if (method === "post") {
    request.request.body.raw = JSON.stringify(schemas.SemesterModulesInput.examples[0], null, 2);
  }
  requests.push(request);
}
spec.paths[path] = operations;
collection.item = collection.item.filter((group) => group.name !== "semester-modules");
collection.item.push({ name: "semester-modules", item: requests });

for (const [path, method] of [
  ["/curriculum-semester-modules/", "post"],
  ["/curriculum-semester-modules/{id}/", "patch"],
]) {
  const operation = spec.paths[path][method];
  const restriction = "A standalone module can only be mapped to its assigned semester number.";
  if (!operation.description.includes(restriction)) operation.description += ` ${restriction}`;
  const request = collection.item.flatMap((group) => group.item).find((item) => item.name === operation.operationId);
  request.request.description = operation.description;
}

const eligibility = "The selected section must match the period. A standalone module is available to sections at its stored semester, and a legacy module is available where mapped to the section's curriculum stage.";
for (const path of ["/module-offerings/", "/module-offerings/{id}/"]) {
  for (const operation of Object.values(spec.paths[path])) {
    operation.description = operation.description.replace(
      "The selected section must match the period and include the module in its frozen curriculum.",
      eligibility,
    );
    const request = collection.item.flatMap((group) => group.item).find((item) => item.name === operation.operationId);
    request.request.description = operation.description;
  }
}

spec.info.version = "0.19.0";
collection.info.description = "Derived from OpenAPI 0.19.0. Run synthetic examples against an isolated environment only.";
for (const [file, data] of [[specFile, spec], [collectionFile, collection]]) {
  writeFileSync(file, JSON.stringify(data, null, 2) + "\n");
}
