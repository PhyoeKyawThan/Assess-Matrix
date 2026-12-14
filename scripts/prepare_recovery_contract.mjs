import { readFileSync, writeFileSync } from "node:fs";

const specFile = new URL("../postman/specs/assess-matrix-v1.json", import.meta.url);
const collectionFile = new URL("../postman/collections/assess-matrix-v1.postman_collection.json", import.meta.url);
const spec = JSON.parse(readFileSync(specFile, "utf8"));
const collection = JSON.parse(readFileSync(collectionFile, "utf8"));
const schemas = spec.components.schemas;
schemas.ResetRequest.properties.email.maxLength = 254;
schemas.ResetRequest.examples = [{ email: "synthetic@example.invalid" }];
Object.assign(schemas.ResetConfirm.properties.token, { minLength: 1, maxLength: 256 });
Object.assign(schemas.ResetConfirm.properties.password, { minLength: 1, maxLength: 128 });
schemas.ResetConfirm.examples = [{ token: "synthetic-reset-token", password: "synthetic-only-example-password" }];
for (const [slug, schema, description] of [
  ["password-reset", "ResetRequest", "Queue email recovery for an eligible account. Every valid request returns the same empty receipt, regardless of account or delivery status."],
  ["password-reset/confirm", "ResetConfirm", "Redeem a single-use recovery token within 30 minutes. Apply the configured password policy and revoke existing sessions."],
]) {
  const op = spec.paths[`/auth/${slug}/`].post;
  op["x-contract-status"] = "approved-s11";
  op.description = description;
  op.responses["415"] = structuredClone(op.responses["400"]);
  const saved = collection.item.flatMap((group) => group.item).find((item) => item.name === op.operationId);
  saved.request.description = description;
  saved.request.body.raw = JSON.stringify(schemas[schema].examples[0], null, 2);
}
spec.info.version = "0.15.0";
spec.info.description = "Operations through S11 are approved where indicated. Release and policy-dependent operations remain feature gates.";
collection.info.description = "Derived from OpenAPI 0.15.0. Run synthetic examples against an isolated environment only.";
for (const [path, data] of [[specFile, spec], [collectionFile, collection]]) {
  writeFileSync(path, JSON.stringify(data, null, 2) + "\n");
}
