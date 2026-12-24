import type { LecturerCatalog } from "./lecturer-catalog";

export const markUnits = (value: string | number) => Math.round(Number(value) * 10_000);
export const marksFromUnits = (units: number) => String(Number((units / 10_000).toFixed(4)));

// Display the backend's allocations without floating-point drift. Publication still validates them on the server.
export function draftPlans(catalog: LecturerCatalog) {
  const offerings = new Map(catalog.offerings.map((row) => [row.id, row.label]));
  const items = new Map<string, LecturerCatalog["items"]>();
  for (const item of catalog.items) {
    const rows = items.get(item.category_id) ?? [];
    rows.push(item);
    items.set(item.category_id, rows);
  }
  return catalog.plans.filter((plan) => plan.state === "DRAFT").map((plan) => {
    const groups = catalog.categories.filter((row) => row.assessment_plan_id === plan.id)
      .map((row) => ({ ...row, items: items.get(row.id) ?? [] }));
    const total = markUnits(plan.allocated_mark);
    const reserved = groups.reduce((sum, group) => sum + markUnits(group.allocated_mark), 0);
    const available = marksFromUnits(Math.max(0, total - reserved));
    return {
      id: plan.id, groups, total, reserved, available,
      label: (offerings.get(plan.module_offering_id) ?? "Module offering") + " · Revision " + plan.revision,
      moduleId: plan.module_offering_id,
    };
  });
}
export type DraftPlan = ReturnType<typeof draftPlans>[number];
