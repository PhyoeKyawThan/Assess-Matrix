import { readFileSync, writeFileSync } from "node:fs";

const specFile = new URL("../postman/specs/assess-matrix-v1.json", import.meta.url);
const collectionFile = new URL("../postman/collections/assess-matrix-v1.postman_collection.json", import.meta.url);
const spec = JSON.parse(readFileSync(specFile, "utf8"));
const collection = JSON.parse(readFileSync(collectionFile, "utf8"));
const schemas = spec.components.schemas;
const id = "01234567-89ab-4cde-8fab-0123456789ab";
const mark = { type: "string", pattern: "^[0-9]{1,8}(\\.[0-9]{1,4})?$", description: "Positive decimal with at most four fractional digits." };
const text = (maxLength, minLength = 1) => ({ type: "string", minLength, maxLength });
const integer = { type: "integer", minimum: 1 };
const modes = { type: "array", uniqueItems: true, maxItems: 3, items: { enum: ["FILE", "TEXT", "LINK"] } };
const planState = { enum: ["DRAFT", "PUBLISHED", "SUPERSEDED", "COMPLETED"] };
const itemState = { enum: ["DRAFT", "SCHEDULED", "OPEN", "CLOSED", "COMPLETED"] };
const groups = {
  "assessment-plans": ["AssessmentPlansInput", "AssessmentPlansPatch", "AssessmentPlansRecord",
    { module_offering_id: id, allocated_mark: "40.0000" }],
  "assessment-categories": ["AssessmentCategoriesInput", "AssessmentCategoriesPatch", "AssessmentCategoriesRecord",
    { assessment_plan_id: id, title: "Coursework", allocated_mark: "40.0000" }],
  "assessment-items": ["ItemInput", "ItemPatch", "Item",
    { category_id: id, title: "Assignment", description: "Synthetic coursework",
      instructions: "Submit a short explanation.", delivery_mode: "ONLINE", submission_types: ["TEXT"],
      allocated_mark: "40.0000", raw_max_mark: "20.0000",
      starts_at: "2027-06-01T03:00:00Z", ends_at: "2027-06-08T03:00:00Z" }],
};
const descriptions = {
  "assessment-plans": "Lecturers can manage only plans in an offering assigned to them. Direct edits require a draft.",
  "assessment-categories": "Lecturers can manage categories on their assigned offerings. Parent plan is immutable, and writes require a draft plan.",
  "assessment-items": "Lecturers manage items on assigned offerings. Creation and edits require a draft plan. Item dates must be within the offering period. Online and hybrid items require at least one submission type. In-person items prohibit submissions.",
};
const actions = {
  postAssessmentPlansByIdPublish: "Publish an exact allocation tree. The sum of categories must equal the plan, and the sum of items must equal each category. A previous unused revision becomes superseded.",
  postAssessmentPlansByIdRevise: "Create an audited draft clone of the published revision. A revision is allowed only before any item has opened. The receipt ID identifies the new draft.",
  postAssessmentItemsByIdPublish: "Publish an item on the active published plan. Its current time determines whether it is scheduled, open or already closed. Expired items cannot publish.",
  postAssessmentItemsByIdClose: "Close an open item early. Closing an already closed item is idempotent. A scheduled or draft item cannot be closed.",
};
for (const [slug, [inputName, patchName, recordName, example]] of Object.entries(groups)) {
  const input = schemas[inputName];
  const record = schemas[recordName];
  for (const obj of [input, record]) {
    obj.properties.allocated_mark = mark;
    if ("title" in obj.properties) obj.properties.title = text(150);
    if (slug === "assessment-items") {
      Object.assign(obj.properties, {
        raw_max_mark: mark, description: text(500, 0), instructions: text(10000, 0),
        submission_types: modes,
      });
      if (!obj.required.includes("submission_types")) obj.required.push("submission_types");
    }
  }
  Object.assign(record.properties, {
    ...(slug === "assessment-plans" ? { state: planState, revision: integer } :
      slug === "assessment-items" ? { state: itemState } : {}),
  });
  if (slug === "assessment-plans") record.required = [...new Set([...record.required, "state", "revision"])];
  if (slug === "assessment-items") record.required = [...new Set([...record.required, "state", "description", "instructions"])];
  const immutable = Object.keys(input.properties)[0];
  const patch = { ...input.properties };
  delete patch[immutable];
  const patchExample = Object.fromEntries(Object.entries(example).filter(([key]) => key !== immutable));
  schemas[patchName] = { type: "object", properties: patch, minProperties: 1, additionalProperties: false, examples: [patchExample] };
  input.examples = [example];
  record.examples = [{ id, ...example, ...(slug === "assessment-plans" ? { state: "DRAFT", revision: 1 } :
    slug === "assessment-items" ? { state: "DRAFT" } : {}) }];
}
const byId = new Map(collection.item.flatMap((folder) => folder.item).map((item) => [item.name, item]));
for (const [path, methods] of Object.entries(spec.paths)) {
  const slug = path.split("/")[1];
  if (!groups[slug]) continue;
  for (const [method, op] of Object.entries(methods)) {
    if (path.split("/").length > 4 && !actions[op.operationId]) continue;
    op["x-contract-status"] = "approved-s05";
    op["x-object-scope"] = "offerings currently assigned to the authenticated lecturer";
    op.description = actions[op.operationId] ?? descriptions[slug];
    const saved = byId.get(op.operationId);
    saved.request.description = op.description;
    if (method === "get") continue;
    op.responses["409"].description = "The edit, lifecycle transition or allocation conflicts with the current state.";
    op.responses["415"] = structuredClone(op.responses["400"]);
    op.responses["415"].description = "The request body must use application/json.";
    const name = op.requestBody?.content["application/json"].schema.$ref.split("/").at(-1);
    if (name === "Reason") {
      schemas.Reason.properties.reason = text(500);
      schemas.Reason.examples = [{ reason: "Correct a draft allocation before the first activity opens." }];
    }
    if (name && schemas[name].examples?.length && saved.request.body) {
      saved.request.body.raw = JSON.stringify(schemas[name].examples[0], null, 2);
    }
  }
}
spec.info.version = "0.9.0";
spec.info.description = "Accounts, academic catalog, teaching, and assessment planning are approved through S05. Remaining draft-specific operations require feature review.";
collection.info.description = "Derived from OpenAPI 0.9.0. Run synthetic examples against an isolated environment only.";
for (const [path, value] of [[specFile, spec], [collectionFile, collection]]) {
  writeFileSync(path, JSON.stringify(value, null, 2) + "\n");
}
