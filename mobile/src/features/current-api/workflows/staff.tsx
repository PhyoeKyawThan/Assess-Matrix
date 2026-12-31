import { useMemo, useState } from "react";
import type { Role } from "../types";
import type { AssessmentCategory, AssessmentItem, AssessmentPlan, AssessmentImportBatch, ModuleOffering } from "../generated/types.gen";
import { listAll, writeWorkflow, pickWorkbook, previewWorkbook, downloadWorkflow } from "./data";
import { Actions, Badge, Body, Button, Card, Empty, Field, Refresh, Select, Section, Status, textDate, useAction, useWorkflowResource, words } from "./ui";

export function offeringLabel(offer: ModuleOffering) {
  return `${offer.module_code} · ${offer.module_name} / semester ${offer.semester_number} / ${offer.section_code || "Unsplit"} (term ${offer.term_id})`;
}
export function useOfferings(role: Role) {
  const [id, setId] = useState("");
  const resource = useWorkflowResource(`offerings-${role}`, () => listAll<ModuleOffering>(role === "lecturer" ? "/me/offerings" : "/module-offerings"));
  const offering = resource.data?.find(o => o.id === id);
  const choices = (resource.data ?? []).map(o => ({ value: o.id, label: offeringLabel(o) }));
  return { ...resource, id, setId, offering, choices };
}
export function useItems(offeringId: string) {
  const [id, setId] = useState("");
  const resource = useWorkflowResource(offeringId ? `items-${offeringId}` : null,
    () => listAll<AssessmentItem>(`/module-offerings/${offeringId}/assessment-items`));
  const item = resource.data?.find(i => i.id === id);
  return { ...resource, id, setId, item, choices: (resource.data ?? []).map(i => ({ value: i.id, label: `${i.item_code} · ${i.item_name} (${i.distributed_mark} marks)` })) };
}
const decimal = (v: string) => /^\d+(?:\.\d{1,2})?$/.test(v.trim());

export function AssessmentWorkspace({ role }: { role: Role }) {
  const offerings = useOfferings(role);
  const items = useItems(offerings.id);
  const selectedOffering = offerings.offering;
  const cats = useWorkflowResource("assessment-catalog", () => listAll<AssessmentCategory>("/assessment-categories"));
  const plans = useWorkflowResource(selectedOffering ? `plans-${selectedOffering.term_id}-${selectedOffering.curriculum_module_id}` : null,
    () => listAll<AssessmentPlan>(`/assessment-plans?term_id=${selectedOffering!.term_id}&curriculum_module_id=${selectedOffering!.curriculum_module_id}`));
  const [planId, setPlanId] = useState("");
  const activePlan = plans.data?.find(p => p.id === planId) || plans.data?.[0];
  const [categoryCode, setCategoryCode] = useState("");
  const [categoryName, setCategoryName] = useState("");
  const [total, setTotal] = useState("40.00");
  const [allocations, setAllocations] = useState<Record<string, string>>({});
  const [categoryId, setCategoryId] = useState("");
  const [itemCode, setItemCode] = useState("");
  const [itemName, setItemName] = useState("");
  const [mark, setMark] = useState("");
  const [mode, setMode] = useState("");
  const [opens, setOpens] = useState("");
  const [closes, setCloses] = useState("");
  const [reason, setReason] = useState("");
  const [editing, setEditing] = useState<AssessmentItem | null>(null);
  const [batch, setBatch] = useState<AssessmentImportBatch | null>(null);
  const canWrite = role === "administrator" || role === "lecturer";
  const refresh = () => { cats.refresh(); plans.refresh(); items.refresh(); };
  const action = useAction(refresh);
  const options = useMemo(() => cats.data?.filter(c => c.is_active).map(c => ({ value: c.id, label: `${c.name} (${c.code})` })) ?? [], [cats.data]);
  const totalAllocated = Object.values(allocations).filter(decimal).reduce((sum, value) => sum + Number(value), 0);
  async function createPlan() {
    if (!selectedOffering || !decimal(total)) return;
    const res = await action.run(() => writeWorkflow<AssessmentPlan>("/assessment-plans", "POST", { term_id: selectedOffering.term_id, curriculum_module_id: selectedOffering.curriculum_module_id, total_mark: total.trim() }));
    if (res) { setPlanId(res.id); setAllocations({}); }
  }
  async function saveAllocations() {
    if (!activePlan) return;
    const categories = Object.entries(allocations).filter(([, value]) => decimal(value) && Number(value) > 0)
      .map(([id, value], index) => ({ assessment_category_id: id, allocated_marks: value.trim(), position: index + 1 }));
    if (!categories.length) return;
    await action.run(() => writeWorkflow(`/assessment-plans/${activePlan.id}/categories`, "PUT", { categories }, activePlan.revision));
  }
  async function saveItem() {
    if (!selectedOffering || !categoryId || !itemCode.trim() || !itemName.trim() || !decimal(mark) || !mode) return;
    const date = (value: string) => value.trim() ? new Date(value).toISOString() : null;
    const draft = await action.run(() => writeWorkflow<AssessmentItem>(editing ? `/assessment-items/${editing.id}` : `/module-offerings/${selectedOffering.id}/assessment-items`, editing ? "PATCH" : "POST", {
      plan_category_id: categoryId, item_code: itemCode.trim(), item_name: itemName.trim(), distributed_mark: mark.trim(), mode_code: mode, opens_at: date(opens), closes_at: date(closes),
    }, editing?.revision));
    if (draft) { setEditing(null); setItemCode(""); setItemName(""); setMark(""); setOpens(""); setCloses(""); }
  }
  async function importPreview() {
    if (!selectedOffering) return;
    const form = await action.run(() => pickWorkbook({ term_id: selectedOffering.term_id }), "");
    if (!form) return;
    const result = await action.run(() => previewWorkbook<AssessmentImportBatch>("/assessment-import-previews", form), "Workbook preview generated.");
    if (result) setBatch(result);
  }
  return <Section title="Assessment plans and activities" description="Plan shared assessment allocations by term and module; schedule activities separately for each offering." action={<Refresh onPress={refresh} />}>
    <Status loading={offerings.loading || cats.loading} error={offerings.error || cats.error} /><Status loading={action.busy} error={action.error} message={action.message} />
    {role === "administrator" && <Card title="Assessment categories">
      <Actions>{cats.data?.map(c => <Badge key={c.id} value={c.name} />)}</Actions>
      <Field label="Category code" value={categoryCode} onChange={setCategoryCode} placeholder="QUIZ" />
      <Field label="Category name" value={categoryName} onChange={setCategoryName} placeholder="Quiz" />
      <Button label="Create category" disabled={action.busy || !categoryCode.trim() || !categoryName.trim()} onPress={() => void action.run(() => writeWorkflow("/assessment-categories", "POST", { code: categoryCode.trim(), name: categoryName.trim() })).then(() => { setCategoryCode(""); setCategoryName(""); })} />
    </Card>}
    <Card title="Choose a class"><Select label="Module offering" value={offerings.id} onChange={id => { offerings.setId(id); items.setId(""); setPlanId(""); setEditing(null); setAllocations({}); setBatch(null); }} options={offerings.choices} /></Card>
    {!selectedOffering && <Empty>Select an offering to work with its assessment plan.</Empty>}
    {selectedOffering && <>
      <Status loading={plans.loading || items.loading} error={plans.error || items.error} />
      {plans.data?.length ? <Card title="Shared plan"><Select label="Plan" value={activePlan?.id ?? ""} onChange={id => { setPlanId(id); setAllocations({}); }} options={plans.data.map(p => ({ value: p.id, label: `${p.total_mark} marks · ${p.state}` }))} />
        {activePlan && <><Actions><Badge value={activePlan.state} /><Body>{activePlan.total_mark} allocated marks</Body></Actions>
          {activePlan.categories.map(c => <Body key={c.id}>{c.category_code} · {c.allocated_marks} marks</Body>)}
          {canWrite && activePlan.state === "draft" && <>
            <Button secondary label="Load existing allocations" onPress={() => setAllocations(Object.fromEntries(activePlan.categories.map(c => [c.assessment_category_id, c.allocated_marks])))} />
            {options.map(category => <Field key={category.value} label={`${category.label} allocation`} value={allocations[category.value] ?? ""} onChange={v => setAllocations(old => ({ ...old, [category.value]: v }))} numeric placeholder="0.00" />)}
            <Body muted>Category total: {totalAllocated.toFixed(2)} / {activePlan.total_mark}</Body>
            <Actions><Button label="Save allocations" onPress={() => void saveAllocations()} disabled={action.busy || !Object.values(allocations).some(v => decimal(v) && Number(v) > 0)} />
              {role === "administrator" && <Button secondary label="Activate plan" disabled={action.busy} onPress={() => void action.run(() => writeWorkflow(`/assessment-plans/${activePlan.id}/activate`, "POST", {}, activePlan.revision), "Plan activated.")} />}</Actions>
          </>}
        </>}
      </Card> : canWrite && !plans.loading ? <Card title="Create shared plan"><Field label="Total marks" value={total} onChange={setTotal} numeric /><Button label="Create draft plan" onPress={() => void createPlan()} disabled={action.busy || !decimal(total)} /></Card> : null}
      {canWrite && activePlan?.state === "active" && <Card title={editing ? "Edit activity" : "New assessment activity"} subtitle="Use ISO date/time with timezone, e.g. 2027-01-15T09:00:00+06:30.">
        <Select label="Plan category" value={categoryId} onChange={setCategoryId} options={activePlan.categories.map(c => ({ value: c.id, label: `${c.category_code} · ${c.allocated_marks}` }))} />
        <Field label="Item code" value={itemCode} onChange={setItemCode} placeholder="LAB-1" /><Field label="Assessment name" value={itemName} onChange={setItemName} />
        <Field label="Allocated marks" value={mark} onChange={setMark} numeric /><Select label="Mode" value={mode} onChange={setMode} options={[{value:"online",label:"Online"},{value:"in_person",label:"In person"},{value:"hybrid",label:"Hybrid"}]} />
        <Field label="Opens at (optional)" value={opens} onChange={setOpens} /><Field label="Closes at (optional)" value={closes} onChange={setCloses} />
        <Button label={editing ? "Save draft changes" : "Create draft activity"} disabled={action.busy || !itemCode.trim() || !itemName.trim() || !categoryId || !mode || !decimal(mark)} onPress={() => void saveItem()} />
      </Card>}
      {items.data?.map(entry => <Card key={entry.id} title={entry.item_name} subtitle={`${entry.item_code} · ${entry.distributed_mark} marks · ${words(entry.mode_code)}`}><Badge value={entry.state} /><Body muted>Closes {textDate(entry.closes_at)}</Body>
        {canWrite && entry.state === "draft" && <Actions><Button secondary label="Edit draft" onPress={() => { setEditing(entry); setCategoryId(entry.plan_category_id); setItemCode(entry.item_code); setItemName(entry.item_name); setMark(entry.distributed_mark); setMode(entry.mode_code); setOpens(entry.opens_at ?? ""); setCloses(entry.closes_at ?? ""); }} /><Button label="Publish activity" disabled={action.busy} onPress={() => void action.run(() => writeWorkflow(`/assessment-items/${entry.id}/publish`, "POST", {}, entry.revision), "Activity published.")} /></Actions>}
        {canWrite && entry.state === "draft" && <><Field label="Cancellation reason" value={reason} onChange={setReason}/><Button secondary label="Cancel this activity" disabled={action.busy || !reason.trim()} onPress={() => void action.run(() => writeWorkflow(`/assessment-items/${entry.id}/cancel`, "POST", { reason }, entry.revision))} /></>}
      </Card>)}
      {role !== "lecturer" && <Card title="Academic assessment workbook" subtitle="Preview validates the selected term before confirmation.">
        <Actions><Button secondary label="Download template" onPress={() => void action.run(() => downloadWorkflow(`/terms/${selectedOffering.term_id}/assessment-import-template`, "assessment-setup.xlsx"), "")} disabled={action.busy} /><Button label="Preview workbook" onPress={() => void importPreview()} disabled={action.busy} /></Actions>
        {batch && <><Body>Preview status: {batch.state}</Body>{batch.errors.map((issue, index) => <Body key={index}>{issue.sheet} row {issue.row}: {issue.message}</Body>)}<Button label="Confirm validated preview" disabled={action.busy || batch.errors.length > 0} onPress={() => void action.run(() => writeWorkflow(`/assessment-import-previews/${batch.id}/confirm`, "POST", { preview_digest: batch.preview_digest, base_revision: batch.base_revision }, batch.base_revision)).then(result => result && setBatch(null))} /></>}
      </Card>}
    </>}
  </Section>;
}
