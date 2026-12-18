import { expect, it } from "vitest";
import { assignmentKey, cohortParams } from "./teaching";

it("keeps assignment edits for the same module separate by program and section", () => {
  const keys = ([["CS","A"],["CS","B"],["CT","A"],["CT",""]] as const).map(([program,section]) =>
    assignmentKey({ module_id:"m", program_code:program,section }));
  expect(new Set(keys).size).toBe(4);
});

it("distinguishes all sections, unsplit, and a named section", () => {
  for (const [input,expected] of [["",null],["*",""],[" a ","A"]]) {
    const params=new URLSearchParams();
    cohortParams(params,"CS",input ?? "");
    expect(params.get("program_code")).toBe("CS");
    expect(params.get("section")).toBe(expected);
  }
});
