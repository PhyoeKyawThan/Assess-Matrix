import { readFileSync, writeFileSync } from "node:fs";

const specFile = new URL("../postman/specs/assess-matrix-v1.json", import.meta.url);
const collectionFile = new URL("../postman/collections/assess-matrix-v1.postman_collection.json", import.meta.url);
const spec = JSON.parse(readFileSync(specFile, "utf8"));
const collection = JSON.parse(readFileSync(collectionFile, "utf8"));
const schemas = spec.components.schemas;
Object.assign(schemas.DeviceInput.properties.token, { minLength: 1, maxLength: 512, pattern: "^[^\\s]+$" });
schemas.DeviceInput.properties.platform.type = "string";
schemas.DeviceReceipt = {
  type: "object", properties: { id: { type: "string", format: "uuid" }, status: { const: "REGISTERED" } },
  required: ["id", "status"], additionalProperties: false,
};
schemas.NotificationPreferencePatch = {
  ...schemas.Preferences, required: [], minProperties: 1, examples: [{ push: true, email: false }],
};
schemas.DeviceInput.examples = [{ token: "synthetic-fcm-token", platform: "ANDROID" }];
const paths = {
  "/notifications/": "List the user's own in-app notifications, newest first.",
  "/notifications/{id}/read/": "Mark an owned notification read. Repeated requests succeed.",
  "/notifications/read-all/": "Mark all currently unread notifications for the user read.",
  "/me/notification-preferences/": "Read or partially update the user's notification preferences. Push and email both default to off. In-app notifications are always available.",
  "/me/devices/": "Register a native Android FCM token for the authenticated user. Same-user retries return the existing receipt. Tokens attached to another account return a conflict.",
  "/me/devices/{id}/": "Remove the user's own registered device. Pending push delivery to that device stops.",
  "/dashboard/": "Read the user's inbox count and role-specific counts of items requiring attention.",
};
const requests = new Map(collection.item.flatMap((folder) => folder.item).map((item) => [item.name, item.request]));
for (const [path, description] of Object.entries(paths)) {
  for (const [method, op] of Object.entries(spec.paths[path])) {
    op["x-contract-status"] = "approved-s10";
    op.description = description;
    const request = requests.get(op.operationId);
    request.description = description;
    if (method === "patch") {
      op.requestBody.content["application/json"].schema.$ref = "#/components/schemas/NotificationPreferencePatch";
      request.body.raw = JSON.stringify(schemas.NotificationPreferencePatch.examples[0], null, 2);
    }
    if (path === "/me/devices/") {
      op.responses["201"].content["application/json"].schema.$ref = "#/components/schemas/DeviceReceipt";
      op.responses["200"] = structuredClone(op.responses["201"]);
      op.responses["200"].description = "The same device was already registered.";
      request.body.raw = JSON.stringify(schemas.DeviceInput.examples[0], null, 2);
    }
    if (op.requestBody) op.responses["415"] = structuredClone(op.responses["400"]);
  }
}
spec.info.version = "0.14.0";
spec.info.description = "Operations through S10 are approved where indicated. Release and policy-dependent operations remain feature gates.";
collection.info.description = "Derived from OpenAPI 0.14.0. Run synthetic examples against an isolated environment only.";
for (const [path, data] of [[specFile, spec], [collectionFile, collection]]) {
  writeFileSync(path, JSON.stringify(data, null, 2) + "\n");
}
