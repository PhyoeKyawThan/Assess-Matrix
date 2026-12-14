import { readFileSync, writeFileSync } from "node:fs";

const specFile = new URL("../postman/specs/assess-matrix-v1.json", import.meta.url);
const collectionFile = new URL("../postman/collections/assess-matrix-v1.postman_collection.json", import.meta.url);
const spec = JSON.parse(readFileSync(specFile, "utf8"));
const collection = JSON.parse(readFileSync(collectionFile, "utf8"));
const schemas = spec.components.schemas;
const id = "01234567-89ab-4cde-8fab-0123456789ab";
const uuid = { type: "string", format: "uuid" };
const positiveInteger = { type: "integer", minimum: 1 };
const decimal = { type: "string", pattern: "^[0-9]+(\\.[0-9]+)?$" };
for (const [name, values] of [
  ["ModuleOfferingsRecord", { label: "SYN101 · Section A", module_code: "SYN101" }],
  ["ModuleEnrollmentsRecord", { student_name: "Synthetic Student", roll_number: "SYN-01" }],
]) {
  for (const [key, value] of Object.entries(values)) {
    schemas[name].properties[key] = { type: "string" };
    schemas[name].required.push(key);
    for (const example of schemas[name].examples ?? []) example[key] = value;
  }
}
const sheet = schemas.ResultSheet;
sheet.properties.status.type = "string";
sheet.properties.revision = positiveInteger;
sheet.properties.offering_label = { type: "string" };
sheet.properties.return_reason = { type: "string", maxLength: 500 };
sheet.required.push("revision", "offering_label", "return_reason");
const record = sheet.properties.records.items;
record.properties.roll_number = { type: "string" };
record.properties.student_name = { type: "string" };
record.properties.exact_total = {
  type: "string", pattern: "^[0-9]+/[1-9][0-9]*$",
  description: "Exact rational total preserved alongside the decimal review display.",
};
record.properties.total = { ...decimal, description: "38-significant-digit review value, before official rounding." };
record.required.push("roll_number", "student_name", "exact_total");
sheet.examples = [{
  id, module_offering_id: id, status: "SUBMITTED", revision: 2,
  offering_label: "SYN101 · Section A", return_reason: "",
  records: [{
    module_enrollment_id: id, roll_number: "SYN-01", student_name: "Synthetic Student",
    total: "17.5", allocation: "20.0000", exact_total: "35/2",
  }],
}];
schemas.ResultSheetSummary = structuredClone(sheet);
delete schemas.ResultSheetSummary.properties.records;
delete schemas.ResultSheetSummary.examples;
schemas.ResultSheetSummary.required = sheet.required.filter((key) => key !== "records");
schemas.ResultSheetPage = structuredClone(schemas.MarkRecordPage);
schemas.ResultSheetPage.properties.results.items.$ref = "#/components/schemas/ResultSheetSummary";

const byId = new Map(collection.item.flatMap((folder) => folder.item).map((item) => [item.name, item]));
const source = spec.paths["/module-offerings/{id}/result-sheet/"].get;
const baseRequest = byId.get(source.operationId);
const folder = collection.item.find((entry) => entry.item.includes(baseRequest));
const queue = structuredClone(source);
queue.operationId = "getResultSheets";
queue["x-roles"] = ["STUDENT_AFFAIRS"];
queue.parameters = structuredClone(spec.paths["/assessment-plans/"].get.parameters);
queue.responses["200"].content["application/json"].schema.$ref = "#/components/schemas/ResultSheetPage";
spec.paths["/result-sheets/"] = { get: queue };
const queueRequest = structuredClone(baseRequest);
queueRequest.name = queue.operationId;
queueRequest.request.url = "{{base_url}}/result-sheets/";
folder.item.push(queueRequest);
byId.set(queue.operationId, queueRequest);
const descriptions = {
  "/result-sheets/": "Student Affairs reviews submitted, returned, verified, and locked evidence sheets.",
  "/module-offerings/{id}/result-sheet/": "An assigned lecturer can read or open a draft. Student Affairs reads submitted and later sheets. The sheet includes immutable review evidence from the current submission.",
  "/result-sheets/{id}/submit/": "Submit completed items with a raw mark present for every roster entry. Store exact weighted evidence and its current display value. Pending non-graded statuses block submission.",
  "/result-sheets/{id}/return/": "Return a submitted sheet to the lecturer with a reason, reopening marking for correction and resubmission.",
  "/result-sheets/{id}/verify/": "Verify the submitted evidence as Student Affairs.",
  "/result-sheets/{id}/lock/": "Lock verified evidence atomically. Official rounding and publication require university approval. Locked evidence is immutable.",
};
const existing = spec.paths["/module-offerings/{id}/result-sheet/"];
const create = structuredClone(source);
create.operationId = "postModuleOfferingsByIdResultSheet";
create["x-roles"] = ["LECTURER"];
create.responses["201"] = structuredClone(create.responses["200"]);
create.responses["201"].description = "Draft opened.";
create.responses["200"].description = "Existing draft or review sheet.";
existing.post = create;
const createRequest = structuredClone(baseRequest);
createRequest.name = create.operationId;
createRequest.request.method = "POST";
folder.item.push(createRequest);
byId.set(create.operationId, createRequest);
for (const [path, description] of Object.entries(descriptions)) {
  for (const [method, op] of Object.entries(spec.paths[path])) {
    op["x-contract-status"] = "approved-s08";
    op.description = description;
    op["x-object-scope"] = "assigned lecturer or Student Affairs review, according to role and state";
    if (op.operationId === source.operationId) op["x-roles"] = ["LECTURER", "STUDENT_AFFAIRS"];
    const request = byId.get(op.operationId).request;
    request.description = description;
    if (method === "post") op.responses["415"] = structuredClone(op.responses["400"]);
    if (method === "post" && path.includes("/result-sheets/{id}/")) {
      op.parameters.push({
        name: "If-Match", in: "header", required: true,
        schema: { type: "string", pattern: '^"[1-9][0-9]*"$' }, example: '"1"',
      });
      request.header ??= [];
      request.header.push({ key: "If-Match", value: '"1"' });
    }
  }
}
spec.info.version = "0.12.0";
spec.info.description = "Operations through S08 are approved where indicated. Release and policy-dependent operations remain feature gates.";
collection.info.description = "Derived from OpenAPI 0.12.0. Run synthetic examples against an isolated environment only.";
for (const [path, data] of [[specFile, spec], [collectionFile, collection]]) {
  writeFileSync(path, JSON.stringify(data, null, 2) + "\n");
}
