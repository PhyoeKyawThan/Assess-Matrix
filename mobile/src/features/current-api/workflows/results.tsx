import { useState } from "react";
import type { Role } from "../types";
import type { ProgramSemester, Publication, ResultSheet, StudentAssessment, Term } from "../generated/types.gen";
import { apiData } from "../client";
import { listAll, writeWorkflow, downloadWorkflow } from "./data";
import { offeringLabel, useItems, useOfferings } from "./staff";
import { Actions, Badge, Body, Button, Card, Empty, Field, Refresh, Section, Select, Status, textDate, useAction, useWorkflowResource } from "./ui";

type Scope = "term" | "program_semester" | "module_offering";
type Prepared = { term: string; scope: Scope; scopeId: string; sheets: ResultSheet[]; expected: number };

export function ResultsWorkspace({ role }: { role: Role }) {
  const offerings = useOfferings(role);
  const sheets = useWorkflowResource(offerings.id ? `result-sheets-${offerings.id}` : null, () => listAll<ResultSheet>(`/module-offerings/${offerings.id}/result-sheets`));
  const lecturer = role === "lecturer";
  const terms = useWorkflowResource(!lecturer ? "publication-terms" : null, () => listAll<Term>("/terms"));
  const semesters = useWorkflowResource(!lecturer ? "publication-semesters" : null, () => listAll<ProgramSemester>("/program-semesters"));
  const [reason, setReason] = useState("");
  const [scope, setScope] = useState<Scope>("module_offering");
  const [term, setTerm] = useState("");
  const [semesterId, setSemesterId] = useState("");
  const [prepared, setPrepared] = useState<Prepared | null>(null);
  const [publication, setPublication] = useState<Publication | null>(null);
  const publications = useWorkflowResource(!lecturer ? "publications" : null, () => listAll<Publication>("/publications"));
  const [confirmPublish, setConfirmPublish] = useState(false);
  const action = useAction(() => { sheets.refresh(); publications.refresh(); });
  const selected = offerings.offering;
  const items = useItems(offerings.id);
  const [reviewItem, setReviewItem] = useState("");
  const currentItem = items.data?.find(row => row.id === reviewItem && row.module_offering_id === selected?.id);
  const reviewMarks = useWorkflowResource(currentItem ? `review-markbook-${currentItem.id}` : null, () => listAll<StudentAssessment>(`/assessment-items/${currentItem!.id}/markbook`));
  const reviewRoster = useWorkflowResource(currentItem && selected ? `review-roster-${selected.id}` : null, () => listAll<{student_id: string; roll_number?: string}>(`/module-offerings/${selected!.id}/analytics`));
  const termId = scope === "module_offering" ? selected?.term_id ?? "" : term;
  function reset() { setPrepared(null); setPublication(null); setConfirmPublish(false); setReviewItem(""); }
  async function transition(sheet: ResultSheet, name: "submit" | "return" | "verify" | "lock") {
    await action.run(() => writeWorkflow<ResultSheet>(`/result-sheets/${sheet.id}/${name}`, "POST", name === "return" ? { reason: reason.trim() } : {}, sheet.revision), "Result sheet updated.");
    reset();
  }
  async function loadEligible() {
    if (!termId) return;
    const sem = semesters.data?.find(row => row.id === semesterId);
    const matching = (offerings.data ?? []).filter(row => row.state === "active" && row.term_id === termId &&
      (scope === "term" || (scope === "module_offering" ? row.id === offerings.id : !!sem && row.program_id === sem.program_id && row.semester_number === sem.semester_number)));
    const result = await action.run(async () => {
      const all: ResultSheet[] = [];
      for (let index = 0; index < matching.length; index += 4) {
        const lists = await Promise.all(matching.slice(index,index+4).map(o => listAll<ResultSheet>(`/module-offerings/${o.id}/result-sheets`)));
        for (const list of lists) all.push(...list.filter(s => s.state === "locked"));
      }
      return { term: termId, scope, scopeId: scope === "module_offering" ? offerings.id : scope === "program_semester" ? semesterId : "", sheets: all, expected: matching.length };
    }, "Locked sheets loaded.");
    if (result) setPrepared(result);
  }
  async function prepare() {
    if (!prepared || !prepared.sheets.length || prepared.sheets.length !== prepared.expected) return;
    const payload = { term_id: prepared.term, scope_code: prepared.scope, result_sheet_ids: prepared.sheets.map(s => s.id),
      ...(prepared.scopeId ? { scope_id: prepared.scopeId } : {}) };
    const data = await action.run(() => writeWorkflow<Publication>("/publications/previews", "POST", payload), "Publication prepared; nothing has been published.");
    if (data) { setPublication(data); setConfirmPublish(false); }
  }
  async function publish() {
    if (!publication || publication.state !== "prepared" || !confirmPublish) return;
    const data = await action.run(() => writeWorkflow<Publication>(`/publications/${publication.id}/publish`, "POST", {}, publication.revision), "Official results published.");
    if (data) { setPublication(data); setConfirmPublish(false); }
  }
  return <Section title={lecturer ? "Submit results" : "Result review and publication"} description="Review complete direct-mark evidence, freeze verified sheets, and explicitly publish official results. Unresolved marks block submission." action={<Refresh onPress={() => { sheets.refresh(); publications.refresh(); }} />}>
    <Status loading={offerings.loading || sheets.loading} error={offerings.error || sheets.error} /><Status loading={action.busy} error={action.error} message={action.message} />
    <Card title="Offering"><Select label="Class offering" value={offerings.id} onChange={v => { offerings.setId(v); reset(); }} options={offerings.choices} /></Card>
    {selected && lecturer && !sheets.loading && !sheets.error && !sheets.data?.length && <Card title="Create draft result sheet"><Button label="Create review sheet" disabled={action.busy} onPress={() => void action.run(() => writeWorkflow<ResultSheet>(`/module-offerings/${selected.id}/result-sheets`, "POST"), "Draft sheet created.")} /></Card>}
    {selected && !sheets.loading && !sheets.error && !sheets.data?.length && !lecturer && <Empty>No sheet has been created for this class.</Empty>}
    {selected && sheets.data?.some(row => row.state !== "locked") && <Card title="Inspect class markbook" subtitle="Review each recorded direct mark before a transition. The server independently checks completeness and freezes official evidence.">
      <Status loading={items.loading || reviewMarks.loading || reviewRoster.loading} error={items.error || reviewMarks.error || reviewRoster.error} />
      <Select label="Assessment to review" value={currentItem?.id ?? ""} onChange={setReviewItem} options={(items.data ?? []).filter(row => row.state === "published" || row.state === "closed").map(row => ({value: row.id, label: `${row.item_code} · ${row.item_name} (${row.distributed_mark})`}))} />
      {currentItem && <><Body muted>{reviewMarks.data?.length ?? 0} recorded marks · {reviewRoster.data?.length ?? 0} active students · maximum {currentItem.distributed_mark}</Body>
        {(reviewRoster.data ?? []).map(row => { const mark = reviewMarks.data?.find(m => m.student_id === row.student_id); return <Card key={row.student_id} title={row.roll_number ? `Roll ${row.roll_number}` : `Student record ${row.student_id}`}><Actions><Badge value={mark?.grading_state ?? "not entered"} /><Body>{mark?.total_mark ?? "No numeric mark"} / {currentItem.distributed_mark}</Body><Badge value={mark?.released_at ? "released" : "private"} /></Actions></Card>; })}
        <Button secondary label="Refresh reviewed marks" onPress={() => { reviewMarks.refresh(); reviewRoster.refresh(); }} />
      </>}
    </Card>}

    {sheets.data?.map(sheet => <Card key={sheet.id} title={`Result sheet ${sheet.id} · version ${sheet.version}`}><Badge value={sheet.state} /><Body muted>Revision {sheet.revision}{sheet.locked_at ? ` · Locked ${textDate(sheet.locked_at)}` : ""}</Body>
      {lecturer && ["draft","returned"].includes(sheet.state) && <Button label="Submit completed sheet" disabled={action.busy} onPress={() => void transition(sheet,"submit")} />}
      {!lecturer && ["submitted","verified"].includes(sheet.state) && <>
        <Actions>{sheet.state === "submitted" && <Button label="Verify evidence" disabled={action.busy} onPress={() => void transition(sheet,"verify")} />}{sheet.state === "verified" && <Button label="Lock verified evidence" disabled={action.busy} onPress={() => void transition(sheet,"lock")} />}</Actions>
        <Field label="Reason for returning the sheet" value={reason} onChange={setReason} />
        <Button secondary label="Return for correction" disabled={action.busy || !reason.trim()} onPress={() => void transition(sheet,"return")} />
      </>}
      {sheet.state === "locked" && <Body muted>Frozen evidence is immutable. Correction/supersession awaits university policy.</Body>}
    </Card>)}
    {!lecturer && <><Card title="Prepare official publication" subtitle="Collect all locked sheets for the chosen scope. Publishing is a separate explicit action.">
      <Select label="Publication scope" value={scope} onChange={v => { if (v) { setScope(v as Scope); reset(); } }} options={[{value:"module_offering",label:"Selected module offering"},{value:"term",label:"Entire term"},{value:"program_semester",label:"Program semester"}]} />
      {scope !== "module_offering" && <Select label="Term" value={term} onChange={v => { setTerm(v); reset(); }} options={(terms.data || []).map(t => ({value:t.id,label:`Academic year record ${t.academic_year_id} · Term ${t.term_number}`}))} />}
      {scope === "program_semester" && <Select label="Program semester" value={semesterId} onChange={v => { setSemesterId(v); reset(); }} options={(semesters.data || []).map(s => ({value:s.id,label:`Program ${s.program_id} · semester ${s.semester_number}`}))} />}
      <Button secondary label="Load eligible locked sheets" disabled={action.busy || !termId || (scope==="program_semester" && !semesterId)} onPress={() => void loadEligible()} />
      {prepared && <><Body>{prepared.sheets.length} / {prepared.expected} expected class sheets locked.</Body>{prepared.sheets.map(sheet => <Body key={sheet.id}>✓ {offerings.data?.find(o => o.id === sheet.module_offering_id) ? offeringLabel(offerings.data.find(o => o.id === sheet.module_offering_id)!) : `Offering ${sheet.module_offering_id}`}</Body>)}<Button label="Prepare publication" disabled={action.busy || !prepared.sheets.length || prepared.sheets.length !== prepared.expected} onPress={() => void prepare()} /></>}
    </Card>
    <Card title="Publication directory" subtitle="Open a prepared or published manifest, or download its authorized official reports.">
      <Status loading={publications.loading} error={publications.error} />
      {!publications.loading && !publications.error && !publications.data?.length && <Empty>No publication manifests.</Empty>}
      {(publications.data ?? []).map(row => <Card key={row.id} title={`Publication ${row.id} · ${row.scope_code}`} subtitle={`Term record ${row.term_id}`}><Badge value={row.state} /><Body muted>{row.published_at ? textDate(row.published_at) : "Not published"}</Body><Button secondary label="Open publication" disabled={action.busy} onPress={() => void action.run(() => apiData<Publication>(`/publications/${row.id}`), "Publication loaded.").then(data => { if (data) { setPublication(data); setConfirmPublish(false); } })} /></Card>)}
    </Card>
    {publication && <Card title={`Publication ${publication.id}`} subtitle={publication.scope_code}><Badge value={publication.state} />
      {publication.state === "prepared" && <><Body muted>Review the scope and confirm that the selected results should become official. The backend will revalidate the locked evidence.</Body>
        {!confirmPublish ? <Button secondary label="Review publication" disabled={action.busy} onPress={() => setConfirmPublish(true)} /> : <Actions><Button label="Confirm manual publication" disabled={action.busy} onPress={() => void publish()} /><Button secondary label="Cancel" onPress={() => setConfirmPublish(false)} /></Actions>}</>}
      {publication.state === "published" && <><Body>Published {textDate(publication.published_at)}</Body><Actions><Button secondary label="Download PDF report" onPress={() => void action.run(() => downloadWorkflow(`/publications/${publication.id}/exports?format=pdf`, `publication-${publication.id}.pdf`), "")} disabled={action.busy} /><Button secondary label="Download Excel report" onPress={() => void action.run(() => downloadWorkflow(`/publications/${publication.id}/exports?format=xlsx`, `publication-${publication.id}.xlsx`), "")} disabled={action.busy} /></Actions></>}
    </Card>}</>}
  </Section>;
}

type Analytic = { student_id: string; roll_number?: string; earned: string; graded_allocation: string; planned_allocation: string; graded_count: number; current_percent: string | null; progress_percent: string | null; sample_size: number; comparable_mean_percent: string | null };
export function AnalyticsWorkspace({ role }: { role: Role }) {
  const offerings = useOfferings(role);
  const report = useWorkflowResource(offerings.id ? `analytics-${offerings.id}` : null, () => listAll<Analytic>(`/module-offerings/${offerings.id}/analytics`));
  return <Section title="Performance analytics" description="Released marks only. Compare equal graded item samples; official results are a separate immutable record." action={<Refresh onPress={report.refresh} />}>
    <Status loading={offerings.loading || report.loading} error={offerings.error || report.error} />
    <Card><Select label="Offering" value={offerings.id} onChange={offerings.setId} options={offerings.choices} /></Card>
    {offerings.id && !report.loading && !report.error && !report.data?.length && <Empty>No active student performance data for this class.</Empty>}
    {report.data?.map(row => <Card key={row.student_id} title={row.roll_number ? `Roll ${row.roll_number}` : `Student record ${row.student_id}`}><Body>Earned {row.earned} / {row.planned_allocation} · graded allocation {row.graded_allocation}</Body><Body>Current achievement: {row.current_percent ?? "—"}{row.current_percent !== null ? "%" : ""} · Earned progress: {row.progress_percent ?? "—"}{row.progress_percent !== null ? "%" : ""}</Body><Body muted>{row.graded_count} graded items · comparable sample {row.sample_size} · mean {row.comparable_mean_percent ?? "—"}{row.comparable_mean_percent !== null ? "%" : ""}</Body></Card>)}
  </Section>;
}
