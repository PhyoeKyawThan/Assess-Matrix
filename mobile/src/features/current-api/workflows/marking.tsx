import { useState } from "react";
import type { Role } from "../types";
import type { AssessmentExtension, ImportBatch, StudentAssessment, Submission, SubmissionVersion } from "../generated/types.gen";
import { listAll, writeWorkflow, pickWorkbook, previewWorkbook, downloadWorkflow } from "./data";
import { useItems, useOfferings } from "./staff";
import { Actions, Badge, Body, Button, Card, Empty, Field, Refresh, Section, Select, Status, textDate, useAction, useWorkflowResource } from "./ui";

type StudentMetric = { student_id: string; roll_number?: string; earned: string; item_count: number; current_percent: string | null };
const marksPattern = /^\d+(?:\.\d{1,2})?$/;
const states = ["graded", "late", "ungraded", "missing", "absent", "excused"].map(value => ({ value, label: value }));

function useScope(role: Role) {
  const offerings = useOfferings(role);
  const items = useItems(offerings.id);
  const students = useWorkflowResource(offerings.id ? `scope-students-${offerings.id}` : null, () => listAll<StudentMetric>(`/module-offerings/${offerings.id}/analytics`));
  const choices = students.data?.map(s => ({ value: s.student_id, label: s.roll_number ? `Roll ${s.roll_number}` : `Student record ${s.student_id}` })) ?? [];
  return { offerings, items, students, choices };
}

export function Markbook() {
  const { offerings, items, students, choices } = useScope("lecturer");
  const marks = useWorkflowResource(items.item ? `markbook-${items.item.id}` : null, () => listAll<StudentAssessment>(`/assessment-items/${items.id}/markbook`));
  const [student, setStudent] = useState("");
  const [mark, setMark] = useState("");
  const [state, setState] = useState("");
  const [feedback, setFeedback] = useState("");
  const [batch, setBatch] = useState<ImportBatch | null>(null);
  const [releaseConfirm, setReleaseConfirm] = useState(false);
  const action = useAction(() => { marks.refresh(); items.refresh(); });
  const selected = items.item;
  const numeric = state === "graded" || state === "late";
  const validMark = !numeric || (marksPattern.test(mark.trim()) && !!selected && Number(mark) <= Number(selected.distributed_mark));
  function chooseStudent(id: string) {
    setStudent(id);
    const current = marks.data?.find(m => m.student_id === id);
    setMark(current?.total_mark ?? ""); setState(current?.grading_state ?? ""); setFeedback(current?.feedback ?? "");
  }
  async function save() {
    if (!selected || !student || !state || !validMark) return;
    await action.run(() => writeWorkflow(`/assessment-items/${selected.id}/marks`, "PUT", {
      marks: [{ student_id: student, total_mark: numeric ? mark.trim() : null, grading_state: state, feedback: feedback.trim() || null }],
    }, selected.revision), "Mark saved. It remains private until release.");
  }
  async function workbook() {
    if (!selected || !offerings.id) return;
    const form = await action.run(() => pickWorkbook({ offering_id: offerings.id, assessment_item_id: selected.id }), "");
    if (form) {
      const data = await action.run(() => previewWorkbook<ImportBatch>("/mark-import-previews", form), "Markbook preview generated.");
      if (data) setBatch(data);
    }
  }
  return <Section title="Markbook" description="Enter exact marks, retain missing or excused states without numeric marks, and explicitly release feedback." action={<Refresh onPress={() => { items.refresh(); marks.refresh(); students.refresh(); }} />}>
    <Status loading={offerings.loading || items.loading || marks.loading || students.loading} error={offerings.error || items.error || marks.error || students.error} /><Status loading={action.busy} error={action.error} message={action.message} />
    <Card title="Class and assessment">
      <Select label="Offering" value={offerings.id} onChange={id => { offerings.setId(id); items.setId(""); chooseStudent(""); setBatch(null); setReleaseConfirm(false); }} options={offerings.choices} />
      <Select label="Assessment" value={items.id} onChange={id => { items.setId(id); chooseStudent(""); setBatch(null); setReleaseConfirm(false); }} options={items.choices} />
      {selected && <Body>{selected.distributed_mark} maximum marks · {selected.state} · revision {selected.revision}</Body>}
    </Card>
    {selected && <><Card title="Direct marks" subtitle="Select a roll number from the authorized class. Use Excel for bulk entry.">
      <Select label="Student" value={student} onChange={chooseStudent} options={choices} />
      <Select label="Grading state" value={state} onChange={setState} options={states} />
      {numeric && <Field label="Marks obtained" value={mark} onChange={setMark} numeric placeholder={`0 – ${selected.distributed_mark}`} />}
      {!validMark && <Body muted>Enter an exact mark within the allocation, with at most two decimal places.</Body>}
      <Field label="Feedback" value={feedback} onChange={setFeedback} multiline />
      <Button label="Save mark" onPress={() => void save()} disabled={action.busy || !student || !state || !validMark} />
    </Card>
    <Card title="Excel markbook" subtitle="Use the exact scoped template and confirm only an error-free preview.">
      <Actions><Button secondary label="Download markbook template" disabled={action.busy} onPress={() => void action.run(() => downloadWorkflow(`/module-offerings/${offerings.id}/markbook-template`, "markbook.xlsx"), "")} /><Button label="Preview marks workbook" disabled={action.busy} onPress={() => void workbook()} /></Actions>
      {batch && <><Body>Preview: {batch.state}</Body>{batch.errors.map((issue, index) => <Body key={index}>{issue.sheet} row {issue.row}: {issue.message}</Body>)}<Button label="Confirm validated marks" disabled={action.busy || !!batch.errors.length} onPress={() => void action.run(() => writeWorkflow(`/mark-import-previews/${batch.id}/confirm`, "POST", { preview_digest: batch.preview_digest, base_revision: batch.base_revision }, batch.base_revision)).then(res => res && setBatch(null))} /></>}
    </Card>
    <Card title="Release marks and feedback" subtitle="Releasing makes eligible marks visible to their students. This does not publish official results.">
      {!releaseConfirm ? <Button secondary label="Review release" onPress={() => setReleaseConfirm(true)} disabled={action.busy || !marks.data?.length} /> : <Actions><Button label="Confirm release of eligible marks" disabled={action.busy} onPress={() => void action.run(() => writeWorkflow(`/assessment-items/${selected.id}/marks/release`, "POST", {}, selected.revision), "Marks released.").then(() => setReleaseConfirm(false))} /><Button secondary label="Cancel" onPress={() => setReleaseConfirm(false)} /></Actions>}
    </Card>
    {!marks.loading && !marks.error && !marks.data?.length && <Empty>No marks entered for this activity yet.</Empty>}
    {marks.data?.map(row => <Card key={row.id} title={`Student record ${row.student_id}`}><Actions><Badge value={row.grading_state} /><Body>{row.total_mark ?? "No numeric mark"}</Body><Badge value={row.released_at ? "released" : "private"} /></Actions><Body>{row.feedback || "No feedback"}</Body><Button secondary label="Edit mark" onPress={() => chooseStudent(row.student_id)} /></Card>)}</>}
  </Section>;
}

export function SubmissionsWorkspace({ role }: { role: Role }) {
  const { offerings, items, students, choices } = useScope(role);
  const submissions = useWorkflowResource(items.item ? `submissions-${items.item.id}` : null, () => listAll<Submission>(`/assessment-items/${items.id}/submissions`));
  const extensions = useWorkflowResource(items.item ? `extensions-${items.item.id}` : null, () => listAll<AssessmentExtension>(`/assessment-items/${items.id}/extensions`));
  const [student, setStudent] = useState("");
  const [deadline, setDeadline] = useState("");
  const [reason, setReason] = useState("");
  const [extension, setExtension] = useState<AssessmentExtension | null>(null);

  const [versions, setVersions] = useState<Record<string, SubmissionVersion[]>>({});
  const action = useAction(() => { submissions.refresh(); extensions.refresh(); });
  async function grant() {
    if (!items.item || !student || !deadline.trim() || !reason.trim()) return;
    const body = {student_id: student, revised_deadline: new Date(deadline.trim()).toISOString(), reason: reason.trim()};
    const result = await action.run(() => writeWorkflow<{id:string}>(`/assessment-items/${items.id}/extensions`, "POST", body), "Individual extension granted.");
    if (result) { setStudent(""); setDeadline(""); setReason(""); }
  }
  async function update() {
    if (!extension || !deadline.trim() || !reason.trim()) return;
    const result = await action.run(() => writeWorkflow<AssessmentExtension>(`/assessment-extensions/${extension.id}`, "PATCH", {
      student_id: extension.student_id, revised_deadline: new Date(deadline.trim()).toISOString(), reason: reason.trim(),
    }, extension.revision), "Extension updated.");
    if (result) { setExtension(null); setStudent(""); setDeadline(""); setReason(""); }
  }
  return <Section title="Submissions and extensions" description="Review authorized, immutable submission versions and grant individual deadline extensions. Files remain policy-gated." action={<Refresh onPress={() => { submissions.refresh(); extensions.refresh(); }} />}>
    <Status loading={offerings.loading || items.loading || students.loading || submissions.loading} error={offerings.error || items.error || students.error || submissions.error} /><Status loading={action.busy} error={action.error} message={action.message} />
    <Card title="Select an activity"><Select label="Offering" value={offerings.id} onChange={id => { offerings.setId(id); items.setId(""); setStudent(""); setExtension(null); setDeadline(""); setReason(""); }} options={offerings.choices} /><Select label="Activity" value={items.id} onChange={id => { items.setId(id); setExtension(null); setStudent(""); setDeadline(""); setReason(""); }} options={items.choices} /></Card>
    {items.item && <><Card title="Individual extension" subtitle="Enter a future ISO deadline with timezone, later than the original closing time. No automatic penalty is applied.">
      {extension ? <Body>Editing extension for {choices.find(c => c.value === extension.student_id)?.label ?? "student " + extension.student_id}</Body> : <Select label="Student" value={student} onChange={setStudent} options={choices} />}
      <Field label="Revised deadline" value={deadline} onChange={setDeadline} placeholder="2027-01-15T17:00:00+06:30" />
      <Field label="Reason" value={reason} onChange={setReason} multiline />
      {extension ? <Actions><Button label="Update existing extension" disabled={action.busy || !deadline.trim() || !reason.trim()} onPress={() => void update().catch(error => action.run(() => Promise.reject(error)))} /><Button secondary label="Cancel edit" onPress={() => { setExtension(null); setStudent(""); setDeadline(""); setReason(""); }} /></Actions> : <Button label="Grant extension" disabled={action.busy || !student || !deadline.trim() || !reason.trim()} onPress={() => void grant().catch(error => action.run(() => Promise.reject(error)))} />}
      <Status loading={extensions.loading} error={extensions.error} />
      {(extensions.data ?? []).map(row => <Card key={row.id} title={choices.find(c => c.value === row.student_id)?.label ?? `Student ${row.student_id}`} subtitle={textDate(row.revised_deadline)}><Body>{row.reason}</Body><Button secondary label="Edit extension" onPress={() => { setExtension(row); setStudent(row.student_id); setDeadline(row.revised_deadline); setReason(row.reason); }} /></Card>)}
    </Card>
    {!submissions.loading && !submissions.error && !submissions.data?.length && <Empty>No submissions for this activity.</Empty>}
    {submissions.data?.map(row => <Card key={row.id} title={`Submission ${row.id}`} subtitle={`Roster enrollment ${row.module_enrollment_id}`}><Badge value={row.state} /><Body>{row.versions.length} version(s)</Body>
      <Button secondary label="View version history" disabled={action.busy} onPress={() => void action.run(() => listAll<SubmissionVersion>(`/submissions/${row.id}/versions`), "Version history loaded.").then(value => value && setVersions(old => ({ ...old, [row.id]: value })))} />
      {(versions[row.id] ?? row.versions).map(version => <Card key={version.id} title={`Version ${version.version_number}`} subtitle={textDate(version.submitted_at)}><Body>{version.text_payload || "No text"}</Body>{version.url_payload && <Body>{version.url_payload}</Body>}</Card>)}</Card>)}</>}
  </Section>;
}
