import { expect, it } from "vitest";

import { moduleProgramsForSemester } from "./catalog";

it.each([
  [NaN, []],
  [1, ["CST"]],
  [2, ["CST"]],
  [3, ["CS", "CT"]],
  [10, ["CS", "CT"]],
  [11, []],
])("provides the applicable programs for semester %s", (semester, programs) => {
  expect(moduleProgramsForSemester(semester)).toEqual(programs);
});
