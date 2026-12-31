import { useState } from "react";
import { Text, View } from "react-native";
import { Link } from "expo-router";

import { apiData } from "../client";
import type { AssessmentItem, ResultSnapshot, StudentAssessment, Submission, SubmissionVersion, Target, TermPlacement } from "../generated/types.gen";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { listAll, writeWorkflow } from "./data";
import { Actions, Badge, Body, Button, Card, Empty, Field, Refresh, Section, Status, textDate, useAction, useWorkflowResource } from "./ui";

type Progress = {
  offering_id: string; term_id: string; student_id: string; module_code?: string; module_name?: string; roll_number?: string; earned: string;
  graded_allocation: string; planned_allocation: string; graded_count: number;
  released_count: number; item_count: number; current_percent: string | null; progress_percent: string | null;
  categories: (Omit<Progress, "categories" | "offering_id" | "term_id" | "student_id"> & { code: string })[];
};
const pct = (value: string | null) => value == null ? "—" : `${value}%`;
function ProgressBar({ value }: { value: string | null }) {
  const { palette } = useAppTheme();
  const numeric = value === null ? 0 : Number(value);
  const width = `${Number.isFinite(numeric) ? Math.max(0, Math.min(100, numeric)) : 0}%` as `${number}%`;
  return <View accessibilityLabel={`Earned progress ${pct(value)}`} style={{ height: 9, borderRadius: 8, overflow: "hidden", backgroundColor: palette.border }}><View style={{ width, height: "100%", backgroundColor: palette.success }} /></View>;
}
function TitleValue({ title, value }: { title: string; value: string }) {
  const { palette } = useAppTheme();
  return <View style={{ flexBasis: 115, flexGrow: 1, gap: 4 }}><Text style={{ color: palette.muted, fontSize: 12 }}>{title}</Text><Text style={{ color: palette.text, fontSize: 21, fontWeight: "800" }}>{value}</Text></View>;
}

export function StudentProgress() {
  const progress = useWorkflowResource("student-progress", () => apiData<{ offerings: Progress[] }>("/me/progress"));
  const { palette } = useAppTheme();
  return <Section title="My progress" description="Live progress is calculated only from released marks. Official results appear separately." action={<Refresh onPress={progress.refresh} />}>
    <Card><Actions><Link href={"/student/tasks" as never} asChild><Text accessibilityRole="link" style={{ color: palette.action, fontWeight: "700", padding: 8 }}>View my tasks</Text></Link><Link href={"/student/results" as never} asChild><Text accessibilityRole="link" style={{ color: palette.action, fontWeight: "700", padding: 8 }}>Official results</Text></Link><Link href={"/student/targets" as never} asChild><Text accessibilityRole="link" style={{ color: palette.action, fontWeight: "700", padding: 8 }}>Set goals</Text></Link></Actions></Card>
    <Status loading={progress.loading} error={progress.error} />
    {!progress.loading && !progress.error && !progress.data?.offerings.length && <Empty>No active module progress yet.</Empty>}
    {progress.data?.offerings.map(row => <Card key={row.offering_id} title={row.module_code ? `${row.module_code} · ${row.module_name ?? "Module"}` : `Module offering ${row.offering_id}`} subtitle="Released marks only">
      <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 12 }}>
        <TitleValue title="Earned marks" value={`${row.earned} / ${row.planned_allocation}`} />
        <TitleValue title="Current achievement" value={pct(row.current_percent)} />
        <TitleValue title="Earned progress" value={pct(row.progress_percent)} />
        <TitleValue title="Graded activities" value={`${row.graded_count} / ${row.item_count}`} />
      </View><ProgressBar value={row.progress_percent} />
      {row.categories.map(category => <View key={category.code} style={{ gap: 6 }}><Body>{category.code} · {category.earned}/{category.planned_allocation} · {pct(category.progress_percent)}</Body><ProgressBar value={category.progress_percent} /></View>)}
    </Card>)}
  </Section>;
}

export function StudentTasks() {
  const tasks = useWorkflowResource("my-tasks", () => listAll<AssessmentItem>("/me/tasks"));
  const progress = useWorkflowResource("student-progress", () => apiData<{ offerings: Progress[] }>("/me/progress"));
  const offeringLabels = new Map((progress.data?.offerings ?? []).map(o => [o.offering_id, o.module_code || `Module offering ${o.offering_id}`]));
  const [selected, setSelected] = useState("");
  const [payload, setPayload] = useState("");
  const [url, setUrl] = useState("");
  const saved = useWorkflowResource("my-submissions", () => listAll<Submission>("/me/submissions"));
  const [recent, setReceipts] = useState<Record<string, Submission>>({});
  const receipts = { ...Object.fromEntries((saved.data ?? []).map(row => [row.assessment_item_id, row])), ...recent };
  const [versions, setVersions] = useState<SubmissionVersion[]>([]);
  const action = useAction(() => { tasks.refresh(); saved.refresh(); });
  const current = tasks.data?.find(task => task.id === selected);
  async function submit() {
    if (!current) return;
    const res = await action.run(() => writeWorkflow<Submission>(`/assessment-items/${current.id}/submissions`, "POST", { text_payload: payload.trim() || null, url_payload: url.trim() || null, attachment_ids: [] }), "Submission saved and versioned.");
    if (res) { setReceipts(old => ({ ...old, [current.id]: res })); setVersions(res.versions); setPayload(""); setUrl(""); }
  }
  return <Section title="Assessment tasks" description="Review published activities, effective deadlines and online submission options. Private file attachments remain disabled." action={<Refresh onPress={() => { tasks.refresh(); saved.refresh(); }} />}>
    <Status loading={tasks.loading || saved.loading} error={tasks.error || saved.error} /><Status loading={action.busy} error={action.error} message={action.message} />
    {!tasks.loading && !tasks.error && !tasks.data?.length && <Empty>No published tasks are available.</Empty>}
    {tasks.data?.map(task => <Card key={task.id} title={task.item_name} subtitle={`${offeringLabels.get(task.module_offering_id) ?? `Module offering ${task.module_offering_id}`} · ${task.item_code} · ${task.distributed_mark} marks`}>
      <Actions><Badge value={task.state} /><Badge value={task.mode_code} /></Actions>
      <Body>Opens: {textDate(task.opens_at)}</Body><Body>Effective deadline: {textDate(task.closes_at)}</Body>
      {task.mode_code === "in_person" ? <Body muted>Attend in person; online submissions are not accepted.</Body> : <Button secondary label={task.id === selected ? "Selected task" : receipts[task.id] ? "View or revise submission" : "Open submission"} onPress={() => { setSelected(task.id); setPayload(""); setUrl(""); setVersions(receipts[task.id]?.versions ?? []); }} disabled={task.state !== "published"} />}
    </Card>)}
    {current && <Card title={`Submit: ${current.item_name}`} subtitle="The server validates deadlines and active enrollment. Each successful submission creates an immutable version.">
      <Field label="Text response" value={payload} onChange={setPayload} multiline placeholder="Enter your response" />
      <Field label="Resource URL (optional)" value={url} onChange={setUrl} placeholder="https://..." />
      <Actions><Button label="Submit new version" onPress={() => void submit()} disabled={action.busy || (!payload.trim() && !url.trim()) || current.mode_code === "in_person" || current.state !== "published"} />
        {receipts[current.id] && <Button secondary label="Refresh version history" onPress={() => void action.run(() => listAll<SubmissionVersion>(`/submissions/${receipts[current.id]!.id}/versions`), "Versions loaded.").then(v => v && setVersions(v))} disabled={action.busy} />}</Actions>
      {versions.map(version => <Card key={version.id} title={`Version ${version.version_number}`} subtitle={textDate(version.submitted_at)}><Body>{version.text_payload || "No text"}</Body>{version.url_payload && <Body>{version.url_payload}</Body>}</Card>)}
      <Body muted>Saved versions are retained across sessions.</Body>
    </Card>}
    {(saved.data ?? []).filter(row => !(tasks.data ?? []).some(task => task.id === row.assessment_item_id)).map(row => <Card key={row.id} title={`Past submission · assessment ${row.assessment_item_id}`} subtitle="Retained version history">
      <Badge value={row.state} />{row.versions.map(version => <Card key={version.id} title={`Version ${version.version_number}`} subtitle={textDate(version.submitted_at)}><Body>{version.text_payload || "No text"}</Body>{version.url_payload && <Body>{version.url_payload}</Body>}</Card>)}</Card>)}
  </Section>;
}

export function StudentMarks() {
  const marks = useWorkflowResource("my-marks", () => listAll<StudentAssessment>("/me/marks"));
  const tasks = useWorkflowResource("my-tasks", () => listAll<AssessmentItem>("/me/tasks"));
  const label = new Map((tasks.data || []).map(t => [t.id, t.item_name]));
  return <Section title="Marks and feedback" description="Only marks explicitly released by your lecturer are shown." action={<Refresh onPress={marks.refresh} />}>
    <Status loading={marks.loading} error={marks.error} />
    {!marks.loading && !marks.error && !marks.data?.length && <Empty>No marks have been released yet.</Empty>}
    {marks.data?.map(mark => <Card key={mark.id} title={label.get(mark.assessment_item_id) || `Assessment ${mark.assessment_item_id}`}><Actions><Badge value={mark.grading_state} /><Body>{mark.total_mark ?? "Not graded"}{mark.total_mark !== null ? " marks" : ""}</Body></Actions><Body muted>Released {textDate(mark.released_at)}</Body><Body>{mark.feedback || "No feedback provided."}</Body></Card>)}
  </Section>;
}

export function StudentResults() {
  const results = useWorkflowResource("my-results", () => listAll<ResultSnapshot>("/me/results"));
  return <Section title="Official results" description="Published, locked result records only. Totals and assessment details are read from immutable official evidence." action={<Refresh onPress={results.refresh} />}>
    <Status loading={results.loading} error={results.error} />
    {!results.loading && !results.error && !results.data?.length && <Empty>No official results have been published for your account.</Empty>}
    {results.data?.map(row => <Card key={row.id} title={`${row.module_code} · ${row.module_name}`} subtitle={`${row.academic_year} · Term ${row.term_number} · ${row.program_code} · Semester ${row.semester_number}`}>
      <Badge value="published" /><View style={{ flexDirection: "row" }}><TitleValue title="Official direct total" value={`${row.obtained} / ${row.allocated}`} /></View>
      <Body>Roll {row.roll_number} · Section {row.section_code || "Unsplit"} · Published {textDate(row.published_at)}</Body>
      {row.items.map(item => <Card key={item.code} title={`${item.code} · ${item.name}`} subtitle={item.category}><Actions><Body>{item.obtained} / {item.allocated}</Body><Badge value={item.state} /></Actions></Card>)}
      <Body muted>Publication {row.publication_id} · Verified evidence: {row.evidence_digest.slice(0, 12)}…</Body></Card>)}
  </Section>;
}

export function StudentHistory() {
  const history = useWorkflowResource("my-history", () => listAll<TermPlacement>("/me/history"));
  return <Section title="Academic history" description="Your recorded term placements." action={<Refresh onPress={history.refresh} />}>
    <Status loading={history.loading} error={history.error} />
    {!history.loading && !history.error && !history.data?.length && <Empty>No term placements recorded.</Empty>}
    {history.data?.map(row => <Card key={row.id} title={`Semester ${row.semester_number} · Roll ${row.roll_number}`} subtitle={`Term record ${row.term_id}`}><Badge value={row.state} /><Body>Section {row.section_code || "Unsplit"}</Body></Card>)}
  </Section>;
}

export function StudentTargets() {
  const targets = useWorkflowResource("my-targets", () => listAll<Target>("/me/targets"));
  const [scope, setScope] = useState("");
  const [value, setValue] = useState("");
  const [selected, setSelected] = useState<Target | null>(null);
  const action = useAction(targets.refresh);
  async function save() {
    if (!scope.trim() || !/^\d+(\.\d+)?$/.test(value.trim())) return;
    const updated = await action.run(() => writeWorkflow<Target>(selected ? `/me/targets/${selected.id}` : "/me/targets", selected ? "PATCH" : "POST", { scope: scope.trim(), target_value: value.trim() }, selected?.revision));
    if (updated) { setSelected(null); setScope(""); setValue(""); }
  }
  return <Section title="My targets" description="Private personal goals; they never alter official assessment marks." action={<Refresh onPress={targets.refresh} />}>
    <Status loading={targets.loading} error={targets.error} /><Status loading={action.busy} error={action.error} message={action.message} />
    <Card title={selected ? "Edit target" : "New personal target"}><Field label="Goal scope" value={scope} onChange={setScope} placeholder="Example: CS301 progress" /><Field label="Target value" value={value} onChange={setValue} numeric placeholder="80.00" /><Actions><Button label="Save target" onPress={() => void save()} disabled={action.busy || !scope.trim() || !/^\d+(\.\d+)?$/.test(value.trim())} />{selected && <Button secondary label="Cancel edit" onPress={() => { setSelected(null); setScope(""); setValue(""); }} />}</Actions></Card>
    {targets.data?.map(target => <Card key={target.id} title={target.scope}><Body>{target.target_value}</Body><Button secondary label="Edit" onPress={() => { setSelected(target); setScope(target.scope); setValue(target.target_value); }} /></Card>)}
  </Section>;
}
