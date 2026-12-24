import { assignmentKey, cohortParams } from "../domain/teaching";
import { useEffect, useState } from "react";
import { Modal, Pressable, ScrollView, StyleSheet, View } from "react-native";
import { Picker } from "@react-native-picker/picker";

import { authenticatedFetch } from "@/features/auth/data/authenticated-fetch";
import { listUsers } from "@/features/users/data/users-api";
import { readJson } from "@/shared/api/client";
import type { AcademicYearsRecord, AcademicPeriodsRecord, AdminUser, ModulesRecord, ModuleAssignmentModule, ModuleAssignmentPage, ModuleAssignmentReceipt } from "@/shared/api/generated";
import { DatePickerField } from "@/shared/components/date-picker-field";
import { Icon } from "@/shared/components/icon";
import { PageNavigation } from "@/shared/components/page-navigation";
import { Text, TextInput } from "@/shared/i18n/localized-text";
import { useI18n } from "@/shared/i18n/i18n-provider";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { spacing } from "@/shared/theme/tokens";
import { listChoices, saveCatalog } from "../data/catalog-api";

const issue = (error: unknown) => error instanceof Error ? error.message : "The request failed.";
const count = (n: number, label: string) => `${n} ${label}${n === 1 ? "" : "s"}`;

export function YearlyLecturersPage(_props: { embedded?: boolean } = {}) {
  const { palette } = useAppTheme(); const { t } = useI18n();
  const [years, setYears] = useState<AcademicYearsRecord[]>(); const [periods, setPeriods] = useState<AcademicPeriodsRecord[]>([]); const [periodId, setPeriodId] = useState(""); const [catalogModules, setCatalogModules] = useState<ModulesRecord[]>();
  const [year, setYear] = useState(""); const [newYear, setNewYear] = useState(false);
  const [draft,setDraft]=useState({program:"",section:""});
  const [group,setGroup]=useState({program:"",section:""});
  const [searchDraft, setSearchDraft] = useState(""); const [semesterDraft, setSemesterDraft] = useState("");
  const [search, setSearch] = useState(""); const [semester, setSemester] = useState("");
  const [page, setPage] = useState(1); const [revision, setRevision] = useState(0);
  const [data, setData] = useState<ModuleAssignmentPage>(); const [editing, setEditing] = useState<ModuleAssignmentModule>();
  const [error, setError] = useState(""); const [notice, setNotice] = useState("");
  useEffect(() => { let active = true;
    void Promise.all([listChoices<AcademicYearsRecord>("academic-years"), listChoices<ModulesRecord>("modules"), listChoices<AcademicPeriodsRecord>("academic-periods")])
      .then(([yearRows, moduleRows, periodRows]) => { if (active) { setYears(yearRows); setCatalogModules(moduleRows); setPeriods(periodRows); } })
      .catch((caught: unknown) => { if (active) setError(issue(caught)); });
    return () => { active = false; };
  }, []);
  useEffect(() => { if (!periodId) return; let active = true;
    const params = new URLSearchParams({ search, page: String(page) }); if (semester) params.set("semester", semester);
    cohortParams(params,group.program,group.section);
    void authenticatedFetch(`/academic-periods/${periodId}/module-assignments/?${params}`).then(readJson<ModuleAssignmentPage>)
      .then((result) => { if (active) setData(result); }).catch((caught: unknown) => { if (active) setError(issue(caught)); });
    return () => { active = false; };
  }, [periodId, search, semester, page, revision, group]);
  const selectedYear = years?.find((row) => row.id === year); const selectedPeriod = periods.find((row) => row.id === periodId && row.academic_year_id === year);
  const styles = makeStyles(palette);
  function load() { setError(""); setNotice(""); setData(undefined); setGroup(draft); setSearch(searchDraft.trim()); setSemester(semesterDraft); setPage(1); setRevision((n) => n + 1); }
  function saved(receipt: ModuleAssignmentReceipt) {
    setData((current) => current && ({ ...current, results: current.results.map((row) => assignmentKey(row) === assignmentKey(receipt)
      ? { ...row, ...receipt, module_offering_id: receipt.module_offering_id, lecturer_id: receipt.lecturer_id, lecturer_label: receipt.lecturer_label } : row) }));
    setEditing(undefined); setNotice(`${receipt.lecturer_label} assigned for Term ${selectedPeriod?.term}.`);
  }
  return <ScrollView style={styles.page} contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
    <View style={styles.heading}><View style={styles.headingIcon}><Icon name="teaching" size={22} color={palette.action} /></View><View style={{ flex: 1 }}>
      <Text style={styles.title}>Module assignments</Text><Text style={styles.muted}>Assign lecturers to each program and section for this term.</Text></View>
      <Pressable style={styles.outlineButton} onPress={() => { setError(""); setNewYear(true); }}><Icon name="add" color={palette.action} /><Text style={styles.actionText}>New year</Text></Pressable></View>
    {!!error && !editing && <Text accessibilityRole="alert" style={styles.error}>{error}</Text>}
    {!!notice && <Text accessibilityRole="alert" style={styles.success}>{notice}</Text>}
    <View style={styles.card}><Text style={styles.label}>Academic year</Text><Picker selectedValue={year} onValueChange={(value) => { setYear(value); setPeriodId(""); setEditing(undefined); setData(undefined); setPage(1); setNotice(""); setError(""); }} style={styles.picker}>
      <Picker.Item label={t(years ? "Select academic year" : "Loading academic years…")} value="" />{years?.map((row) => <Picker.Item key={row.id} label={row.name} value={row.id} />)}</Picker></View>
    {selectedYear && <View style={styles.card}><Text style={styles.label}>Term</Text><Picker selectedValue={periodId} onValueChange={(value) => { setPeriodId(value); setPage(1); setNotice(""); setError(""); setData(undefined); }} style={styles.picker}><Picker.Item label="Select term" value="" />{periods.filter((row) => row.academic_year_id === year).map((row) => <Picker.Item key={row.id} label={`Term ${row.term}`} value={row.id} />)}</Picker></View>}
    {selectedYear && selectedPeriod && <>
      <View style={styles.card}><Text style={styles.sectionTitle}>Find modules</Text>
        <TextInput style={styles.input} placeholder="Module code or title" value={searchDraft} maxLength={150} onChangeText={setSearchDraft} />
        <Text style={styles.label}>Program</Text><Picker selectedValue={draft.program} onValueChange={(program)=>setDraft({...draft,program})} style={styles.picker}>
          <Picker.Item label={t("All programs")} value="" />{["CST","CS","CT"].map(code=><Picker.Item key={code} label={code} value={code}/>)}
        </Picker>
        <Text style={styles.label}>Section</Text><TextInput style={styles.input} maxLength={12} value={draft.section} onChangeText={section=>setDraft({...draft,section})}/>
        <Text style={styles.muted}>Enter a section to plan a class. Leave empty for all, or use * for unsplit.</Text>
        <Text style={styles.label}>Semester</Text><Picker selectedValue={semesterDraft} onValueChange={setSemesterDraft} style={styles.picker}><Picker.Item label="All semesters" value="" />{[...new Set((catalogModules ?? []).map((row) => row.semester))].sort((a,b) => a-b).map((value) => <Picker.Item key={value} label={String(value)} value={String(value)} />)}</Picker>
        <View style={styles.actions}><Pressable style={styles.primaryButton} onPress={load}><Icon name="filter" color={palette.onAction} /><Text style={styles.primaryText}>Apply filters</Text></Pressable>
          <Pressable style={styles.outlineButton} onPress={() => { setSearchDraft(""); setSemesterDraft(""); setDraft({program:"",section:""});setGroup({program:"",section:""}); setError(""); setData(undefined); setSearch(""); setSemester(""); setPage(1); setRevision((n) => n + 1); }}><Text style={styles.actionText}>Clear</Text></Pressable></View>
      </View>
      {!data && !error && <Text style={styles.muted}>Loading modules…</Text>}
      {data && <><Text style={styles.muted}>{count(data.count, "module")}</Text>
        {!data.results.length ? <View style={styles.card}><Text style={styles.muted}>No modules match these filters.</Text></View> : data.results.map((module) => <View key={assignmentKey(module)} style={styles.moduleCard}>
          <View style={styles.moduleTitle}><View style={styles.moduleIcon}><Icon name="modules" color={palette.action} /></View><View style={{ flex: 1 }}><Text style={styles.moduleCode}>{module.code} · {module.program_code} {module.section || (module.program_code === "LEGACY" ? "" : t("Unsplit"))}</Text><Text style={styles.muted}>{module.title}</Text></View></View>
          <View style={styles.moduleFoot}><View style={{ flex: 1 }}><Text style={styles.label}>Assigned lecturer</Text><Text style={[styles.assignment, !module.lecturer_id && { color: palette.warning }]}>{module.lecturer_label ?? "Unassigned"}</Text></View>
            <Pressable disabled={module.program_code==="LEGACY"} style={styles.outlineButton} onPress={() => { setError(""); setEditing(module); }}><Icon name="edit" color={palette.action} /><Text style={styles.actionText}>{module.lecturer_id ? "Change" : "Assign"}</Text></Pressable></View>
        </View>)}
        {(data.previous || data.next) && <PageNavigation page={page} previous={!!data.previous} next={!!data.next}
          onChange={(value) => { setData(undefined); setError(""); setPage(value); }} />}
      </>}
    </>}
    {newYear && <NewYearModal onClose={() => setNewYear(false)} onCreated={(record) => { setYears((rows) => [record, ...(rows ?? [])]); setNewYear(false); setYear(record.id); setPeriodId(""); setPage(1); setData(undefined); setNotice(`Created ${record.name}.`); }} />}
    {editing && selectedYear && selectedPeriod && <LecturerModal year={selectedYear} period={selectedPeriod} module={editing} error={error} onError={setError} onClose={() => { setEditing(undefined); setError(""); }} onSaved={saved} />}
  </ScrollView>;
}

function NewYearModal({ onClose, onCreated }: { onClose: () => void; onCreated: (row: AcademicYearsRecord) => void }) {
  const { palette } = useAppTheme(); const [name, setName] = useState(""); const [start, setStart] = useState(""); const [end, setEnd] = useState(""); const [error, setError] = useState(""); const [busy, setBusy] = useState(false); const s = makeStyles(palette);
  async function submit() { if (!name.trim() || !start || !end || end < start || busy) return; setBusy(true); setError("");
    try { onCreated(await saveCatalog<AcademicYearsRecord>("academic-years", { name: name.trim(), starts_on: start, ends_on: end })); }
    catch (caught) { setError(issue(caught)); } finally { setBusy(false); }
  }
  return <Modal visible transparent animationType="slide" onRequestClose={onClose}><View style={s.scrim}><View style={s.modal}>
    <View style={s.modalHeading}><Text style={s.sectionTitle}>New academic year</Text><Pressable onPress={onClose}><Icon name="close" color={palette.muted} /></Pressable></View>
    <Text style={s.label}>Academic year name</Text><TextInput style={s.input} value={name} maxLength={150} onChangeText={setName} placeholder="For example, 2027–2028" />
    <Text style={s.label}>Start date</Text><DatePickerField label="Start date" kind="date" value={start} onChange={setStart} palette={palette} disabled={busy} />
    <Text style={s.label}>End date</Text><DatePickerField label="End date" kind="date" value={end} onChange={setEnd} palette={palette} disabled={busy} />
    {!!error && <Text style={s.error}>{error}</Text>}<View style={s.actions}><Pressable disabled={busy || !name.trim() || !start || !end || end < start} style={s.primaryButton} onPress={() => void submit()}><Text style={s.primaryText}>{busy ? "Saving…" : "Create academic year"}</Text></Pressable><Pressable style={s.outlineButton} onPress={onClose}><Text style={s.actionText}>Cancel</Text></Pressable></View>
  </View></View></Modal>;
}

function LecturerModal({ year, period, module, error, onError, onClose, onSaved }: { year: AcademicYearsRecord; period: AcademicPeriodsRecord; module: ModuleAssignmentModule; error: string; onError: (e: string) => void; onClose: () => void; onSaved: (r: ModuleAssignmentReceipt) => void }) {
  const { palette } = useAppTheme();
  const [queryDraft, setQueryDraft] = useState(""); const [query, setQuery] = useState(""); const [queryRevision, setQueryRevision] = useState(0); const [lecturers, setLecturers] = useState<AdminUser[]>([]);
  const [team,setTeam]=useState<string[]>(module.lecturer_ids ?? []);
  const [names,setNames]=useState<Record<string,string>>(()=>Object.fromEntries((module.lecturer_ids??[]).map((id,i)=>[id,module.lecturer_label?.split(", ")[i]??id])));
  function toggle(id:string,name:string){
    setNames(old=>({...old,[id]:name}));
    setTeam(old=>old.includes(id)?old.filter(key=>key!==id):[...old,id]);
  } const [loading, setLoading] = useState(true); const [review, setReview] = useState(false); const [saving, setSaving] = useState(false); const s = makeStyles(palette);
  useEffect(() => { let active = true;
    void listUsers({ search: query, role: "LECTURER", status: "true" }, 1).then((result) => { if (active) setLecturers(result.results); })
      .catch((caught: unknown) => { if (active) onError(issue(caught)); }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [query, queryRevision, onError]);
  const selected=team.length>0;
  async function save() { if (!selected || saving) return; setSaving(true); onError("");
    try { const response = await authenticatedFetch(`/academic-periods/${period.id}/module-assignments/`, { method: "POST", body: JSON.stringify({ module_id: module.module_id, program_code:module.program_code, section:module.section, lecturer_ids:team }) }); onSaved(await readJson<ModuleAssignmentReceipt>(response, "lecturer_id")); }
    catch (caught) { onError(issue(caught)); } finally { setSaving(false); }
  }
  return <Modal visible transparent animationType="slide" onRequestClose={onClose}><View style={s.scrim}><ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ flexGrow: 1, justifyContent: "flex-end" }}><View style={s.modal}>
    <View style={s.modalHeading}><Text style={s.sectionTitle}>{review ? "Review assignment" : "Choose lecturer"}</Text><Pressable onPress={onClose}><Icon name="close" color={palette.muted} /></Pressable></View>
    <Text style={s.muted}>{module.code} · {module.program_code} {module.section} · {module.title} · {year.name} · Term {period.term}</Text>
    {!!error && <Text accessibilityRole="alert" style={s.error}>{error}</Text>}
    {!review ? <>
      <Text style={s.label}>Lecturer username or email</Text><TextInput style={s.input} value={queryDraft} maxLength={254} onChangeText={setQueryDraft} placeholder="Search active lecturers" />
      <Pressable style={s.outlineButton} onPress={() => { setLoading(true); setLecturers([]);  onError(""); setQuery(queryDraft.trim()); setQueryRevision((n) => n + 1); }}><Icon name="search" color={palette.action} /><Text style={s.actionText}>Find lecturers</Text></Pressable>
      {loading ? <Text style={s.muted}>Loading lecturers…</Text> : lecturers.map(row=><Pressable key={row.id} accessibilityRole="checkbox" accessibilityState={{checked:team.includes(row.id)}} style={s.outlineButton} onPress={()=>toggle(row.id,row.name ? row.name + " (" + row.username + ")" : row.username)}><Text style={s.body}>{team.includes(row.id)?"✓ ":""}{row.name || row.username} · {row.username}</Text></Pressable>)}
      <Text style={s.label}>{team.map(id=>names[id]).join(", ")}</Text>
      <View style={s.actions}><Pressable disabled={!selected} style={[s.primaryButton, !selected && s.disabled]} onPress={() => setReview(true)}><Text style={s.primaryText}>Review assignment</Text></Pressable><Pressable style={s.outlineButton} onPress={onClose}><Text style={s.actionText}>Cancel</Text></Pressable></View>
    </> : <>
      <View style={s.reviewLine}><Text style={s.label}>Academic term</Text><Text style={s.body}>{year.name} · Term {period.term}</Text></View><View style={s.reviewLine}><Text style={s.label}>Module</Text><Text style={s.body}>{module.code} · {module.program_code} {module.section} · {module.title}</Text></View>
      <View style={s.reviewLine}><Text style={s.label}>Current lecturer</Text><Text style={s.body}>{module.lecturer_label ?? "Unassigned"}</Text></View><View style={s.reviewLine}><Text style={s.label}>New lecturer</Text><Text style={s.body}>{team.map(id=>names[id]).join(", ")}</Text></View>
      <Text style={s.muted}>This assignment applies to this term only.</Text>
      <View style={s.actions}><Pressable disabled={saving} style={s.outlineButton} onPress={() => { onError(""); setReview(false); }}><Text style={s.actionText}>Back</Text></Pressable><Pressable disabled={saving} style={s.primaryButton} onPress={() => void save()}><Text style={s.primaryText}>{saving ? "Saving…" : "Save assignment"}</Text></Pressable></View>
    </>}
  </View></ScrollView></View></Modal>;
}

function makeStyles(p: ReturnType<typeof useAppTheme>["palette"]) { return StyleSheet.create({ page: { flex: 1, backgroundColor: p.background }, content: { gap: spacing.md, paddingBottom: spacing.xl }, heading: { flexDirection: "row", gap: spacing.sm, alignItems: "center" }, headingIcon: { width: 44, height: 44, borderRadius: 14, alignItems: "center", justifyContent: "center", backgroundColor: p.brandTint }, title: { color: p.text, fontSize: 22, fontWeight: "800" }, sectionTitle: { color: p.text, fontSize: 18, fontWeight: "700", flex: 1 }, muted: { color: p.muted, fontSize: 14, lineHeight: 20 }, label: { color: p.text, fontSize: 14, fontWeight: "600" }, input: { minHeight: 46, borderWidth: 1, borderColor: p.border, borderRadius: 10, paddingHorizontal: spacing.md, color: p.text, backgroundColor: p.background }, picker: { color: p.text, backgroundColor: p.background, width: "100%", minHeight: 46, height: 46, borderWidth: 1, borderColor: p.border, borderRadius: 10, paddingHorizontal: spacing.md }, card: { padding: spacing.md, gap: spacing.sm, borderRadius: 16, borderWidth: 1, borderColor: p.border, backgroundColor: p.surface }, moduleCard: { padding: spacing.md, gap: spacing.md, borderRadius: 16, borderWidth: 1, borderColor: p.border, backgroundColor: p.surface }, moduleTitle: { flexDirection: "row", alignItems: "center", gap: spacing.sm }, moduleIcon: { width: 38, height: 38, alignItems: "center", justifyContent: "center", borderRadius: 12, backgroundColor: p.brandTint }, moduleCode: { color: p.text, fontWeight: "800", fontSize: 16 }, moduleFoot: { flexDirection: "row", gap: spacing.sm, alignItems: "center", paddingTop: spacing.sm, borderTopWidth: StyleSheet.hairlineWidth, borderTopColor: p.border }, assignment: { color: p.success, fontWeight: "700", marginTop: spacing.xs }, actions: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: spacing.sm }, primaryButton: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: 10, backgroundColor: p.action, flexDirection: "row", alignItems: "center", justifyContent: "center", gap: spacing.xs }, primaryText: { color: p.onAction, fontWeight: "700" }, outlineButton: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: 10, borderWidth: 1, borderColor: p.border, backgroundColor: p.surface, flexDirection: "row", alignItems: "center", justifyContent: "center", gap: spacing.xs }, actionText: { color: p.text, fontWeight: "600" }, paging: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" }, disabled: { opacity: .45 }, error: { color: p.error, padding: spacing.sm }, success: { color: p.success }, scrim: { flex: 1, justifyContent: "flex-end", backgroundColor: "#0008" }, modal: { gap: spacing.sm, padding: spacing.lg, backgroundColor: p.surface, borderTopLeftRadius: 22, borderTopRightRadius: 22 }, modalHeading: { flexDirection: "row", alignItems: "center", gap: spacing.sm }, body: { color: p.text, flexShrink: 1 }, reviewLine: { gap: spacing.xs, paddingVertical: spacing.sm, borderBottomWidth: StyleSheet.hairlineWidth, borderBottomColor: p.border } }); }
