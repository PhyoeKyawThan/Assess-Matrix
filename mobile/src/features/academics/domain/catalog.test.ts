import { expect, it } from "vitest";

import { catalog } from "./catalog";

it("keeps modules directly classified by code, title, semester, and program mapping", () => {
  expect(catalog.modules.display).toEqual(["code", "title", "semester", "program_codes"]);
  expect(catalog.modules.fields.map((field) => field.key)).toEqual(["code", "title", "semester", "program_codes"]);
});
