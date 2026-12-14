import { readFileSync, writeFileSync } from "node:fs";

const specFile = new URL("../postman/specs/assess-matrix-v1.json", import.meta.url);
const collectionFile = new URL("../postman/collections/assess-matrix-v1.postman_collection.json", import.meta.url);
const spec = JSON.parse(readFileSync(specFile, "utf8"));
const collection = JSON.parse(readFileSync(collectionFile, "utf8"));
const schemas = spec.components.schemas;
const ref = (name) => ({ $ref: `#/components/schemas/${name}` });
const duration = { type: "integer", enum: [4, 5] };

for (const name of ["ProgramsInput", "ProgramsPatch", "ProgramsRecord"]) {
  schemas[name].properties.duration_years = name === "ProgramsRecord"
    ? { anyOf: [duration, { type: "null" }] } : duration;
  schemas[name].examples[0].duration_years = 4;
}
schemas.ProgramsRecord.required.push("duration_years");

const mapping = schemas.CurriculumSemesterModulesInput;
mapping.properties.new_module = ref("ModulesInput");
mapping.required = ["curriculum_semester_id"];
mapping.oneOf = [{ required: ["module_id"] }, { required: ["new_module"] }];
mapping.examples.push({
  curriculum_semester_id: mapping.examples[0].curriculum_semester_id,
  new_module: schemas.ModulesInput.examples[0],
});

schemas.CurriculumEditorSemester = structuredClone(schemas.CurriculumSemestersRecord);
delete schemas.CurriculumEditorSemester.examples;
schemas.CurriculumEditorSemester.properties.modules = { type: "array", items: ref("ModulesRecord") };
schemas.CurriculumEditorSemester.required.push("modules");
schemas.CurriculumEditorRecord = structuredClone(schemas.CurriculaRecord);
schemas.CurriculumEditorRecord.properties.semesters = { type: "array", items: ref("CurriculumEditorSemester") };
schemas.CurriculumEditorRecord.required.push("semesters");
schemas.CurriculumEditorRecord.examples[0].semesters = [{
  ...schemas.CurriculumSemestersRecord.examples[0],
  modules: schemas.ModulesRecord.examples,
}];

const detail = spec.paths["/curricula/{id}/"].get;
const editor = structuredClone(detail);
editor.operationId = "getCurriculaByIdEditor";
editor.summary = "Load the curriculum and each semester's modules";
editor.description = "Administrators and Student Affairs can read the semesters in study order, with their own module lists.";
editor.responses["200"].content["application/json"].schema = ref("CurriculumEditorRecord");
spec.paths["/curricula/{id}/editor/"] = { get: editor };
const folder = collection.item.find((group) => group.item.some((item) => item.name === detail.operationId));
const request = structuredClone(folder.item.find((item) => item.name === detail.operationId));
request.name = editor.operationId;
request.request.url = "{{base_url}}/curricula/{{resource_id}}/editor/";
request.request.description = editor.description;
folder.item.push(request);

const descriptions = [
  ["/programs/", "post", "Choose a four- or five-year duration. The field can be omitted by existing clients."],
  ["/programs/{id}/", "patch", "Update the name or set a previously unspecified duration. Missing draft semesters are created, existing semesters are kept, and frozen versions remain unchanged. A set duration is immutable."],
  ["/curricula/", "post", "Create an editable curriculum. A four- or five-year program gets eight or ten empty semesters atomically."],
  ["/curriculum-semesters/", "post", "Manual semester creation is available for programs with no specified duration."],
  ["/curriculum-semesters/{id}/", "patch", "Manual semester changes are available for programs with no specified duration and an editable curriculum."],
  ["/curriculum-semester-modules/", "post", "Assign an existing module, or create and assign a new module atomically, in the specified draft semester only. Duplicate codes and assignments return 409."],
];
const requests = new Map(collection.item.flatMap((group) => group.item).map((item) => [item.name, item.request]));
for (const [path, method, description] of descriptions) {
  const operation = spec.paths[path][method];
  operation.description = description;
  const saved = requests.get(operation.operationId);
  saved.description = description;
  const name = operation.requestBody.content["application/json"].schema.$ref.split("/").at(-1);
  saved.body.raw = JSON.stringify(schemas[name].examples.at(-1), null, 2);
}

spec.info.version = "0.16.0";
collection.info.description = "Derived from OpenAPI 0.16.0. Run synthetic examples against an isolated environment only.";
for (const [path, data] of [[specFile, spec], [collectionFile, collection]]) {
  writeFileSync(path, JSON.stringify(data, null, 2) + "\n");
}
