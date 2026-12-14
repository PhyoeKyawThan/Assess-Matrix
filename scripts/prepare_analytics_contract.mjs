import { readFileSync, writeFileSync } from "node:fs";

const specFile = new URL("../postman/specs/assess-matrix-v1.json", import.meta.url);
const collectionFile = new URL("../postman/collections/assess-matrix-v1.postman_collection.json", import.meta.url);
const spec = JSON.parse(readFileSync(specFile, "utf8"));
const collection = JSON.parse(readFileSync(collectionFile, "utf8"));
const schemas = spec.components.schemas;
const uuid = { type: "string", format: "uuid" };
const percentage = { type: "string", pattern: "^(100(\\.0{1,2})?|[0-9]{1,2}(\\.[0-9]{1,2})?)$" };
const nullable = { anyOf: [percentage, { type: "null" }] };
const decimal = schemas.Progress.properties.earned;
const count = { type: "integer", minimum: 0 };
for (const name of ["MePerformanceTargetsInput", "MePerformanceTargetsPatch", "MePerformanceTargetsRecord"]) {
  schemas[name].properties.target_percentage = percentage;
}
delete schemas.MePerformanceTargetsPatch.properties.module_offering_id;
const progress = schemas.Progress;
progress.properties.current_achievement = nullable;
progress.properties.earned_progress = nullable;
Object.assign(progress.properties, {
  module_offering_id: uuid, offering_label: { type: "string" },
  completed_items: count, planned_items: count, submitted_items: count, online_items: count,
  completion: nullable, submission_rate: nullable,
  target_percentage: nullable,
  target_gap: { anyOf: [
    { type: "string", pattern: "^-?[0-9]{1,3}(\\.[0-9]{1,2})?$" }, { type: "null" },
  ] },
  trend: { type: "array", items: {
    type: "object", properties: {
      item_id: uuid, title: { type: "string" }, starts_at: { type: "string", format: "date-time" },
      contribution: decimal, allocated_mark: decimal,
    },
    required: ["item_id", "title", "starts_at", "contribution", "allocated_mark"], additionalProperties: false,
  } },
});
progress.required = Object.keys(progress.properties);
schemas.HistoryEntry.properties.offering_label = { type: "string" };
schemas.HistoryEntry.properties.period_label = { type: "string" };
schemas.HistoryEntry.required.push("offering_label", "period_label");
schemas.HistoryPage = structuredClone(schemas.MarkRecordPage);
schemas.HistoryPage.properties.results.items.$ref = "#/components/schemas/HistoryEntry";
schemas.ClassAnalytics.properties.offering_label = { type: "string" };
schemas.ClassAnalytics.properties.comparable_item_count = count;
schemas.ClassAnalytics.required.push("offering_label", "comparable_item_count");
schemas.ClassAnalytics.properties.mean = nullable;
schemas.ClassAnalytics.properties.median = nullable;
schemas.SectionAnalytics = {
  type: "object",
  properties: { scope_id: uuid, offerings: { type: "array", items: { $ref: "#/components/schemas/ClassAnalytics" } } },
  required: ["scope_id", "offerings"], additionalProperties: false,
};
const caveats = {
  "/me/enrollments/": "Paginate the authenticated student's own semester placements.",
  "/me/academic-history/": "Paginate the student's module history, newest period first, with progress based only on released grades.",
  "/me/progress/": "Show progress for one owned module offering. Compare released earned marks with graded and planned allocation separately. Completion counts released grades or accepted coursework across published items. Submission rate covers published online or hybrid items. Percentages are display values rounded to two decimals.",
  "/me/performance-targets/": "List or create one personal percentage target per enrolled module. Targets do not affect marks or progression.",
  "/me/performance-targets/{id}/": "Read or update the student's own target percentage. Offering identity is immutable.",
  "/analytics/module-offerings/{id}/": "Show statistics for one assigned module. Mean and median compare students with released graded marks for every published item in that module.",
  "/analytics/sections/{id}/": "Show per-module comparable cohort analytics for one section. Cross-module weighting is pending university policy.",
};
const saved = new Map(collection.item.flatMap((folder) => folder.item).map((item) => [item.name, item]));
for (const [path, description] of Object.entries(caveats)) {
  for (const [method, op] of Object.entries(spec.paths[path])) {
    op["x-contract-status"] = "approved-s09";
    op.description = description;
    const request = saved.get(op.operationId).request;
    request.description = description;
    if (path === "/me/progress/") {
      op.parameters ??= [];
      op.parameters.push({ name: "module_offering_id", in: "query", required: true, schema: uuid });
      request.description += " Add the module_offering_id query parameter when running the request.";
    }
    if (path === "/me/academic-history/") {
      op.parameters = structuredClone(spec.paths["/assessment-plans/"].get.parameters);
      op.responses["200"].content["application/json"].schema = { $ref: "#/components/schemas/HistoryPage" };
    }
    if (path === "/analytics/sections/{id}/") {
      op.responses["200"].content["application/json"].schema = { $ref: "#/components/schemas/SectionAnalytics" };
    }
    if (method !== "get") op.responses["415"] = structuredClone(op.responses["400"]);
  }
}
spec.info.version = "0.13.0";
spec.info.description = "Operations through S09 are approved where indicated. Release and policy-dependent operations remain feature gates.";
collection.info.description = "Derived from OpenAPI 0.13.0. Run synthetic examples against an isolated environment only.";
for (const [path, data] of [[specFile, spec], [collectionFile, collection]]) {
  writeFileSync(path, JSON.stringify(data, null, 2) + "\n");
}
