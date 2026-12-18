import { expect, it } from "vitest";

import { catalog } from "./catalog";

it("keeps modules directly classified by code, title, and semester", () => {
  expect(catalog.modules.display).toEqual(["code", "title", "semester"]);
  expect(catalog.modules.fields.map((field) => field.key)).toEqual(["code", "title", "semester"]);
});
