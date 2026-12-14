import { readFileSync, writeFileSync } from "node:fs";

const specFile = new URL("../postman/specs/assess-matrix-v1.json", import.meta.url);
const collectionFile = new URL("../postman/collections/assess-matrix-v1.postman_collection.json", import.meta.url);
const spec = JSON.parse(readFileSync(specFile, "utf8"));
const collection = JSON.parse(readFileSync(collectionFile, "utf8"));
const schemas = spec.components.schemas;
const id = "01234567-89ab-4cde-8fab-0123456789ab";
const raw = { anyOf: [{ type: "string", pattern: "^[0-9]{1,8}(\\.[0-9]{1,4})?$" }, { type: "null" }] };
const status = { type: "string", enum: ["GRADED", "MISSING", "ABSENT", "EXCUSED"] };
const reason = { type: "string", minLength: 1, maxLength: 500 };
const comment = { type: "string", maxLength: 10000 };
const constraints = {
  if: { properties: { status: { const: "GRADED" } } },
  then: { properties: { raw_mark: raw.anyOf[0] } },
  else: { properties: { raw_mark: { type: "null" } } },
};
const mark = { raw_mark: raw, status, reason };
Object.assign(schemas.MarkInput, constraints);
Object.assign(schemas.MarkInput.properties, mark);
schemas.MarkInput.required.push("raw_mark");
schemas.MarkInput.examples = [{ module_enrollment_id: id, raw_mark: "16.0000", status: "GRADED" }];
schemas.MarkPatch = {
  ...constraints, type: "object", properties: mark, required: ["raw_mark", "status"], additionalProperties: false,
  examples: [{ raw_mark: "18.0000", status: "GRADED", reason: "Rechecked the recorded rubric score." }],
};
Object.assign(schemas.MarkRecord.properties, { raw_mark: raw, status, awaiting_release: { type: "boolean" } });
schemas.MarkRecord.required.push("awaiting_release");
Object.assign(schemas.BulkMarks.properties.marks, { minItems: 1, maxItems: 100 });
schemas.BulkMarks.examples = [{ marks: schemas.MarkInput.examples }];
schemas.Feedback.properties.comment = comment;
schemas.FeedbackInput = {
  type: "object", properties: { comment, reason }, required: ["comment"], additionalProperties: false,
  examples: [{ comment: "Explain the final step next time." }],
};
schemas.MarkbookRow = {
  type: "object",
  properties: {
    module_enrollment_id: { type: "string", format: "uuid" },
    student_name: { type: "string" }, roll_number: { type: "string" },
    mark: { anyOf: [{ $ref: "#/components/schemas/MarkRecord" }, { type: "null" }] },
  },
  required: ["module_enrollment_id", "student_name", "roll_number", "mark"],
  additionalProperties: false,
};
schemas.MarkbookPage = structuredClone(schemas.MarkRecordPage);
schemas.MarkbookPage.properties.results.items.$ref = "#/components/schemas/MarkbookRow";
schemas.ReleasedMark = {
  type: "object", properties: {
    id: { type: "string", format: "uuid" }, raw_mark: raw, status,
    contribution: schemas.MarkRecord.properties.contribution, comment,
  },
  required: ["id", "raw_mark", "status", "contribution", "comment"],
  additionalProperties: false,
};
schemas.StudentItem.properties.released_mark = {
  anyOf: [{ $ref: "#/components/schemas/ReleasedMark" }, { type: "null" }],
};
schemas.StudentItem.required.push("released_mark");

const supported = {
  "/assessment-items/{id}/complete/": "Complete a closed active item after recording a mark status for every roster entry and after all individual deadlines. Completion freezes the submission window.",
  "/assessment-items/{id}/release-marks/": "Release a snapshot of current marks and feedback for every roster entry of a completed item. Corrections become visible only on re-release.",
  "/assessment-items/{id}/marks/bulk/": "Atomically enter or update current marks for 1 to 100 distinct roster entries of an active published item after its start. Graded marks require nonnegative raw marks within the item maximum. Non-graded statuses require null. Corrections to released values require a reason.",
  "/assessment-items/{id}/markbook/": "List the assigned offering roster, including unrecorded rows, with current mark drafts and server-calculated contributions. Null contribution means no graded mark.",
  "/assessment-marks/{id}/feedback/": "The assigned lecturer reads or updates current feedback. The student reads the last released feedback on their own mark. Released feedback corrections require a reason and a new release.",
  "/assessment-marks/{id}/": "Replace the status and raw mark of an existing entry. Its roster identity is immutable. Changes to a released value require a reason.",
};
const savedRequests = new Map(collection.item.flatMap((folder) => folder.item).map((item) => [item.name, item]));
for (const [path, description] of Object.entries(supported)) {
  for (const [method, op] of Object.entries(spec.paths[path])) {
    op["x-contract-status"] = "approved-s07";
    op.description = description;
    const request = savedRequests.get(op.operationId).request;
    request.description = description;
    if (path.endsWith("/markbook/")) {
      op.responses["200"].content["application/json"].schema.$ref = "#/components/schemas/MarkbookPage";
    }
    if (method !== "get") {
      op.responses["409"].description = "Stale revision, invalid assessment state, or conflicting roster or marks.";
      op.responses["415"] = structuredClone(op.responses["400"]);
      op.parameters.push({
        name: "If-Match", in: "header", required: true,
        schema: { type: "string", pattern: '^"[1-9][0-9]*"$' }, example: '"1"',
        description: "Use the last ETag from the item markbook or a successful write.",
      });
      request.header ??= [];
      request.header.push({ key: "If-Match", value: '"1"' });
      if (method === "patch") op.requestBody.content["application/json"].schema.$ref = "#/components/schemas/MarkPatch";
      if (path.endsWith("/feedback/")) {
        op.requestBody.content["application/json"].schema.$ref = "#/components/schemas/FeedbackInput";
      }
      const name = op.requestBody?.content["application/json"].schema.$ref.split("/").at(-1);
      if (name && request.body) request.body.raw = JSON.stringify(schemas[name].examples[0], null, 2);
    }
    const success = Object.keys(op.responses).find((code) => code.startsWith("2"));
    if (success && (method !== "get" || path.endsWith("/markbook/"))) {
      op.responses[success].headers = {
        ETag: { schema: { type: "string", pattern: '^"[1-9][0-9]*"$' } },
      };
    }
  }
}
spec.info.version = "0.11.0";
spec.info.description = "Operations through S07 are approved where indicated. Remaining draft-specific operations require feature review.";
collection.info.description = "Derived from OpenAPI 0.11.0. Run synthetic examples against an isolated environment only.";
for (const [path, data] of [[specFile, spec], [collectionFile, collection]]) {
  writeFileSync(path, JSON.stringify(data, null, 2) + "\n");
}
