import { expect, it } from "vitest";

import { fromPickerValue, toPickerValue } from "./date-picker-value";

it("preserves date-only values without a time zone conversion", () => {
  expect(toPickerValue("date", "2027-06-01")).toBe("2027-06-01");
  expect(fromPickerValue("date", "2027-06-01")).toBe("2027-06-01");
});

it("round-trips datetimes as Myanmar time across a UTC date boundary", () => {
  const savedUtc = "2027-05-31T17:30:00Z";
  const shown = toPickerValue("datetime", savedUtc);
  expect(shown).toBe("2027-06-01T00:00");
  expect(new Date(fromPickerValue("datetime", shown)).toISOString()).toBe("2027-05-31T17:30:00.000Z");
  expect(fromPickerValue("datetime", "")).toBe("");
});
