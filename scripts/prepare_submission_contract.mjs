import { readFileSync, writeFileSync } from "node:fs";

const specFile = new URL("../postman/specs/assess-matrix-v1.json", import.meta.url);
const collectionFile = new URL("../postman/collections/assess-matrix-v1.postman_collection.json", import.meta.url);
const spec = JSON.parse(readFileSync(specFile, "utf8"));
const collection = JSON.parse(readFileSync(collectionFile, "utf8"));
const schemas = spec.components.schemas;
const id = "01234567-89ab-4cde-8fab-0123456789ab";
const reason = { type: "string", minLength: 1, maxLength: 500 };
for (const schema of [schemas.AssessmentExtensionsInput, schemas.AssessmentExtensionsRecord]) {
  schema.properties.reason = reason;
  schema.examples = [{
    ...(schema === schemas.AssessmentExtensionsRecord ? { id } : {}),
    assessment_item_id: id, module_enrollment_id: id,
    ends_at: "2027-06-10T03:00:00Z", reason: "Approved individual extension",
  }];
}
schemas.AssessmentExtensionsPatch.properties = {
  ends_at: schemas.AssessmentExtensionsInput.properties.ends_at, reason,
};
schemas.AssessmentExtensionsPatch.examples = [{ ends_at: "2027-06-12T03:00:00Z", reason: "Revised accommodation" }];
schemas.SubmissionInput.properties.text.maxLength = 10000;
schemas.SubmissionInput.properties.links.maxItems = 5;
schemas.SubmissionInput.properties.files.maxItems = 3;
schemas.SubmissionInput.minProperties = 1;
schemas.SubmissionRecord.properties.status = { type: "string", enum: ["SUBMITTED"] };
schemas.StudentItem = {
  ...structuredClone(schemas.Item),
  properties: {
    ...structuredClone(schemas.Item.properties),
    effective_ends_at: { type: "string", format: "date-time" },
  },
  required: [...schemas.Item.required, "effective_ends_at"],
};
delete schemas.StudentItem.examples;
schemas.StudentItemPage = structuredClone(schemas.ItemPage);
schemas.StudentItemPage.properties.results.items.$ref = "#/components/schemas/StudentItem";

const docs = {
  "/me/assessments/": "List scheduled, open, and closed published items from the student's own roster. The effective deadline includes an explicit extension. State reflects server time and override closures.",
  "/assessment-extensions/": "Assigned lecturers list or grant extensions to individual offering roster entries for published online or hybrid items. Deadlines must be later than the original deadline, future-dated, and within the academic period.",
  "/assessment-extensions/{id}/": "Read or extend the deadline of an existing accommodation. Identity is immutable, and updates cannot shorten an existing deadline or reopen an early-closed or completed item.",
  "/assessment-items/{id}/attachments/": "Assigned lecturers attach materials to draft items. An enrolled student sees materials only on active published items. Accepts PDF, JPG and PNG of up to 10 MiB after scanning.",
  "/assessment-items/{id}/submissions/": "The enrolled student creates the first version for an open online or hybrid item. The assigned lecturer reads submissions, and the student reads their own. Submit between start inclusive and effective deadline exclusive. Multipart repeats links and files by field name. The idempotency UUID is scoped to this submission.",
  "/submissions/{id}/": "Read the submission summary as its owner or the currently assigned lecturer.",
  "/submissions/{id}/versions/": "Read immutable versions as the owner or assigned lecturer. Only the owner can append a version while the window is open. The same idempotency UUID and payload returns the original version. The key cannot be reused with different content.",
  "/files/{id}/download/": "Download a clean file as the assigned lecturer or authorized student. Access inherits the current parent scope, and private downloads are never public or cacheable.",
};
const savedRequests = new Map(collection.item.flatMap((folder) => folder.item).map((item) => [item.name, item]));
for (const [path, description] of Object.entries(docs)) {
  for (const [method, op] of Object.entries(spec.paths[path])) {
    op.description = description;
    op["x-contract-status"] = "approved-s06";
    const saved = savedRequests.get(op.operationId);
    saved.request.description = description;
    if (path === "/me/assessments/") {
      op.responses["200"].content["application/json"].schema.$ref = "#/components/schemas/StudentItemPage";
    }
    if (path === "/files/{id}/download/") {
      op["x-roles"] = ["LECTURER", "STUDENT"];
      op.responses["200"].headers = {
        "Content-Disposition": { schema: { type: "string" } },
        "Cache-Control": { schema: { type: "string", const: "private, no-store" } },
      };
    }
    if (method !== "get" && path.startsWith("/assessment-extensions")) {
      op.responses["415"] = structuredClone(op.responses["400"]);
      saved.request.body.raw = JSON.stringify(
        schemas[method === "post" ? "AssessmentExtensionsInput" : "AssessmentExtensionsPatch"].examples[0],
        null,
        2,
      );
    }
    const multipart = op.requestBody?.content["multipart/form-data"];
    if (!multipart) continue;
    op.responses["413"].description = "A file exceeds 10 MiB.";
    op.responses["415"].description = "Unsupported request or file type.";
    op.responses["503"].description = "The upload scanner or private storage is unavailable.";
    if (path.endsWith("/attachments/")) continue;
    op.parameters ??= [];
    op.parameters.push({
      name: "Idempotency-Key", in: "header", required: true, schema: { type: "string", format: "uuid" },
      example: id,
    });
    op.responses["200"] = structuredClone(op.responses["201"]);
    op.responses["200"].description = "Retry with the same idempotency key and payload.";
    saved.request.header ??= [];
    saved.request.header.push({ key: "Idempotency-Key", value: id });
    saved.request.body.formdata = [{ key: "text", value: "Synthetic submission", type: "text" }];
  }
}
spec.info.version = "0.10.0";
spec.info.description = "Operations through S06 are approved where indicated. Remaining draft-specific operations require feature review.";
collection.info.description = "Derived from OpenAPI 0.10.0. Run synthetic examples against an isolated environment only.";
for (const [path, data] of [[specFile, spec], [collectionFile, collection]]) {
  writeFileSync(path, JSON.stringify(data, null, 2) + "\n");
}
