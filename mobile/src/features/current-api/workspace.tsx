import { useCallback, useEffect, useMemo, useState } from "react";
import { ActivityIndicator, Modal, Pressable, ScrollView, Text, TextInput, View, useWindowDimensions } from "react-native";
import { Picker } from "@react-native-picker/picker";
import * as DocumentPicker from "expo-document-picker";
import { File, Paths } from "expo-file-system";
import * as Sharing from "expo-sharing";
import { Link } from "expo-router";

import { apiData, apiRequest, idempotencyKey } from "./client";
import type { Page, Role } from "./types";
import { useCurrentAuth } from "./auth";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { DatePickerField } from "@/shared/components/date-picker-field";

type Row = Record<string, unknown>;
function paginatedPath(path: string, page: number): string {
  const separator = path.includes("?") ? "&" : "?";
  return `${path}${separator}page=${page}&page_size=100`;
}

async function fetchCatalogRows(path: string): Promise<Row[]> {
  const first = await apiData<Page<Row>>(paginatedPath(path, 1));
  const rows = [...first.results];
  const pageCount = Math.ceil(first.page.total / 100);
  for (let page = 2; page <= pageCount; page += 1) {
    const next = await apiData<Page<Row>>(paginatedPath(path, page));
    rows.push(...next.results);
  }
  return rows;
}
type Resource = { title: string; path: string; keys: string[]; writable?: boolean; fields?: string[] };
const catalog: Resource[] = [
  { title: "Academic years", path: "/academic-years", keys: ["label", "start_date", "end_date", "state"], writable: true, fields: ["label", "start_date", "end_date", "state"] },
  { title: "Terms", path: "/terms", keys: ["academic_year_id", "term_number", "start_date", "end_date", "state"], writable: true, fields: ["academic_year_id", "term_number", "start_date", "end_date", "state"] },
  { title: "Programs", path: "/programs", keys: ["code", "name", "is_active"], writable: true, fields: ["code", "name", "is_active"] },
  { title: "Program semesters", path: "/program-semesters", keys: ["program_id", "semester_number", "is_active"], writable: true, fields: ["program_id", "semester_number", "is_active"] },
  { title: "Term curriculum setup", path: "/curriculum-modules", keys: ["module_id", "program_semester_id", "is_active"], writable: true, fields: ["module_id", "program_semester_id", "is_active"] },
];
const headings: Record<string, string> = { overview: "Overview", accounts: "Accounts", students: "Students", lecturers: "Lecturers", academic: "Academic setup", modules: "Modules", placements: "Term placements", teaching: "Teaching", imports: "Term imports", audit: "Audit trail", profile: "My account" };

export function WorkspacePage({ role, section }: { role: Role; section: string }) {
  const { palette } = useAppTheme();
  const { width } = useWindowDimensions();
  const wide = width >= 760;
  const auth = useCurrentAuth();
  const [rows, setRows] = useState<Row[]>([]);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [selected, setSelected] = useState<Resource>(catalog[0]!);
  const [termId, setTermId] = useState("");
  const [form, setForm] = useState<Record<string, string>>({});
  const [password, setPassword] = useState("");
  const [accountRole, setAccountRole] = useState("student");
  const [offering, setOffering] = useState<Row | null>(null);
  const [offeringDetails, setOfferingDetails] = useState<Row[]>([]);
  const [lecturerId, setLecturerId] = useState("");
  const [terms, setTerms] = useState<Row[]>([]);
  const [importBatch, setImportBatch] = useState<Row | null>(null);
  const [moduleImportBatch, setModuleImportBatch] = useState<Row | null>(null);
  const [moduleImportFilename, setModuleImportFilename] = useState("");
  const [addModuleOpen, setAddModuleOpen] = useState(false);
  const [editingModule, setEditingModule] = useState<Row | null>(null);
  const [moduleSearch, setModuleSearch] = useState("");
  const [moduleSemesterFilter, setModuleSemesterFilter] = useState("");
  const [moduleStatusFilter, setModuleStatusFilter] = useState("");
  const [accountReason, setAccountReason] = useState("");
  const [peopleModalOpen, setPeopleModalOpen] = useState(false);
  const [peopleSearch, setPeopleSearch] = useState("");
  const [peopleStatus, setPeopleStatus] = useState("");
  const [peopleImportBatch, setPeopleImportBatch] = useState<Row | null>(null);
  const [peopleImportFiles, setPeopleImportFiles] = useState<string[]>([]);

  // Only term-scoped lists should reload when the term picker changes.
  const loadTermId = section === "placements" || section === "imports" ? termId : "";
  const load = useCallback(async () => {
    setBusy(true); setError(""); setMessage("");
    try {
      let path = "";
      if (section === "accounts") path = "/users?page=1&page_size=50";
      else if (section === "students") { setRows(await fetchCatalogRows("/users?role=student")); return; }
      else if (section === "lecturers") { setRows(await fetchCatalogRows("/users?role=lecturer")); return; }
      else if (section === "academic" && selected.path === "/curriculum-modules") {
        setRows([]);
        return;
      }
      else if (section === "academic" && selected.path === "/program-semesters") {
        setRows(await fetchCatalogRows(selected.path));
        return;
      }
      else if (section === "academic") path = `${selected.path}?page=1&page_size=50`;
      else if (section === "modules") path = "/modules?page=1&page_size=100";
      else if (section === "placements") {
        if (!loadTermId) { setRows([]); return; }
        path = `/term-placements?term_id=${encodeURIComponent(loadTermId)}&page=1&page_size=50`;
      } else if (section === "teaching") path = role === "lecturer" ? "/me/offerings?page=1&page_size=50" : "/module-offerings?page=1&page_size=50";
      else if (section === "audit") path = "/audit-events?page=1&page_size=50";
      else if (section === "profile") path = "/me";
      else if (section === "overview") {
        // The authenticated account is already loaded by CurrentAuthProvider.
        const countPath = role === "lecturer" ? "/me/offerings?page=1&page_size=1" : "/terms?page=1&page_size=1";
        const page = await apiData<Page<Row>>(countPath);
        setRows([{ workspace: role.replaceAll("_", " "), account: auth.user?.display_name, email: auth.user?.email, [role === "lecturer" ? "assigned_offerings" : "current_terms"]: page.page.total }]);
        return;
      } else if (section === "imports") {
        if (!loadTermId) { setRows([]); return; }
        path = `/terms/${encodeURIComponent(loadTermId)}/import-history?page=1&page_size=50`;
      }
      if (!path) { setRows([]); return; }
      const data = await apiData<unknown>(path);
      if (section === "profile") setRows([data as Row]);
      else if (Array.isArray(data)) setRows(data as Row[]);
      else if (data && typeof data === "object" && "results" in data) setRows((data as Page<Row>).results);
      else setRows([data as Row]);
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Could not load this view."); }
    finally { setBusy(false); }
  }, [section, selected, loadTermId, role, auth.user]);

  useEffect(() => { void Promise.resolve().then(load); }, [load]);
  useEffect(() => {
    if (section !== "placements" && section !== "imports" && section !== "academic" && section !== "students") return;
    void apiData<Page<Row>>("/terms?page=1&page_size=100").then((page) => {
      setTerms(page.results);
      if (page.results[0]?.id) setTermId((current) => current || String(page.results[0]!.id));
    }).catch((caught) => setError(caught instanceof Error ? caught.message : "Could not load terms."));
  }, [section, selected.path]);
  const writable = role === "administrator" && (section === "accounts" || section === "students" || section === "lecturers" || section === "academic" || section === "modules" || section === "placements" || section === "teaching");
  const title = headings[section] ?? "Workspace";
  const moduleRows = useMemo(() => [...rows].sort((left, right) => {
    const semesterOrder = Number(left.semester_number ?? 0) - Number(right.semester_number ?? 0);
    return semesterOrder || String(left.code ?? "").localeCompare(String(right.code ?? ""), undefined, { numeric: true, sensitivity: "base" });
  }), [rows]);
  const termSetupCounts = (importBatch?.proposed_counts ?? {}) as Row;
  const visibleModuleRows = useMemo(() => {
    const query = moduleSearch.trim().toLocaleLowerCase();
    return moduleRows.filter((row) => {
      const matchesSearch = !query || `${String(row.code ?? "")} ${String(row.name ?? "")}`.toLocaleLowerCase().includes(query);
      const matchesSemester = !moduleSemesterFilter || String(row.semester_number) === moduleSemesterFilter;
      const matchesStatus = !moduleStatusFilter || (moduleStatusFilter === "active" ? Boolean(row.is_active) : !row.is_active);
      return matchesSearch && matchesSemester && matchesStatus;
    });
  }, [moduleRows, moduleSearch, moduleSemesterFilter, moduleStatusFilter]);
  const moduleSemesters = useMemo(() => [...new Set(rows.map((row) => Number(row.semester_number)).filter((value) => Number.isFinite(value) && value > 0))].sort((a, b) => a - b), [rows]);

  const styles = useMemo(() => ({
    card: { backgroundColor: palette.surface, borderColor: palette.border, borderWidth: 1, borderRadius: 13, padding: 16, gap: 12 } as const,
    input: { minHeight: 44, borderColor: palette.border, borderWidth: 1, borderRadius: 8, paddingHorizontal: 11, color: palette.text, backgroundColor: palette.background } as const,
    text: { color: palette.text } as const,
    muted: { color: palette.muted, fontSize: 12 } as const,
    button: { minHeight: 42, paddingHorizontal: 14, justifyContent: "center" as const, alignItems: "center" as const, backgroundColor: palette.action, borderRadius: 8 },
  }), [palette]);

  async function create() {
    setBusy(true); setError(""); setMessage("");
    try {
      let path = ""; let body: Record<string, unknown> = {};
      if (section === "accounts" || section === "students" || section === "lecturers") {
        path = "/users";
        body = { email: form.email?.trim(), login_id: form.email?.trim(), display_name: form.display_name?.trim(), password, role: section === "students" ? "student" : section === "lecturers" ? "lecturer" : accountRole };
      } else if (section === "academic") {
        path = selected.path;
        body = Object.fromEntries(Object.entries(form).filter(([, value]) => value.trim()).map(([key, value]) => [key, key === "term_number" || key === "semester_number" ? Number(value) : key === "is_active" ? value.toLowerCase() === "true" : value]));
      } else if (section === "modules") {
        path = "/modules";
        body = { code: form.code?.trim(), name: form.name?.trim(), semester_number: Number(form.semester_number) };
      } else if (section === "placements") {
        path = "/term-placements";
        body = { ...form, term_id: termId, semester_number: Number(form.semester_number) };
      } else return;
      const response = await apiRequest(path, { method: "POST", body: JSON.stringify(body), headers: { "Idempotency-Key": idempotencyKey("mobile-create") } });
      if (!response.ok) { const result = await response.json().catch(() => ({})); const detail = result?.error?.code === "email_not_unique" && (section === "students" || section === "lecturers") ? "An account already uses this email. The term workbook import can add the other role to that account." : result?.error?.detail; throw new Error(detail ?? `Create failed (${response.status}).`); }
      const savedMessage = section === "students" ? "Student account created." : section === "lecturers" ? "Lecturer account created." : "Saved successfully.";
      setForm({}); setPassword(""); setPeopleModalOpen(false); await load(); setMessage(savedMessage);
      if (section === "modules") setAddModuleOpen(false);
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Could not save this record."); }
    finally { setBusy(false); }
  }

  function openModuleEditor(module: Row) {
    setEditingModule(module);
    setForm({ code: String(module.code ?? ""), name: String(module.name ?? ""), semester_number: String(module.semester_number ?? ""), is_active: module.is_active ? "true" : "false" });
    setError(""); setAddModuleOpen(true);
  }

  async function saveModule() {
    if (!editingModule) { await create(); return; }
    setBusy(true); setError(""); setMessage("");
    try {
      const response = await apiRequest(`/modules/${encodeURIComponent(String(editingModule.id))}`, {
        method: "PATCH",
        body: JSON.stringify({ code: form.code?.trim(), name: form.name?.trim(), semester_number: Number(form.semester_number), is_active: form.is_active === "true" }),
        headers: { "If-Match": `"${String(editingModule.revision)}"`, "Idempotency-Key": idempotencyKey("module-edit") },
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(result?.error?.detail ?? `Update failed (${response.status}).`);
      setAddModuleOpen(false); setEditingModule(null); setForm({});
      await load();
      setMessage("Module updated.");
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Could not update the module."); }
    finally { setBusy(false); }
  }

  async function previewImport() {
    setError(""); setMessage("");
    try {
      const picked = await DocumentPicker.getDocumentAsync({ type: ["application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "application/vnd.ms-excel"], copyToCacheDirectory: true });
      if (picked.canceled) return;
      const asset = picked.assets[0]!;
      const data = new FormData();
      data.append("term_id", termId);
      if (asset.file) data.append("file", asset.file);
      else data.append("file", { uri: asset.uri, name: asset.name, type: asset.mimeType ?? "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" } as unknown as Blob);
      const response = await apiRequest("/academic-imports/previews", { method: "POST", body: data, headers: { "Idempotency-Key": idempotencyKey("mobile-import") } });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(result?.error?.detail ?? `Preview failed (${response.status}).`);
      const preview = result.data as Row;
      setImportBatch(preview);
      if (section === "imports") await load();
      setMessage(`Preview ${String(preview.id)} ready. ${Array.isArray(preview.errors) ? preview.errors.length : 0} errors, ${Array.isArray(preview.warnings) ? preview.warnings.length : 0} warnings. Review the preview before confirming.`);
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Could not preview the workbook."); }
  }

  async function downloadTemplate() {
    const term = terms.find((item) => String(item.id) === termId);
    if (!term?.academic_year_id || !term.term_number) { setError("Select a configured term first."); return; }
    setError(""); setMessage("");
    try {
      const query = new URLSearchParams({ academic_year_id: String(term.academic_year_id), term_number: String(term.term_number) });
      const response = await apiRequest(`/academic-imports/template?${query.toString()}`);
      if (!response.ok) {
        const result = await response.json().catch(() => ({}));
        throw new Error(result?.error?.detail ?? `Template download failed (${response.status}).`);
      }
      const blob = await response.blob();
      const filename = `assess-matrix-term-${String(term.term_number)}-template.xlsx`;
      if (typeof document !== "undefined") {
        const url = URL.createObjectURL(blob);
        const anchor = document.createElement("a");
        anchor.href = url; anchor.download = filename; anchor.click();
        URL.revokeObjectURL(url);
      } else {
        const file = new File(Paths.cache, filename);
        await file.write(await blob.arrayBuffer());
        if (!(await Sharing.isAvailableAsync())) throw new Error("File sharing is unavailable on this device.");
        await Sharing.shareAsync(file.uri, { mimeType: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", dialogTitle: "Save term setup template" });
      }
      setMessage("Template downloaded. Complete its Instructions, Placements, and ModuleAssignments sheets, then select it here to preview.");
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Could not download the template."); }
  }

  async function openOffering(item: Row) {
    setOffering(item); setOfferingDetails([]); setError("");
    try {
      const id = encodeURIComponent(String(item.id));
      const [roster, assignments] = await Promise.all([
        apiData<Page<Row>>(`/module-offerings/${id}/roster?page=1&page_size=100`),
        apiData<Page<Row>>(`/module-offerings/${id}/assignments?page=1&page_size=100`),
      ]);
      setOfferingDetails([
        ...assignments.results.map((entry) => ({ ...entry, _kind: "Teaching assignment" })),
        ...roster.results.map((entry) => ({ ...entry, _kind: "Roster student" })),
      ]);
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Could not load offering details."); }
  }

  async function assignLecturer() {
    if (!offering || !lecturerId.trim()) return;
    setError(""); setMessage("");
    try {
      const response = await apiRequest(`/module-offerings/${encodeURIComponent(String(offering.id))}/assignments`, {
        method: "POST", body: JSON.stringify({ lecturer_id: lecturerId.trim(), responsibility_code: "responsible" }),
        headers: { "Idempotency-Key": idempotencyKey("mobile-assignment") },
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(result?.error?.detail ?? `Assignment failed (${response.status}).`);
      setMessage("Lecturer assigned."); setLecturerId(""); await openOffering(offering);
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Could not assign lecturer."); }
  }

  async function confirmImport(batch: Row) {
    setError(""); setMessage("");
    try {
      const response = await apiRequest(`/academic-imports/${encodeURIComponent(String(batch.id))}/confirm`, {
        method: "POST", body: JSON.stringify({ preview_digest: batch.preview_digest, base_revision: batch.base_revision }),
        headers: { "If-Match": `"${String(batch.base_revision)}"`, "Idempotency-Key": idempotencyKey("mobile-import-confirm") },
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(result?.error?.detail ?? `Confirmation failed (${response.status}).`);
      setImportBatch(null); await load(); setMessage("Import confirmed. The term setup has been updated.");
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Could not confirm the import."); }
  }

  async function previewModuleImport() {
    setBusy(true); setError(""); setMessage("");
    try {
      const picked = await DocumentPicker.getDocumentAsync({ type: ["application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"], copyToCacheDirectory: true });
      if (picked.canceled) return;
      const asset = picked.assets[0]!;
      setModuleImportFilename(asset.name);
      const data = new FormData();
      if (asset.file) data.append("file", asset.file);
      else data.append("file", { uri: asset.uri, name: asset.name, type: asset.mimeType ?? "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" } as unknown as Blob);
      const response = await apiRequest("/module-import-previews", { method: "POST", body: data, headers: { "Idempotency-Key": idempotencyKey("module-import-preview") } });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(result?.error?.detail ?? `Preview failed (${response.status}).`);
      setModuleImportBatch(result.data as Row);
      setMessage("Module workbook preview is ready. Review its errors and counts before confirming.");
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Could not preview the module workbook."); }
    finally { setBusy(false); }
  }

  async function confirmModuleImport(batch: Row) {
    setError(""); setMessage("");
    try {
      const response = await apiRequest(`/module-import-previews/${encodeURIComponent(String(batch.id))}/confirm`, {
        method: "POST", body: JSON.stringify({ preview_digest: batch.preview_digest }),
        headers: { "Idempotency-Key": idempotencyKey("module-import-confirm") },
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(result?.error?.detail ?? `Confirmation failed (${response.status}).`);
      setModuleImportBatch(null); await load();
      const counts = result.data?.result_counts ?? {};
      setMessage(`Module import confirmed: ${counts.modules_created ?? 0} created, ${counts.modules_updated ?? 0} updated, ${counts.modules_unchanged ?? 0} unchanged.`);
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Could not confirm the module import."); }
  }

  async function previewPeopleImport() {
    const kind = section === "students" ? "student_roll_call" : "lecturer_timetable";
    if (kind === "student_roll_call" && !termId) { setError("Select a term before importing student roll calls."); return; }
    setBusy(true); setError(""); setMessage(""); setPeopleImportBatch(null);
    try {
      const picked = await DocumentPicker.getDocumentAsync({
        type: kind === "student_roll_call"
          ? ["application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"]
          : ["application/vnd.ms-excel", "application/vnd.ms-excel.sheet.macroEnabled.12"],
        multiple: kind === "student_roll_call",
        copyToCacheDirectory: true,
      });
      if (picked.canceled) return;
      const assets = picked.assets;
      if (!assets.length) return;
      setPeopleImportFiles(assets.map((asset) => asset.name));
      const data = new FormData();
      data.append("kind", kind);
      if (kind === "student_roll_call") data.append("term_id", termId);
      for (const asset of assets) {
        const fallbackType = kind === "student_roll_call"
          ? "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
          : "application/vnd.ms-excel";
        if (asset.file) data.append("files", asset.file);
        else data.append("files", { uri: asset.uri, name: asset.name, type: asset.mimeType ?? fallbackType } as unknown as Blob);
      }
      const response = await apiRequest("/people-import-previews", {
        method: "POST", body: data,
        headers: { "Idempotency-Key": idempotencyKey("people-import-preview") },
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(result?.error?.detail ?? `Preview failed (${response.status}).`);
      setPeopleImportBatch(result.data as Row);
      setMessage("Workbook preview is ready. Review the rows, warnings, and counts before confirming.");
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Could not preview the people workbook."); }
    finally { setBusy(false); }
  }

  async function confirmPeopleImport(batch: Row) {
    setError(""); setMessage("");
    try {
      const response = await apiRequest(`/people-import-previews/${encodeURIComponent(String(batch.id))}/confirm`, {
        method: "POST", body: JSON.stringify({ preview_digest: batch.preview_digest }),
        headers: { "Idempotency-Key": idempotencyKey("people-import-confirm") },
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(result?.error?.detail ?? `Confirmation failed (${response.status}).`);
      setPeopleImportBatch(null);
      await load();
      const counts = result.data?.result_counts ?? {};
      const peopleLabel = section === "students" ? "students" : "lecturers";
      setMessage(`Imported ${peopleLabel}: ${counts.accounts_created ?? 0} new accounts, ${counts.student_profiles_created ?? 0} student profiles, ${counts.lecturer_profiles_created ?? 0} lecturer profiles, ${counts.placements_created ?? 0} placements created, ${counts.placements_updated ?? 0} updated.`);
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Could not confirm the people import."); }
  }

  async function toggleAccount(account: Row) {
    const nextActive = !account.is_active;
    if (!accountReason.trim()) { setError("Enter a reason before changing account status."); return; }
    setError(""); setMessage("");
    try {
      const response = await apiRequest(`/users/${encodeURIComponent(String(account.id))}/${nextActive ? "activate" : "deactivate"}`, {
        method: "POST", body: JSON.stringify({ reason: accountReason.trim() }),
        headers: { "If-Match": `"${String(account.revision)}"`, "Idempotency-Key": idempotencyKey("mobile-account-status") },
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(result?.error?.detail ?? `Status change failed (${response.status}).`);
      await load(); setMessage(`Account ${nextActive ? "activated" : "deactivated"}.`);
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Could not change account status."); }
  }

  return <View style={{ gap: 18, width: "100%", maxWidth: section === "modules" ? 1240 : undefined, alignSelf: "center" }}>
    <View style={{ flexDirection: "row", alignItems: "flex-start", gap: 12, flexWrap: "wrap" }}>
      <View style={{ flex: 1, minWidth: 200 }}><Text style={{ color: palette.text, fontSize: 26, fontWeight: "800" }}>{title}</Text><Text style={styles.muted}>Connected to the current Assess-Matrix API</Text></View>
      {(section === "students" || section === "lecturers") && writable && <Pressable onPress={() => { setForm({}); setPassword(""); setError(""); setMessage(""); setPeopleModalOpen(true); }} style={{ ...styles.button, minWidth: 140 }}><Text style={{ color: "white", fontWeight: "800" }}>{section === "students" ? "Add student" : "Add lecturer"}</Text></Pressable>}
      {section === "modules" && role === "administrator" && <Pressable onPress={() => { setEditingModule(null); setForm({}); setAddModuleOpen(true); }} style={{ ...styles.button, minWidth: 120, backgroundColor: palette.action }}><Text style={{ color: "white", fontWeight: "800" }}>Add module</Text></Pressable>}
      <Pressable onPress={() => void load()} style={{ ...styles.button, minWidth: 96, backgroundColor: palette.brand }}><Text style={{ color: "white", fontWeight: "700" }}>Refresh</Text></Pressable>
    </View>
    {section === "academic" && <View style={{ flexDirection: "row", gap: 8, flexWrap: "wrap" }}>{catalog.map((item) => <Pressable key={item.path} onPress={() => setSelected(item)} style={{ borderRadius: 20, paddingHorizontal: 12, paddingVertical: 8, backgroundColor: item.path === selected.path ? palette.brand : palette.surface, borderWidth: 1, borderColor: palette.border }}><Text style={{ color: item.path === selected.path ? "white" : palette.text, fontSize: 12, fontWeight: "600" }}>{item.title}</Text></Pressable>)}</View>}
    {(section === "placements" || section === "imports") && <View style={styles.card}><Text style={{ ...styles.text, fontWeight: "700" }}>Term</Text><View style={{ borderWidth: 1, borderColor: palette.border, borderRadius: 8, overflow: "hidden" }}><Picker selectedValue={termId} onValueChange={(value) => setTermId(String(value))} style={{ color: palette.text, backgroundColor: palette.background }}><Picker.Item label="Select a term" value="" />{terms.map((item) => <Picker.Item key={String(item.id)} label={`${String(item.academic_year_label ?? item.academic_year_id ?? "Academic year")} · Term ${String(item.term_number ?? "")}`} value={String(item.id)} />)}</Picker></View>{section === "imports" && role !== "lecturer" && <><Pressable disabled={!termId} onPress={() => void downloadTemplate()} style={{ ...styles.button, backgroundColor: palette.brand, opacity: termId ? 1 : 0.5 }}><Text style={{ color: "white", fontWeight: "700" }}>Download Excel template</Text></Pressable><Pressable disabled={!termId} onPress={() => void previewImport()} style={{ ...styles.button, opacity: termId ? 1 : 0.5 }}><Text style={{ color: "white", fontWeight: "700" }}>Select workbook and preview</Text></Pressable></>}</View>}
    {section === "academic" && selected.path === "/terms" && role !== "lecturer" && <View style={styles.card}><Text style={{ ...styles.text, fontSize: 17, fontWeight: "700" }}>Term setup by Excel</Text><Text style={styles.muted}>Copy the selected term from the UCSH T1/T2 sheets using the mapping notes in the downloaded template. Use student and lecturer email addresses; source IDs are not used.</Text><Text style={{ ...styles.text, fontWeight: "700" }}>Template term</Text><View style={{ borderWidth: 1, borderColor: palette.border, borderRadius: 8, overflow: "hidden" }}><Picker selectedValue={termId} onValueChange={(value) => setTermId(String(value))} style={{ color: palette.text, backgroundColor: palette.background }}><Picker.Item label="Select a term" value="" />{terms.map((item) => <Picker.Item key={String(item.id)} label={`${String(item.academic_year_label ?? item.academic_year_id ?? "Academic year")} · Term ${String(item.term_number ?? "")}`} value={String(item.id)} />)}</Picker></View><View style={{ flexDirection: "row", gap: 8, flexWrap: "wrap" }}><Pressable disabled={!termId} onPress={() => void downloadTemplate()} style={{ ...styles.button, backgroundColor: palette.brand, opacity: termId ? 1 : 0.5 }}><Text style={{ color: "white", fontWeight: "700" }}>Download Excel template</Text></Pressable><Pressable disabled={!termId} onPress={() => void previewImport()} style={{ ...styles.button, opacity: termId ? 1 : 0.5 }}><Text style={{ color: "white", fontWeight: "700" }}>Select workbook and preview</Text></Pressable></View>{importBatch && <View style={{ borderTopWidth: 1, borderColor: palette.border, paddingTop: 12, gap: 8 }}><Text style={{ ...styles.text, fontWeight: "700" }}>Preview {String(importBatch.id)}</Text><Text style={styles.muted}>{Array.isArray(importBatch.errors) ? importBatch.errors.length : 0} errors · {Array.isArray(importBatch.warnings) ? importBatch.warnings.length : 0} warnings</Text><View style={{ flexDirection: "row", flexWrap: "wrap", gap: 7 }}>{[{ label: "Programs new", value: termSetupCounts.term_programs_created }, { label: "Programs already configured", value: termSetupCounts.term_programs_existing }, { label: "Semesters new", value: termSetupCounts.term_program_semesters_created }, { label: "Semesters already configured", value: termSetupCounts.term_program_semesters_existing }, { label: "Curriculum links new", value: termSetupCounts.term_curriculum_modules_created }, { label: "Curriculum links already configured", value: termSetupCounts.term_curriculum_modules_existing }].map((item) => <View key={item.label} style={{ flexGrow: 1, flexBasis: wide ? 150 : 115, padding: 10, borderRadius: 8, borderWidth: 1, borderColor: palette.border, backgroundColor: palette.background }}><Text style={styles.muted}>{item.label}</Text><Text style={{ ...styles.text, fontSize: 18, fontWeight: "800" }}>{String(item.value ?? 0)}</Text></View>)}</View>{Array.isArray(importBatch.errors) && importBatch.errors.slice(0, 8).map((item, index) => <Text key={index} style={{ color: palette.error, fontSize: 12 }}>Row {String(item.row)} · {String(item.message)}</Text>)}{Array.isArray(importBatch.warnings) && importBatch.warnings.slice(0, 8).map((item, index) => <Text key={`w-${index}`} style={{ ...styles.muted }}>Row {String(item.row)} · {String(item.message)}</Text>)}<Pressable disabled={Array.isArray(importBatch.errors) && importBatch.errors.length > 0} onPress={() => void confirmImport(importBatch)} style={{ ...styles.button, opacity: Array.isArray(importBatch.errors) && importBatch.errors.length > 0 ? 0.5 : 1 }}><Text style={{ color: "white", fontWeight: "700" }}>Confirm import</Text></Pressable></View>}</View>}
    {section === "accounts" && writable && <View style={styles.card}><Text style={{ ...styles.text, fontSize: 16, fontWeight: "700" }}>Create account</Text><TextInput style={styles.input} placeholder="Display name" placeholderTextColor={palette.muted} value={form.display_name ?? ""} onChangeText={(v) => setForm({ ...form, display_name: v })} /><TextInput style={styles.input} placeholder="Email address (login ID)" placeholderTextColor={palette.muted} autoCapitalize="none" keyboardType="email-address" value={form.email ?? ""} onChangeText={(v) => setForm({ ...form, email: v })} /><TextInput style={styles.input} placeholder="Initial password" placeholderTextColor={palette.muted} secureTextEntry value={password} onChangeText={setPassword} /><View style={{ flexDirection: "row", gap: 8, flexWrap: "wrap" }}>{["student", "lecturer", "student_affairs", "administrator"].map((value) => <Pressable key={value} onPress={() => setAccountRole(value)} style={{ padding: 8, borderRadius: 8, backgroundColor: accountRole === value ? palette.brand : palette.brandTint }}><Text style={{ color: accountRole === value ? "white" : palette.text, fontSize: 11 }}>{value.replaceAll("_", " ")}</Text></Pressable>)}</View><Pressable onPress={() => void create()} style={styles.button}><Text style={{ color: "white", fontWeight: "700" }}>Create account</Text></Pressable><Text style={{ ...styles.text, fontWeight: "700" }}>Reason for account status changes</Text><TextInput style={styles.input} placeholder="Enter a reason" placeholderTextColor={palette.muted} value={accountReason} onChangeText={setAccountReason} /></View>}
    {section === "students" && writable && <View style={styles.card}><SearchableSetupSelect label="Academic term" placeholder="Select a term" searchPlaceholder="Search academic year or term" value={termId} options={terms.map((item) => ({ value: String(item.id), label: `${String(item.academic_year_label ?? item.academic_year_id ?? "Academic year")} · Term ${String(item.term_number ?? "")}`, detail: String(item.state ?? ""), searchText: `${String(item.academic_year_id ?? "")} ${String(item.term_number ?? "")}` }))} wide={wide} palette={palette} onChange={setTermId} /></View>}
    {(section === "students" || section === "lecturers") && writable && <PeopleImportPanel kind={section === "students" ? "student_roll_call" : "lecturer_timetable"} batch={peopleImportBatch} filenames={peopleImportFiles} wide={wide} termSelected={Boolean(termId)} palette={palette} onPick={() => void previewPeopleImport()} onConfirm={() => peopleImportBatch && void confirmPeopleImport(peopleImportBatch)} />}
    {(section === "students" || section === "lecturers") && <PeopleDirectoryPanel rows={rows} kind={section === "students" ? "student" : "lecturer"} wide={wide} search={peopleSearch} setSearch={setPeopleSearch} status={peopleStatus} setStatus={setPeopleStatus} palette={palette} />}
    {(section === "students" || section === "lecturers") && writable && <Modal transparent visible={peopleModalOpen} animationType={wide ? "fade" : "slide"} onRequestClose={() => setPeopleModalOpen(false)}>
      <View style={{ flex: 1, justifyContent: wide ? "center" : "flex-end", alignItems: "center", padding: wide ? 24 : 0, backgroundColor: "#07182799" }}>
        <Pressable accessibilityRole="button" accessibilityLabel="Close profile dialog" onPress={() => setPeopleModalOpen(false)} style={{ position: "absolute", top: 0, right: 0, bottom: 0, left: 0 }} />
        <View style={{ width: "100%", maxWidth: 520, padding: wide ? 24 : 20, paddingBottom: wide ? 24 : 30, gap: 14, backgroundColor: palette.surface, borderColor: palette.border, borderWidth: 1, borderTopLeftRadius: 18, borderTopRightRadius: 18, borderBottomLeftRadius: wide ? 18 : 0, borderBottomRightRadius: wide ? 18 : 0 }}>
          <View style={{ flexDirection: "row", alignItems: "flex-start", justifyContent: "space-between", gap: 12 }}><View style={{ flex: 1, gap: 4 }}><Text style={{ color: palette.text, fontSize: 20, fontWeight: "800" }}>Add {section === "students" ? "student" : "lecturer"}</Text><Text style={{ color: palette.muted, fontSize: 12 }}>Email is the stable account identity and login ID. The university has no separate student or lecturer code.</Text></View><Pressable accessibilityRole="button" accessibilityLabel="Close dialog" onPress={() => setPeopleModalOpen(false)} style={{ minWidth: 40, minHeight: 40, alignItems: "center", justifyContent: "center", borderRadius: 9, backgroundColor: palette.background }}><Text style={{ color: palette.text, fontSize: 20 }}>×</Text></Pressable></View>
          <TextInput style={styles.input} placeholder="Full name" placeholderTextColor={palette.muted} value={form.display_name ?? ""} onChangeText={(value) => setForm({ ...form, display_name: value })} autoCapitalize="words" />
          <TextInput style={styles.input} placeholder="Email address (login ID)" placeholderTextColor={palette.muted} autoCapitalize="none" autoCorrect={false} keyboardType="email-address" value={form.email ?? ""} onChangeText={(value) => setForm({ ...form, email: value })} />
          <TextInput style={styles.input} placeholder="Initial password" placeholderTextColor={palette.muted} secureTextEntry value={password} onChangeText={setPassword} />
          {section === "students" && <Text style={styles.muted}>Roll number, program, semester, and section are term-specific and are managed under Term placements.</Text>}
          {error ? <Text accessibilityRole="alert" style={{ color: palette.error, fontSize: 12 }}>{error}</Text> : null}
          <View style={{ flexDirection: "row", justifyContent: "flex-end", gap: 9 }}><Pressable onPress={() => setPeopleModalOpen(false)} style={{ minHeight: 42, justifyContent: "center", paddingHorizontal: 14, borderRadius: 8, backgroundColor: palette.brandTint }}><Text style={{ color: palette.text, fontWeight: "700" }}>Cancel</Text></Pressable><Pressable disabled={busy || !form.display_name?.trim() || !form.email?.trim() || !password} onPress={() => void create()} style={{ minHeight: 42, justifyContent: "center", paddingHorizontal: 14, borderRadius: 8, backgroundColor: palette.action, opacity: busy || !form.display_name?.trim() || !form.email?.trim() || !password ? 0.55 : 1 }}><Text style={{ color: "white", fontWeight: "800" }}>{busy ? "Saving…" : "Create account"}</Text></Pressable></View>
        </View>
      </View>
    </Modal>}
    {section === "modules" && role === "administrator" && <ModuleImportPanel batch={moduleImportBatch} filename={moduleImportFilename} wide={wide} palette={palette} onPick={() => void previewModuleImport()} onConfirm={() => moduleImportBatch && void confirmModuleImport(moduleImportBatch)} />}
    {section === "modules" && role === "administrator" && <Modal transparent visible={addModuleOpen} animationType={wide ? "fade" : "slide"} onRequestClose={() => setAddModuleOpen(false)}>
      <View style={{ flex: 1, justifyContent: wide ? "center" : "flex-end", alignItems: "center", padding: wide ? 24 : 0, backgroundColor: "#07182799" }}>
        <Pressable accessibilityRole="button" accessibilityLabel="Close add module dialog" onPress={() => setAddModuleOpen(false)} style={{ position: "absolute", top: 0, right: 0, bottom: 0, left: 0 }} />
        <View style={{ width: "100%", maxWidth: 500, padding: wide ? 24 : 20, paddingBottom: wide ? 24 : 30, gap: 15, backgroundColor: palette.surface, borderColor: palette.border, borderWidth: 1, borderTopLeftRadius: 18, borderTopRightRadius: 18, borderBottomLeftRadius: wide ? 18 : 0, borderBottomRightRadius: wide ? 18 : 0 }}>
          <View style={{ flexDirection: "row", alignItems: "flex-start", justifyContent: "space-between", gap: 12 }}><View style={{ flex: 1, gap: 4 }}><Text style={{ color: palette.text, fontSize: 20, fontWeight: "800" }}>{editingModule ? "Edit module" : "Add module"}</Text><Text style={{ color: palette.muted, fontSize: 12 }}>{editingModule ? "Update the module details or availability." : "Create a single module in the global catalog."}</Text></View><Pressable accessibilityRole="button" accessibilityLabel="Close add module" onPress={() => setAddModuleOpen(false)} style={{ minWidth: 40, minHeight: 40, alignItems: "center", justifyContent: "center", borderRadius: 9, backgroundColor: palette.background }}><Text style={{ color: palette.text, fontSize: 20 }}>×</Text></Pressable></View>
          {["code", "name", "semester_number"].map((field) => <TextInput key={field} style={styles.input} placeholder={field.replaceAll("_", " ")} placeholderTextColor={palette.muted} value={form[field] ?? ""} onChangeText={(value) => setForm({ ...form, [field]: value })} autoCapitalize="none" keyboardType={field === "semester_number" ? "numeric" : "default"} />)}
          {editingModule && <View style={{ gap: 7 }}><Text style={{ color: palette.text, fontSize: 12, fontWeight: "700" }}>Status</Text><View accessibilityRole="radiogroup" style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}>{[{ label: "Active", value: "true" }, { label: "Inactive", value: "false" }].map((item) => { const selected = (form.is_active ?? "true") === item.value; return <Pressable key={item.value} accessibilityRole="radio" accessibilityState={{ selected }} onPress={() => setForm({ ...form, is_active: item.value })} style={{ minWidth: 112, minHeight: 42, paddingHorizontal: 14, flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 8, borderRadius: 9, borderWidth: 1, borderColor: selected ? palette.action : palette.border, backgroundColor: selected ? palette.brandTint : palette.background }}><View style={{ width: 9, height: 9, borderRadius: 5, backgroundColor: selected ? palette.action : palette.border }} /><Text style={{ color: selected ? palette.action : palette.text, fontSize: 12, fontWeight: selected ? "800" : "600" }}>{item.label}</Text></Pressable>; })}</View></View>}
          <View style={{ flexDirection: "row", justifyContent: "flex-end", gap: 9, flexWrap: "wrap" }}><Pressable onPress={() => { setAddModuleOpen(false); setEditingModule(null); }} style={{ ...styles.button, backgroundColor: palette.brandTint }}><Text style={{ color: palette.text, fontWeight: "700" }}>Cancel</Text></Pressable><Pressable disabled={busy} onPress={() => void saveModule()} style={{ ...styles.button, minWidth: 130, opacity: busy ? 0.6 : 1 }}><Text style={{ color: "white", fontWeight: "800" }}>{busy ? "Saving…" : editingModule ? "Save changes" : "Save module"}</Text></Pressable></View>
        </View>
      </View>
    </Modal>}
    {section === "modules" && <ModuleCatalogPanel rows={visibleModuleRows} total={rows.length} search={moduleSearch} setSearch={setModuleSearch} semesterFilter={moduleSemesterFilter} setSemesterFilter={setModuleSemesterFilter} statusFilter={moduleStatusFilter} setStatusFilter={setModuleStatusFilter} semesters={moduleSemesters} wide={wide} palette={palette} onEdit={openModuleEditor} />}
    {section === "academic" && selected.path === "/academic-years" && <AcademicYearsPanel rows={rows} wide={wide} canEdit={role === "administrator"} palette={palette} onSaved={() => void load()} />}
    {section === "academic" && selected.path === "/terms" && <TermsPanel rows={rows} wide={wide} canEdit={role === "administrator"} palette={palette} onSaved={() => void load()} />}
    {section === "academic" && selected.path === "/programs" && <ProgramUsagePanel rows={rows} wide={wide} canEdit={role === "administrator"} palette={palette} onSaved={() => void load()} />}
    {section === "academic" && selected.path === "/program-semesters" && <ProgramSemestersPanel rows={rows} wide={wide} canEdit={role === "administrator"} palette={palette} onSaved={() => void load()} />}
    {section === "academic" && selected.path === "/curriculum-modules" && <CurriculumModulesPanel termId={termId} setTermId={setTermId} terms={terms} wide={wide} canEdit={role === "administrator"} palette={palette} onSaved={() => void load()} />}
    {section === "academic" && role === "administrator" && selected.path !== "/academic-years" && selected.path !== "/terms" && selected.path !== "/programs" && selected.path !== "/program-semesters" && selected.path !== "/curriculum-modules" && <View style={{ ...styles.card, maxWidth: wide ? 560 : undefined, width: "100%" }}><Text style={{ ...styles.text, fontSize: 16, fontWeight: "700" }}>Add {selected.title.toLowerCase().replace(/s$/, "")}</Text>{(selected.fields ?? []).map((field) => <TextInput key={field} style={styles.input} placeholder={field.replaceAll("_", " ")} placeholderTextColor={palette.muted} value={form[field] ?? ""} onChangeText={(value) => setForm({ ...form, [field]: value })} autoCapitalize="none" />)}<Pressable onPress={() => void create()} style={styles.button}><Text style={{ color: "white", fontWeight: "700" }}>Save</Text></Pressable></View>}
    {section === "placements" && role === "administrator" && termId && <View style={styles.card}><Text style={{ ...styles.text, fontSize: 16, fontWeight: "700" }}>Add term placement</Text>{["student_id", "program_id", "semester_number", "roll_number", "section_code"].map((field) => <TextInput key={field} style={styles.input} placeholder={field.replaceAll("_", " ")} placeholderTextColor={palette.muted} value={form[field] ?? ""} onChangeText={(value) => setForm({ ...form, [field]: value })} autoCapitalize="none" />)}<Pressable onPress={() => void create()} style={styles.button}><Text style={{ color: "white", fontWeight: "700" }}>Create placement</Text></Pressable></View>}
    {section === "profile" && <View style={styles.card}><Text style={{ ...styles.text, fontSize: 17, fontWeight: "700" }}>{auth.user?.display_name}</Text><Text style={styles.muted}>{auth.user?.email}</Text><Text style={styles.muted}>Role: {role.replaceAll("_", " ")}</Text><Text style={styles.muted}>Account revision: {String(auth.user?.revision ?? "—")}</Text><Link href={"/change-password" as never} style={{ color: palette.action, fontWeight: "700" }}>Change password</Link></View>}
    {error ? <Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text> : null}
    {message ? <View style={{ ...styles.card, borderColor: palette.success }}><Text style={{ color: palette.text }}>{message}</Text></View> : null}
    {busy && <View style={{ paddingVertical: 10, alignItems: "center" }}><ActivityIndicator color={palette.action} /></View>}
    {!busy && rows.length === 0 && section !== "profile" && section !== "overview" && section !== "students" && section !== "lecturers" && !(section === "academic" && ["/academic-years", "/terms", "/programs", "/program-semesters", "/curriculum-modules"].includes(selected.path)) && <View style={styles.card}><Text style={styles.muted}>No records to show. {section === "placements" || section === "imports" ? "Enter a term ID to load its records." : "Create a record if your role has write access."}</Text></View>}
    {section !== "modules" && section !== "students" && section !== "lecturers" && !(section === "academic" && ["/academic-years", "/terms", "/programs", "/program-semesters", "/curriculum-modules"].includes(selected.path)) && rows.map((row, index) => section === "teaching" ? <Pressable key={String(row.id ?? index)} onPress={() => void openOffering(row)}><RecordCard row={row} style={styles.card} textStyle={styles.text} mutedStyle={styles.muted} /></Pressable> : <View key={String(row.id ?? row.event_id ?? index)} style={{ gap: 8 }}><RecordCard row={row} style={styles.card} textStyle={styles.text} mutedStyle={styles.muted} />{section === "imports" && role !== "lecturer" && row.state === "preview" && <Pressable onPress={() => void confirmImport(row)} style={styles.button}><Text style={{ color: "white", fontWeight: "700" }}>Confirm this preview</Text></Pressable>}{section === "accounts" && role === "administrator" && <Pressable onPress={() => void toggleAccount(row)} style={{ ...styles.button, backgroundColor: row.is_active ? palette.error : palette.success }}><Text style={{ color: "white", fontWeight: "700" }}>{row.is_active ? "Deactivate account" : "Activate account"}</Text></Pressable>}</View>)}
    {section === "teaching" && offering && <View style={styles.card}><Text style={{ ...styles.text, fontSize: 17, fontWeight: "700" }}>Offering: {String(offering.module_code ?? offering.id)} · Section {String(offering.section_code ?? "—")}</Text>{role === "administrator" && <><TextInput style={styles.input} placeholder="Lecturer profile ID" placeholderTextColor={palette.muted} value={lecturerId} onChangeText={setLecturerId} /><Pressable onPress={() => void assignLecturer()} style={styles.button}><Text style={{ color: "white", fontWeight: "700" }}>Assign lecturer</Text></Pressable></>}{offeringDetails.map((row, i) => <RecordCard key={String(row.id ?? i)} row={row} style={styles.card} textStyle={styles.text} mutedStyle={styles.muted} />)}</View>}
  </View>;
}

type ProgramUsage = { termId: string; label: string; count: number };

type SetupSelectOption = { value: string; label: string; detail?: string; searchText?: string };
type SetupSelectProps = { label: string; placeholder: string; searchPlaceholder: string; value: string; options: SetupSelectOption[]; disabled?: boolean; wide: boolean; palette: ReturnType<typeof useAppTheme>["palette"]; onChange: (value: string) => void };

function SearchableSetupSelect({ label, placeholder, searchPlaceholder, value, options, disabled = false, wide, palette, onChange }: SetupSelectProps) {
  const [expanded, setExpanded] = useState(false);
  const [query, setQuery] = useState("");
  const selected = options.find((option) => option.value === value);
  const matches = options.filter((option) => `${option.label} ${option.detail ?? ""} ${option.searchText ?? ""}`.toLowerCase().includes(query.trim().toLowerCase()));
  return <View style={{ gap: 7 }}>
    <Pressable accessibilityRole="button" accessibilityLabel={`${label}: ${selected?.label ?? placeholder}`} accessibilityState={{ disabled, expanded }} disabled={disabled} onPress={() => { setExpanded((current) => !current); setQuery(""); }} style={{ minHeight: 48, flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 10, paddingHorizontal: 12, borderWidth: 1, borderColor: expanded ? palette.action : palette.border, borderRadius: 9, backgroundColor: palette.background, opacity: disabled ? 0.55 : 1 }}>
      <View style={{ flex: 1, gap: 2 }}><Text style={{ color: palette.muted, fontSize: 9, fontWeight: "800", letterSpacing: 0.6 }}>{label.toUpperCase()}</Text><Text numberOfLines={1} style={{ color: selected ? palette.text : palette.muted, fontSize: 13, fontWeight: selected ? "700" : "500" }}>{selected?.label ?? placeholder}</Text></View><Text style={{ color: palette.action, fontSize: 16, fontWeight: "900" }}>{expanded ? "⌃" : "⌄"}</Text>
    </Pressable>
    {expanded && <View style={{ padding: 8, gap: 7, borderWidth: 1, borderColor: palette.border, borderRadius: 10, backgroundColor: palette.surface }}>
      <View style={{ minHeight: 40, flexDirection: "row", alignItems: "center", gap: 7, paddingHorizontal: 9, borderRadius: 7, borderWidth: 1, borderColor: palette.border, backgroundColor: palette.background }}><Text style={{ color: palette.muted, fontSize: 16 }}>⌕</Text><TextInput accessibilityLabel={searchPlaceholder} placeholder={searchPlaceholder} placeholderTextColor={palette.muted} value={query} onChangeText={setQuery} style={{ flex: 1, minHeight: 38, color: palette.text, fontSize: 12 }} /></View>
      <ScrollView keyboardShouldPersistTaps="handled" style={{ maxHeight: wide ? 230 : 200 }} contentContainerStyle={{ gap: 4 }}>{matches.map((option) => { const isSelected = option.value === value; return <Pressable key={option.value} accessibilityRole="button" accessibilityState={{ selected: isSelected }} onPress={() => { onChange(option.value); setExpanded(false); setQuery(""); }} style={{ minHeight: 43, justifyContent: "center", paddingHorizontal: 10, paddingVertical: 6, borderRadius: 7, backgroundColor: isSelected ? palette.brandTint : "transparent" }}><Text numberOfLines={1} style={{ color: isSelected ? palette.action : palette.text, fontSize: 12, fontWeight: "700" }}>{option.label}</Text>{option.detail ? <Text numberOfLines={1} style={{ color: palette.muted, fontSize: 10, marginTop: 2 }}>{option.detail}</Text> : null}</Pressable>; })}{matches.length === 0 && <Text style={{ color: palette.muted, padding: 10, fontSize: 12 }}>No matching options.</Text>}</ScrollView>
    </View>}
  </View>;
}

function CurriculumModulesPanel({ termId, setTermId, terms, wide, canEdit, palette, onSaved }: { termId: string; setTermId: (value: string) => void; terms: Row[]; wide: boolean; canEdit: boolean; palette: ReturnType<typeof useAppTheme>["palette"]; onSaved: () => void }) {
  const [modules, setModules] = useState<Row[]>([]);
  const [academicYears, setAcademicYears] = useState<Row[]>([]);
  const [semesters, setSemesters] = useState<Row[]>([]);
  const [programs, setPrograms] = useState<Row[]>([]);
  const [globalMappings, setGlobalMappings] = useState<Row[]>([]);
  const [termPrograms, setTermPrograms] = useState<Row[]>([]);
  const [termSemesters, setTermSemesters] = useState<Row[]>([]);
  const [termModules, setTermModules] = useState<Row[]>([]);
  const [programId, setProgramId] = useState("");
  const [programSemesterId, setProgramSemesterId] = useState("");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [moduleView, setModuleView] = useState<"configured" | "select">("configured");
  const [selectedModuleIds, setSelectedModuleIds] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadSetup = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [yearRows, moduleRows, semesterRows, programRows, mappingRows] = await Promise.all([
        fetchCatalogRows("/academic-years"), fetchCatalogRows("/modules"), fetchCatalogRows("/program-semesters"), fetchCatalogRows("/programs"), fetchCatalogRows("/curriculum-modules"),
      ]);
      setAcademicYears(yearRows); setModules(moduleRows); setSemesters(semesterRows); setPrograms(programRows); setGlobalMappings(mappingRows);
      setProgramId((current) => current && programRows.some((row) => String(row.id) === current) ? current : String(programRows.find((row) => row.is_active)?.id ?? ""));
      if (!termId) { setTermPrograms([]); setTermSemesters([]); setTermModules([]); return; }
      const scopedPrograms = await fetchCatalogRows(`/term-programs?term_id=${encodeURIComponent(termId)}`);
      const nested = await Promise.all(scopedPrograms.map(async (termProgram) => {
        const scopedSemesters = await fetchCatalogRows(`/term-program-semesters?term_program_id=${encodeURIComponent(String(termProgram.id))}`);
        const withModules = await Promise.all(scopedSemesters.map(async (termSemester) => ({
          termSemester,
          modules: await fetchCatalogRows(`/term-curriculum-modules?term_program_semester_id=${encodeURIComponent(String(termSemester.id))}`),
        })));
        return { termProgram, withModules };
      }));
      setTermPrograms(scopedPrograms);
      setTermSemesters(nested.flatMap((item) => item.withModules.map((nestedItem) => nestedItem.termSemester)));
      setTermModules(nested.flatMap((item) => item.withModules.flatMap((nestedItem) => nestedItem.modules)));
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Could not load term academic setup."); }
    finally { setLoading(false); }
  }, [termId]);
  useEffect(() => { void Promise.resolve().then(loadSetup); }, [loadSetup]);

  const programOptions = programs.filter((row) => row.is_active).sort((a, b) => String(a.code).localeCompare(String(b.code)));
  const semesterOptions = semesters.filter((row) => String(row.program_id) === programId && row.is_active).sort((a, b) => Number(a.semester_number) - Number(b.semester_number));
  const selectedSemester = semesterOptions.find((row) => String(row.id) === programSemesterId);
  const termProgram = termPrograms.find((row) => String(row.program_id) === programId);
  const termSemester = termSemesters.find((row) => String(row.term_program_id) === String(termProgram?.id) && String(row.program_semester_id) === programSemesterId);
  const scopedRows = termModules.filter((row) => String(row.term_program_semester_id) === String(termSemester?.id));
  const compatibleModules = modules.filter((row) => row.is_active && selectedSemester && Number(row.semester_number) === Number(selectedSemester.semester_number));
  const mappingForModule = (moduleId: string) => globalMappings.find((row) => String(row.program_semester_id) === programSemesterId && String(row.module_id) === moduleId);
  const termLinkForModule = (moduleId: string) => {
    const mapping = mappingForModule(moduleId);
    return mapping ? scopedRows.find((row) => String(row.curriculum_module_id) === String(mapping.id)) : undefined;
  };
  const matchingModules = compatibleModules.filter((row) => !search || `${String(row.code ?? "")} ${String(row.name ?? "")}`.toLowerCase().includes(search.trim().toLowerCase()));
  const selectableModules = matchingModules.filter((row) => !termLinkForModule(String(row.id)) && mappingForModule(String(row.id))?.is_active !== false);
  const filteredRows = scopedRows.filter((row) => {
    const queryMatch = !search || `${String(row.module_code ?? "")} ${String(row.module_name ?? "")}`.toLowerCase().includes(search.trim().toLowerCase());
    const statusMatch = !statusFilter || (statusFilter === "active" ? row.is_active === true : row.is_active === false);
    return queryMatch && statusMatch;
  }).sort((a, b) => String(a.module_code).localeCompare(String(b.module_code), undefined, { numeric: true }));
  const term = terms.find((row) => String(row.id) === termId);
  const academicYearById = new Map(academicYears.map((row) => [String(row.id), row]));
  const selectedProgram = programs.find((row) => String(row.id) === programId);
  const editable = canEdit && term?.state !== "archived";
  const activeTermPrograms = termPrograms.filter((row) => row.is_active).length;
  const activeTermSemesters = termSemesters.filter((row) => row.is_active).length;
  const activeTermModules = termModules.filter((row) => row.is_active).length;
  const card = { backgroundColor: palette.surface, borderColor: palette.border, borderWidth: 1, borderRadius: 13, padding: 15, gap: 11 } as const;

  async function requestData(path: string, body: Row, label: string) {
    const response = await apiRequest(path, { method: "POST", body: JSON.stringify(body), headers: { "Idempotency-Key": idempotencyKey(label) } });
    const result = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(result?.error?.detail ?? `Could not save term setup (${response.status}).`);
    return result.data as Row;
  }
  async function patchStatus(path: string, row: Row, isActive: boolean) {
    const response = await apiRequest(path, { method: "PATCH", body: JSON.stringify({ is_active: isActive }), headers: { "If-Match": `"${String(row.revision)}"` } });
    const result = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(result?.error?.detail ?? `Could not update status (${response.status}).`);
    await loadSetup(); onSaved();
  }
  async function changeStatus(path: string, row: Row, isActive: boolean) {
    setSaving(true); setError("");
    try { await patchStatus(path, row, isActive); }
    catch (caught) { setError(caught instanceof Error ? caught.message : "Could not update term setup status."); }
    finally { setSaving(false); }
  }
  async function ensureProgramAndSemester() {
    if (!termId || !programId || !selectedSemester) throw new Error("Choose a term, program, and program semester first.");
    let linkedProgram = termPrograms.find((row) => String(row.program_id) === programId);
    if (!linkedProgram) linkedProgram = await requestData("/term-programs", { term_id: termId, program_id: programId }, "term-program-create");
    if (!linkedProgram.is_active) throw new Error("This program is archived in the selected term. Restore it before adding modules.");
    let linkedSemester = termSemesters.find((row) => String(row.term_program_id) === String(linkedProgram!.id) && String(row.program_semester_id) === programSemesterId);
    if (!linkedSemester) linkedSemester = await requestData("/term-program-semesters", { term_program_id: String(linkedProgram.id), program_semester_id: programSemesterId }, "term-program-semester-create");
    if (!linkedSemester.is_active) throw new Error("This program semester is archived in the selected term. Restore it before adding modules.");
    return { linkedProgram, linkedSemester };
  }
  async function addProgram() {
    if (!termId || !programId) return;
    setSaving(true); setError(""); setNotice("");
    try {
      if (termProgram) {
        await patchStatus(`/term-programs/${encodeURIComponent(String(termProgram.id))}`, termProgram, true);
        setNotice("Program restored for this term.");
      } else {
        await requestData("/term-programs", { term_id: termId, program_id: programId }, "term-program-create");
        await loadSetup(); onSaved(); setNotice("Program added to this term.");
      }
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Could not add program to term."); }
    finally { setSaving(false); }
  }
  async function addSemester() {
    if (!selectedSemester || !termId || !programId) return;
    setSaving(true); setError(""); setNotice("");
    try {
      const linkedProgram = termProgram ?? await requestData("/term-programs", { term_id: termId, program_id: programId }, "term-program-create");
      const existing = termSemesters.find((row) => String(row.term_program_id) === String(linkedProgram.id) && String(row.program_semester_id) === programSemesterId);
      if (existing) await patchStatus(`/term-program-semesters/${encodeURIComponent(String(existing.id))}`, existing, true);
      else await requestData("/term-program-semesters", { term_program_id: String(linkedProgram.id), program_semester_id: programSemesterId }, "term-program-semester-create");
      await loadSetup(); onSaved(); setNotice("Program semester added to this term.");
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Could not add program semester to term."); }
    finally { setSaving(false); }
  }
  async function addModuleRows(moduleRows: Row[]) {
    if (!selectedSemester || moduleRows.length === 0) return;
    setSaving(true); setError(""); setNotice("");
    try {
      const { linkedSemester } = await ensureProgramAndSemester();
      const mappings = [...globalMappings];
      const mappingIds: string[] = [];
      for (const module of moduleRows) {
        let mapping = mappings.find((row) => String(row.program_semester_id) === programSemesterId && String(row.module_id) === String(module.id));
        if (!mapping) {
          mapping = await requestData("/curriculum-modules", { module_id: String(module.id), program_semester_id: programSemesterId, is_active: true }, "curriculum-module-create");
          mappings.push(mapping);
        }
        if (!mapping.is_active) throw new Error(`${String(module.code ?? "This module")}'s curriculum mapping is archived. Restore the global mapping before adding it to this term.`);
        mappingIds.push(String(mapping.id));
      }
      let created = 0; let skipped = 0;
      for (let start = 0; start < mappingIds.length; start += 100) {
        const result = await requestData("/term-curriculum-modules/bulk", { term_program_semester_id: String(linkedSemester.id), curriculum_module_ids: mappingIds.slice(start, start + 100) }, "term-curriculum-module-bulk");
        created += Array.isArray(result.created) ? result.created.length : 0;
        skipped += Array.isArray(result.skipped_existing) ? result.skipped_existing.length : 0;
      }
      setSelectedModuleIds([]);
      setModuleView("configured");
      await loadSetup(); onSaved(); setNotice(`${created} module${created === 1 ? "" : "s"} added to this term; ${skipped} existing link${skipped === 1 ? "" : "s"} kept as-is.`);
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Could not add active modules to term setup."); }
    finally { setSaving(false); }
  }
  async function addAllModules() { await addModuleRows(compatibleModules); }
  async function addSelectedModules() {
    const chosen = compatibleModules.filter((row) => selectedModuleIds.includes(String(row.id)));
    await addModuleRows(chosen);
  }

  const stepCard = (number: string, title: string, detail: string, done: boolean) => <View style={{ flexDirection: "row", alignItems: "center", gap: 9, flex: 1, minWidth: 110 }}><View style={{ width: 28, height: 28, borderRadius: 14, alignItems: "center", justifyContent: "center", backgroundColor: done ? palette.success : palette.brandTint }}><Text style={{ color: done ? "white" : palette.action, fontSize: 11, fontWeight: "800" }}>{done ? "✓" : number}</Text></View><View style={{ flex: 1, gap: 2 }}><Text style={{ color: palette.text, fontSize: 11, fontWeight: "800" }}>{title}</Text><Text style={{ color: palette.muted, fontSize: 10 }}>{detail}</Text></View></View>;
  const filterOptions = [{ label: "All", value: "", count: scopedRows.length }, { label: "Active", value: "active", count: scopedRows.filter((row) => row.is_active).length }, { label: "Archived", value: "inactive", count: scopedRows.filter((row) => !row.is_active).length }];
  const termOptions: SetupSelectOption[] = terms.map((item) => {
    const yearLabel = String(item.academic_year_label ?? academicYearById.get(String(item.academic_year_id))?.label ?? "Academic year");
    const termNumber = String(item.term_number ?? "");
    const state = String(item.state ?? "draft");
    return { value: String(item.id), label: `${yearLabel} · Term ${termNumber}`, detail: `${state === "archived" ? "Archived" : state === "active" ? "Active" : "Draft"}${item.start_date && item.end_date ? `  ·  ${String(item.start_date)} – ${String(item.end_date)}` : ""}`, searchText: `${yearLabel} term ${termNumber} ${state}` };
  });
  return <View style={{ gap: 16 }}>
    <View style={{ gap: 12 }}>
      <View style={{ flexDirection: wide ? "row" : "column", alignItems: wide ? "center" : "stretch", justifyContent: "space-between", gap: 12 }}>
        <View style={{ flex: 1, gap: 5 }}><Text style={{ color: palette.action, fontSize: 10, fontWeight: "900", letterSpacing: 1 }}>ACADEMIC SETUP</Text><Text style={{ color: palette.text, fontSize: 23, fontWeight: "800" }}>Term curriculum</Text><Text style={{ color: palette.muted, fontSize: 13, lineHeight: 19, maxWidth: 620 }}>Build the program and module structure for one term. Each term keeps its own setup history.</Text></View>
        {term && <View style={{ alignSelf: wide ? "center" : "flex-start", paddingHorizontal: 11, paddingVertical: 7, borderRadius: 18, backgroundColor: term.state === "archived" ? palette.background : palette.brandTint, borderWidth: 1, borderColor: palette.border }}><Text style={{ color: term.state === "archived" ? palette.muted : palette.action, fontSize: 11, fontWeight: "800", textTransform: "capitalize" }}>●  {String(term.state ?? "Term selected")}</Text></View>}
      </View>
      <View style={{ ...card, padding: wide ? 17 : 14, gap: 12 }}>
        <View style={{ flexDirection: wide ? "row" : "column", alignItems: wide ? "center" : "stretch", justifyContent: "space-between", gap: 10 }}>
          <View style={{ flex: 1, gap: 3 }}><Text style={{ color: palette.muted, fontSize: 10, fontWeight: "900", letterSpacing: 0.7 }}>SELECT ACADEMIC TERM</Text><Text style={{ color: palette.text, fontSize: 15, fontWeight: "800" }}>{term ? `${String(term.academic_year_label ?? academicYearById.get(String(term.academic_year_id))?.label ?? "Academic year")} · Term ${String(term.term_number ?? "")}` : "Choose the term to configure"}</Text></View>
          <View style={{ width: wide ? 370 : "100%" }}><SearchableSetupSelect label="Academic term" placeholder="Choose a term" searchPlaceholder="Search academic year or term" value={termId} options={termOptions} wide={wide} palette={palette} onChange={(value) => { setTermId(value); setProgramSemesterId(""); setSelectedModuleIds([]); setModuleView("configured"); setNotice(""); setError(""); }} /></View>
        </View>
        {term && <View style={{ flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: 8, paddingTop: 10, borderTopWidth: 1, borderColor: palette.border }}><Text style={{ color: palette.muted, fontSize: 11 }}>Setup counts</Text>{[{ label: "Programs", value: activeTermPrograms }, { label: "Semesters", value: activeTermSemesters }, { label: "Active modules", value: activeTermModules }].map((item) => <View key={item.label} style={{ flexDirection: "row", alignItems: "center", gap: 5, paddingHorizontal: 9, paddingVertical: 5, borderRadius: 14, backgroundColor: palette.background }}><Text style={{ color: palette.action, fontSize: 11, fontWeight: "900" }}>{item.value}</Text><Text style={{ color: palette.muted, fontSize: 10, fontWeight: "700" }}>{item.label}</Text></View>)}</View>}
        {term?.state === "archived" && <View style={{ padding: 10, borderRadius: 9, backgroundColor: palette.background }}><Text style={{ color: palette.muted, fontSize: 12, lineHeight: 17 }}>This term is archived. Its curriculum setup is preserved and read-only.</Text></View>}
      </View>
      <View style={{ flexDirection: "row", flexWrap: "wrap", gap: wide ? 15 : 9, paddingHorizontal: 3 }}>{stepCard("1", "Program", termProgram ? termProgram.is_active ? "Added to term" : "Archived link" : "Choose a program", Boolean(termProgram?.is_active))}{stepCard("2", "Semester", termSemester ? termSemester.is_active ? `Semester ${String(selectedSemester?.semester_number ?? "")}` : "Archived link" : "Choose a semester", Boolean(termSemester?.is_active))}{stepCard("3", "Modules", activeTermModules ? `${activeTermModules} active in term` : "Add active modules", activeTermModules > 0)}</View>
    </View>

    <View style={{ flexDirection: wide ? "row" : "column", alignItems: "stretch", gap: 12 }}>
      <View style={{ ...card, flex: 1, padding: wide ? 16 : 14 }}>
        <View style={{ flexDirection: "row", alignItems: "center", gap: 9 }}><View style={{ width: 29, height: 29, borderRadius: 15, alignItems: "center", justifyContent: "center", backgroundColor: termProgram?.is_active ? palette.success : palette.brandTint }}><Text style={{ color: termProgram?.is_active ? "white" : palette.action, fontSize: 12, fontWeight: "900" }}>{termProgram?.is_active ? "✓" : "1"}</Text></View><View style={{ flex: 1, gap: 2 }}><Text style={{ color: palette.text, fontSize: 15, fontWeight: "800" }}>Program</Text><Text style={{ color: palette.muted, fontSize: 11 }}>Attach a global program to this term</Text></View></View>
        <SearchableSetupSelect label="Program" placeholder={termId ? "Choose a program" : "Select a term first"} searchPlaceholder="Search program code or name" value={programId} options={programOptions.map((row) => ({ value: String(row.id), label: `${String(row.code)} · ${String(row.name)}`, detail: row.is_active ? "Active catalog program" : "Inactive catalog program", searchText: `${String(row.code)} ${String(row.name)}` }))} disabled={!termId} wide={wide} palette={palette} onChange={(value) => { setProgramId(value); setProgramSemesterId(""); setSelectedModuleIds([]); setModuleView("configured"); setNotice(""); setError(""); }} />
        {termProgram ? <View style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 9, padding: 9, borderRadius: 8, backgroundColor: palette.background }}><Text style={{ color: termProgram.is_active ? palette.success : palette.muted, fontSize: 11, fontWeight: "800" }}>{termProgram.is_active ? "●  Active in this term" : "○  Archived in this term"}</Text>{editable && <Pressable accessibilityRole="button" onPress={() => void changeStatus(`/term-programs/${encodeURIComponent(String(termProgram.id))}`, termProgram, !termProgram.is_active)} style={{ minHeight: 32, justifyContent: "center", paddingHorizontal: 10, borderRadius: 7, backgroundColor: palette.brandTint }}><Text style={{ color: palette.action, fontSize: 11, fontWeight: "800" }}>{termProgram.is_active ? "Archive" : "Restore"}</Text></Pressable>}</View> : editable && programId ? <Pressable accessibilityRole="button" disabled={saving} onPress={() => void addProgram()} style={{ minHeight: 40, justifyContent: "center", alignItems: "center", borderRadius: 8, backgroundColor: palette.brandTint, opacity: saving ? 0.6 : 1 }}><Text style={{ color: palette.action, fontSize: 11, fontWeight: "800" }}>{saving ? "Saving…" : `Add ${String(selectedProgram?.code ?? "program")} to this term`}</Text></Pressable> : <Text style={{ color: palette.muted, fontSize: 11 }}>{termId ? "Choose a program to continue." : "Select a term first."}</Text>}
      </View>

      <View style={{ ...card, flex: 1, padding: wide ? 16 : 14 }}>
        <View style={{ flexDirection: "row", alignItems: "center", gap: 9 }}><View style={{ width: 29, height: 29, borderRadius: 15, alignItems: "center", justifyContent: "center", backgroundColor: termSemester?.is_active ? palette.success : palette.brandTint }}><Text style={{ color: termSemester?.is_active ? "white" : palette.action, fontSize: 12, fontWeight: "900" }}>{termSemester?.is_active ? "✓" : "2"}</Text></View><View style={{ flex: 1, gap: 2 }}><Text style={{ color: palette.text, fontSize: 15, fontWeight: "800" }}>Program semester</Text><Text style={{ color: palette.muted, fontSize: 11 }}>{programId ? `${String(selectedProgram?.code ?? "Program")} semester options` : "Select a program first"}</Text></View></View>
        <SearchableSetupSelect label="Program semester" placeholder={programId ? "Choose a semester" : "Select a program first"} searchPlaceholder="Search semester number" value={programSemesterId} options={semesterOptions.map((row) => ({ value: String(row.id), label: `Semester ${String(row.semester_number)}`, detail: `${String(selectedProgram?.code ?? "Program")} · ${row.is_active ? "Active catalog semester" : "Inactive catalog semester"}`, searchText: `${String(row.semester_number)} semester` }))} disabled={!termId || !programId} wide={wide} palette={palette} onChange={(value) => { setProgramSemesterId(value); setSelectedModuleIds([]); setModuleView("select"); setNotice(""); setError(""); }} />
        {termSemester ? <View style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 9, padding: 9, borderRadius: 8, backgroundColor: palette.background }}><Text style={{ color: termSemester.is_active ? palette.success : palette.muted, fontSize: 11, fontWeight: "800" }}>{termSemester.is_active ? `●  Semester ${String(selectedSemester?.semester_number ?? "")} active` : "○  Archived in this term"}</Text>{editable && <Pressable accessibilityRole="button" onPress={() => void changeStatus(`/term-program-semesters/${encodeURIComponent(String(termSemester.id))}`, termSemester, !termSemester.is_active)} style={{ minHeight: 32, justifyContent: "center", paddingHorizontal: 10, borderRadius: 7, backgroundColor: palette.brandTint }}><Text style={{ color: palette.action, fontSize: 11, fontWeight: "800" }}>{termSemester.is_active ? "Archive" : "Restore"}</Text></Pressable>}</View> : editable && selectedSemester ? <Pressable accessibilityRole="button" disabled={saving || !termProgram?.is_active} onPress={() => void addSemester()} style={{ minHeight: 40, justifyContent: "center", alignItems: "center", borderRadius: 8, backgroundColor: palette.brandTint, opacity: saving || !termProgram?.is_active ? 0.55 : 1 }}><Text style={{ color: palette.action, fontSize: 11, fontWeight: "800" }}>{saving ? "Saving…" : "Add semester to this term"}</Text></Pressable> : <Text style={{ color: palette.muted, fontSize: 11 }}>{selectedSemester ? "Add the program to this term first." : "Choose a semester to continue."}</Text>}
      </View>
    </View>

    {selectedSemester && <View style={{ ...card, padding: wide ? 17 : 14, gap: 13 }}>
      <View style={{ flexDirection: wide ? "row" : "column", alignItems: wide ? "center" : "stretch", justifyContent: "space-between", gap: 11 }}>
        <View style={{ flex: 1, gap: 4 }}><Text style={{ color: palette.action, fontSize: 10, fontWeight: "900", letterSpacing: 0.7 }}>STEP 3 · CURRICULUM MODULES</Text><Text style={{ color: palette.text, fontSize: 18, fontWeight: "800" }}>{String(selectedProgram?.code ?? "Program")} · Semester {String(selectedSemester.semester_number)}</Text><Text style={{ color: palette.muted, fontSize: 12, lineHeight: 17 }}>Choose individual modules for this program semester, or add the full active list at once.</Text></View>
        {editable && <Pressable accessibilityRole="button" disabled={saving || compatibleModules.length === 0} onPress={() => void addAllModules()} style={{ minHeight: 44, flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 8, paddingHorizontal: 15, borderRadius: 9, backgroundColor: palette.action, opacity: saving || compatibleModules.length === 0 ? 0.55 : 1 }}><Text style={{ color: "white", fontSize: 17, fontWeight: "800" }}>＋</Text><Text style={{ color: "white", fontSize: 12, fontWeight: "800" }}>{saving ? "Adding modules…" : `Add all ${compatibleModules.length} active modules`}</Text></Pressable>}
      </View>
      <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}>{[{ label: "Available", value: compatibleModules.length, color: palette.action }, { label: "In this term", value: scopedRows.filter((row) => row.is_active).length, color: palette.success }, { label: "Archived", value: scopedRows.filter((row) => !row.is_active).length, color: palette.muted }].map((item) => <View key={item.label} style={{ minWidth: 90, flexGrow: 1, flexBasis: 100, paddingHorizontal: 11, paddingVertical: 9, borderWidth: 1, borderColor: palette.border, borderRadius: 9, backgroundColor: palette.background }}><Text style={{ color: palette.muted, fontSize: 10, fontWeight: "700" }}>{item.label}</Text><Text style={{ color: item.color, fontSize: 19, fontWeight: "900" }}>{item.value}</Text></View>)}</View>
      <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 7 }}>
        {[{ label: "In this term", value: "configured", count: scopedRows.length }, { label: "Select subjects", value: "select", count: selectableModules.length }].map((item) => { const active = moduleView === item.value; return <Pressable key={item.value} accessibilityRole="button" accessibilityState={{ selected: active }} onPress={() => { setModuleView(item.value as "configured" | "select"); setSearch(""); setStatusFilter(""); }} style={{ minHeight: 38, flexDirection: "row", alignItems: "center", gap: 7, paddingHorizontal: 12, borderRadius: 9, borderWidth: 1, borderColor: active ? palette.action : palette.border, backgroundColor: active ? palette.brandTint : palette.background }}><Text style={{ color: active ? palette.action : palette.text, fontSize: 11, fontWeight: "800" }}>{item.label}</Text><Text style={{ color: active ? palette.action : palette.muted, fontSize: 10, fontWeight: "900" }}>{item.count}</Text></Pressable>; })}
      </View>
      <View style={{ flexDirection: wide ? "row" : "column", alignItems: wide ? "center" : "stretch", gap: 9 }}>
        <View style={{ flex: 1, minHeight: 43, flexDirection: "row", alignItems: "center", gap: 8, paddingHorizontal: 11, borderWidth: 1, borderColor: search ? palette.action : palette.border, borderRadius: 9, backgroundColor: palette.background }}><Text style={{ color: palette.muted, fontSize: 17 }}>⌕</Text><TextInput accessibilityLabel="Search term curriculum modules" value={search} onChangeText={setSearch} placeholder="Search subject code or name" placeholderTextColor={palette.muted} style={{ flex: 1, minHeight: 41, color: palette.text }} autoCapitalize="none" />{search ? <Pressable accessibilityRole="button" accessibilityLabel="Clear module search" onPress={() => setSearch("")}><Text style={{ color: palette.action, fontSize: 19 }}>×</Text></Pressable> : null}</View>
        {moduleView === "configured" && <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 6 }}>{filterOptions.map((item) => { const active = statusFilter === item.value; return <Pressable key={item.label} accessibilityRole="button" accessibilityState={{ selected: active }} onPress={() => setStatusFilter(item.value)} style={{ minHeight: 36, flexDirection: "row", alignItems: "center", gap: 6, paddingHorizontal: 11, borderRadius: 18, borderWidth: 1, borderColor: active ? palette.action : palette.border, backgroundColor: active ? palette.action : palette.background }}><Text style={{ color: active ? "white" : palette.text, fontSize: 11, fontWeight: "700" }}>{item.label}</Text><Text style={{ color: active ? "white" : palette.muted, fontSize: 10, fontWeight: "800" }}>{item.count}</Text></Pressable>; })}</View>}
      </View>
      {moduleView === "select" && <View style={{ flexDirection: wide ? "row" : "column", alignItems: wide ? "center" : "stretch", justifyContent: "space-between", gap: 8, padding: 10, borderRadius: 9, backgroundColor: palette.background }}><Text style={{ color: palette.muted, fontSize: 11 }}>{selectedModuleIds.length} selected · {selectableModules.length} available in this view</Text><View style={{ flexDirection: "row", gap: 7 }}><Pressable disabled={selectableModules.length === 0} onPress={() => setSelectedModuleIds(selectableModules.map((row) => String(row.id)))} style={{ minHeight: 32, justifyContent: "center", paddingHorizontal: 9, borderRadius: 7, backgroundColor: palette.brandTint, opacity: selectableModules.length ? 1 : 0.55 }}><Text style={{ color: palette.action, fontSize: 10, fontWeight: "800" }}>Select visible</Text></Pressable><Pressable disabled={selectedModuleIds.length === 0} onPress={() => setSelectedModuleIds([])} style={{ minHeight: 32, justifyContent: "center", paddingHorizontal: 9, borderRadius: 7, backgroundColor: palette.surface, borderWidth: 1, borderColor: palette.border, opacity: selectedModuleIds.length ? 1 : 0.55 }}><Text style={{ color: palette.text, fontSize: 10, fontWeight: "800" }}>Clear</Text></Pressable></View></View>}
      {loading ? <View style={{ alignItems: "center", paddingVertical: 22, gap: 7 }}><ActivityIndicator color={palette.action} /><Text style={{ color: palette.muted, fontSize: 12 }}>Loading term curriculum…</Text></View> : moduleView === "configured" ? filteredRows.length ? <View style={{ gap: 7 }}>{filteredRows.map((row) => <View key={String(row.id)} style={{ flexDirection: wide ? "row" : "column", alignItems: wide ? "center" : "stretch", justifyContent: "space-between", gap: 9, padding: 12, borderWidth: 1, borderColor: palette.border, borderRadius: 10, backgroundColor: palette.background }}><View style={{ flex: 1, flexDirection: "row", alignItems: "center", gap: 10 }}><View style={{ width: 36, height: 36, alignItems: "center", justifyContent: "center", borderRadius: 9, backgroundColor: palette.brandTint }}><Text style={{ color: palette.action, fontSize: 10, fontWeight: "900" }}>M</Text></View><View style={{ flex: 1, gap: 2 }}><Text style={{ color: palette.action, fontSize: 10, fontWeight: "900", letterSpacing: 0.5 }}>{String(row.module_code)}</Text><Text style={{ color: palette.text, fontSize: 13, fontWeight: "700" }}>{String(row.module_name)}</Text></View></View><View style={{ flexDirection: "row", alignItems: "center", justifyContent: "flex-end", gap: 8 }}><View style={{ paddingHorizontal: 9, paddingVertical: 5, borderRadius: 13, backgroundColor: row.is_active ? palette.brandTint : palette.surface, borderWidth: 1, borderColor: palette.border }}><Text style={{ color: row.is_active ? palette.success : palette.muted, fontSize: 10, fontWeight: "800" }}>{row.is_active ? "Active" : "Archived"}</Text></View>{editable && <Pressable accessibilityRole="button" onPress={() => void changeStatus(`/term-curriculum-modules/${encodeURIComponent(String(row.id))}`, row, !row.is_active)} style={{ minHeight: 34, justifyContent: "center", paddingHorizontal: 10, borderRadius: 7, backgroundColor: palette.surface, borderWidth: 1, borderColor: palette.border }}><Text style={{ color: palette.action, fontSize: 10, fontWeight: "800" }}>{row.is_active ? "Archive" : "Restore"}</Text></Pressable>}</View></View>)}</View> : <View style={{ alignItems: "center", gap: 5, paddingVertical: 22, paddingHorizontal: 10, borderWidth: 1, borderStyle: "dashed", borderColor: palette.border, borderRadius: 10, backgroundColor: palette.background }}><Text style={{ color: palette.text, fontSize: 13, fontWeight: "800" }}>{scopedRows.length ? "No modules match these filters" : "No modules in this term semester yet"}</Text><Text style={{ color: palette.muted, fontSize: 11, textAlign: "center", lineHeight: 16 }}>{scopedRows.length ? "Try another search or status filter." : compatibleModules.length ? "Use Select modules to choose subjects, or add the full active list." : "There are no active catalog modules for this semester yet."}</Text></View> : matchingModules.length ? <View style={{ gap: 7 }}>{matchingModules.map((module) => {
        const moduleId = String(module.id);
        const existingLink = termLinkForModule(moduleId);
        const mapping = mappingForModule(moduleId);
        const chosen = selectedModuleIds.includes(moduleId);
        const blocked = Boolean(existingLink) || mapping?.is_active === false;
        const availability = existingLink ? existingLink.is_active ? "Already in term" : "Archived in term" : mapping?.is_active === false ? "Global mapping archived" : "Available";
        return <View key={moduleId} style={{ flexDirection: wide ? "row" : "column", alignItems: wide ? "center" : "stretch", justifyContent: "space-between", gap: 9, padding: 11, borderWidth: 1, borderColor: chosen ? palette.action : palette.border, borderRadius: 10, backgroundColor: chosen ? palette.brandTint : palette.background }}>
          <Pressable accessibilityRole="checkbox" accessibilityLabel={`${String(module.code)} ${String(module.name)}`} accessibilityState={{ checked: chosen, disabled: blocked }} disabled={blocked || saving} onPress={() => setSelectedModuleIds((current) => chosen ? current.filter((id) => id !== moduleId) : [...current, moduleId])} style={{ flex: 1, flexDirection: "row", alignItems: "center", gap: 10, opacity: blocked ? 0.75 : 1 }}><View style={{ width: 24, height: 24, alignItems: "center", justifyContent: "center", borderWidth: 1, borderColor: chosen ? palette.action : palette.border, borderRadius: 6, backgroundColor: chosen ? palette.action : palette.surface }}><Text style={{ color: "white", fontSize: 13, fontWeight: "900" }}>{chosen ? "✓" : ""}</Text></View><View style={{ flex: 1, gap: 2 }}><Text style={{ color: palette.action, fontSize: 10, fontWeight: "900", letterSpacing: 0.5 }}>{String(module.code)}</Text><Text style={{ color: palette.text, fontSize: 13, fontWeight: "700" }}>{String(module.name)}</Text></View></Pressable>
          <View style={{ flexDirection: "row", alignItems: "center", justifyContent: "flex-end", gap: 8 }}><Text style={{ color: existingLink?.is_active ? palette.success : blocked ? palette.muted : palette.action, fontSize: 10, fontWeight: "800" }}>{availability}</Text>{existingLink && !existingLink.is_active && editable && <Pressable accessibilityRole="button" onPress={() => void changeStatus(`/term-curriculum-modules/${encodeURIComponent(String(existingLink.id))}`, existingLink, true)} style={{ minHeight: 32, justifyContent: "center", paddingHorizontal: 9, borderRadius: 7, backgroundColor: palette.surface, borderWidth: 1, borderColor: palette.border }}><Text style={{ color: palette.action, fontSize: 10, fontWeight: "800" }}>Restore</Text></Pressable>}</View>
        </View>;
      })}</View> : <View style={{ alignItems: "center", gap: 5, paddingVertical: 22, paddingHorizontal: 10, borderWidth: 1, borderStyle: "dashed", borderColor: palette.border, borderRadius: 10, backgroundColor: palette.background }}><Text style={{ color: palette.text, fontSize: 13, fontWeight: "800" }}>No active subjects match this semester</Text><Text style={{ color: palette.muted, fontSize: 11, textAlign: "center" }}>Check the module catalog or choose another program semester.</Text></View>}
      {moduleView === "select" && editable && <View style={{ flexDirection: wide ? "row" : "column", alignItems: wide ? "center" : "stretch", justifyContent: "space-between", gap: 9, paddingTop: 11, borderTopWidth: 1, borderColor: palette.border }}><Text style={{ color: palette.muted, fontSize: 11 }}>{selectedModuleIds.length ? `${selectedModuleIds.length} subject${selectedModuleIds.length === 1 ? "" : "s"} ready to add` : "Choose one or more subjects above"}</Text><Pressable accessibilityRole="button" disabled={saving || selectedModuleIds.length === 0} onPress={() => void addSelectedModules()} style={{ minHeight: 42, alignItems: "center", justifyContent: "center", paddingHorizontal: 15, borderRadius: 9, backgroundColor: palette.action, opacity: saving || selectedModuleIds.length === 0 ? 0.55 : 1 }}><Text style={{ color: "white", fontSize: 12, fontWeight: "800" }}>{saving ? "Adding selected…" : `Add selected subjects (${selectedModuleIds.length})`}</Text></Pressable></View>}
    </View>}
    {!termId && <View style={{ ...card, alignItems: "center", paddingVertical: 24, borderStyle: "dashed" }}><View style={{ width: 42, height: 42, borderRadius: 21, alignItems: "center", justifyContent: "center", backgroundColor: palette.brandTint }}><Text style={{ color: palette.action, fontSize: 19, fontWeight: "900" }}>1</Text></View><Text style={{ color: palette.text, fontSize: 14, fontWeight: "800" }}>Start by selecting a term</Text><Text style={{ color: palette.muted, fontSize: 12, textAlign: "center", maxWidth: 390 }}>Program, semester, and module setup will appear here for that term.</Text></View>}
    {error ? <View accessibilityRole="alert" style={{ padding: 11, borderWidth: 1, borderColor: palette.error, borderRadius: 9, backgroundColor: palette.surface }}><Text style={{ color: palette.error, fontSize: 12, fontWeight: "700" }}>{error}</Text></View> : null}
    {notice ? <View accessibilityRole="status" style={{ flexDirection: "row", alignItems: "flex-start", gap: 8, padding: 11, borderWidth: 1, borderColor: palette.success, borderRadius: 9, backgroundColor: palette.surface }}><Text style={{ color: palette.success, fontWeight: "900" }}>✓</Text><Text style={{ flex: 1, color: palette.text, fontSize: 12, lineHeight: 17, fontWeight: "700" }}>{notice}</Text></View> : null}
  </View>;
}

function ProgramSemestersPanel({ rows, wide, canEdit, palette, onSaved }: { rows: Row[]; wide: boolean; canEdit: boolean; palette: ReturnType<typeof useAppTheme>["palette"]; onSaved: () => void }) {
  const [programs, setPrograms] = useState<Row[]>([]);
  const [programError, setProgramError] = useState("");
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("");
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<Row | null>(null);
  const [programQuery, setProgramQuery] = useState("");
  const [programId, setProgramId] = useState("");
  const [semester, setSemester] = useState("");
  const [selectedSemesters, setSelectedSemesters] = useState<number[]>([]);
  const [active, setActive] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  useEffect(() => { let current = true; void fetchCatalogRows("/programs").then((result) => { if (current) setPrograms(result); }).catch((caught) => { if (current) setProgramError(caught instanceof Error ? caught.message : "Could not load programs."); }); return () => { current = false; }; }, []);
  const programMap = useMemo(() => new Map(programs.map((item) => [String(item.id), item])), [programs]);
  const visiblePrograms = useMemo(() => programs.filter((item) => `${String(item.code ?? "")} ${String(item.name ?? "")}`.toLowerCase().includes(programQuery.trim().toLowerCase())), [programs, programQuery]);
  const filtered = useMemo(() => rows.filter((item) => {
    const program = programMap.get(String(item.program_id));
    const query = search.trim().toLowerCase();
    return (!query || `${String(program?.code ?? "")} ${String(program?.name ?? "")} ${String(item.semester_number ?? "")}`.toLowerCase().includes(query)) && (!filter || (filter === "active" ? item.is_active === true : item.is_active === false));
  }).sort((a, b) => String(programMap.get(String(a.program_id))?.code ?? "").localeCompare(String(programMap.get(String(b.program_id))?.code ?? "")) || Number(a.semester_number ?? 0) - Number(b.semester_number ?? 0)), [rows, programMap, search, filter]);
  const card = { backgroundColor: palette.surface, borderColor: palette.border, borderWidth: 1, borderRadius: 14, padding: 16, gap: 12 } as const;
  const input = { minHeight: 44, borderColor: palette.border, borderWidth: 1, borderRadius: 10, paddingHorizontal: 12, color: palette.text, backgroundColor: palette.background } as const;
  const configuredSemesters = rows.filter((item) => String(item.program_id) === programId).map((item) => Number(item.semester_number));
  const configuredSet = new Set(configuredSemesters);
  function beginCreate() { setEditing(null); setProgramId(""); setProgramQuery(""); setSemester(""); setSelectedSemesters([]); setActive(true); setError(""); setNotice(""); setOpen(true); }
  function beginEdit(item: Row) { const program = programMap.get(String(item.program_id)); setEditing(item); setProgramId(String(item.program_id ?? "")); setProgramQuery(program ? `${String(program.code ?? "")} · ${String(program.name ?? "")}` : ""); setSemester(String(item.semester_number ?? "")); setActive(Boolean(item.is_active)); setError(""); setOpen(true); }
  async function save() {
    setSaving(true); setError("");
    try {
      const payload = editing ? { program_id: programId, semester_number: Number(semester), is_active: active } : { program_id: programId, semester_numbers: selectedSemesters };
      const response = await apiRequest(editing ? `/program-semesters/${encodeURIComponent(String(editing.id))}` : "/program-semesters/bulk", { method: editing ? "PATCH" : "POST", body: JSON.stringify(payload), headers: editing ? { "If-Match": `"${String(editing.revision)}"` } : { "Idempotency-Key": idempotencyKey("program-semester-bulk-create") } });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(result?.error?.detail ?? `Could not save program semester (${response.status}).`);
      if (!editing) { const created = Array.isArray(result?.data?.created) ? result.data.created.length : 0; const skipped = Array.isArray(result?.data?.skipped_existing) ? result.data.skipped_existing.length : 0; setNotice(`${created} semester${created === 1 ? "" : "s"} added${skipped ? ` · ${skipped} already configured` : ""}.`); } else setNotice("Program semester updated.");
      setOpen(false); onSaved();
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Could not save program semester."); }
    finally { setSaving(false); }
  }
  return <View style={{ gap: 14 }}>
    <View style={{ flexDirection: "row", alignItems: "flex-start", gap: 12, flexWrap: "wrap" }}><View style={{ flex: 1, minWidth: 210, gap: 5 }}><Text style={{ color: palette.text, fontSize: 21, fontWeight: "800" }}>Program semesters</Text><Text style={{ color: palette.muted, fontSize: 13, lineHeight: 19 }}>Define which semester numbers belong to each global program.</Text></View>{canEdit && <Pressable accessibilityRole="button" onPress={beginCreate} style={{ minHeight: 42, justifyContent: "center", paddingHorizontal: 15, borderRadius: 9, backgroundColor: palette.action }}><Text style={{ color: "white", fontWeight: "800" }}>Add semester</Text></Pressable>}</View>
    <View style={{ flexDirection: wide ? "row" : "column", gap: 10 }}>{[{ label: "Program semesters", value: rows.length }, { label: "Active", value: rows.filter((item) => item.is_active).length }, { label: "Programs represented", value: new Set(rows.map((item) => String(item.program_id))).size }].map((item) => <View key={item.label} style={{ ...card, flex: 1, padding: 14, gap: 5 }}><Text style={{ color: palette.muted, fontSize: 11, fontWeight: "700" }}>{item.label}</Text><Text style={{ color: palette.text, fontSize: 23, fontWeight: "800" }}>{item.value}</Text></View>)}</View>
    <View style={{ ...card, padding: 12 }}><TextInput value={search} onChangeText={setSearch} placeholder="Search program or semester" placeholderTextColor={palette.muted} style={input} autoCapitalize="none" /><View style={{ flexDirection: "row", gap: 7, flexWrap: "wrap" }}>{[{ label: "All statuses", value: "" }, { label: "Active", value: "active" }, { label: "Inactive", value: "inactive" }].map((item) => { const selected = filter === item.value; return <Pressable key={item.value || "all"} accessibilityRole="button" accessibilityState={{ selected }} onPress={() => setFilter(item.value)} style={{ minHeight: 35, paddingHorizontal: 12, justifyContent: "center", borderRadius: 18, borderWidth: 1, borderColor: selected ? palette.action : palette.border, backgroundColor: selected ? palette.action : palette.background }}><Text style={{ color: selected ? "white" : palette.text, fontSize: 12, fontWeight: "700" }}>{item.label}</Text></Pressable>; })}</View></View>
    {programError ? <Text accessibilityRole="alert" style={{ color: palette.error }}>{programError}</Text> : null}{notice ? <View style={{ ...card, padding: 12, borderColor: palette.success }}><Text style={{ color: palette.text, fontWeight: "700" }}>{notice}</Text></View> : null}
    {filtered.length === 0 ? <View style={card}><Text style={{ color: palette.muted, textAlign: "center" }}>{rows.length ? "No program semesters match these filters." : "No program semesters have been added yet."}</Text></View> : wide ? <View style={{ ...card, padding: 0, overflow: "hidden", gap: 0 }}><View style={{ flexDirection: "row", padding: 13, backgroundColor: palette.brandTint, borderBottomWidth: 1, borderColor: palette.border }}><Text style={{ flex: 2, color: palette.muted, fontSize: 10, fontWeight: "800" }}>PROGRAM</Text><Text style={{ flex: 1, color: palette.muted, fontSize: 10, fontWeight: "800" }}>SEMESTER</Text><Text style={{ flex: 1, color: palette.muted, fontSize: 10, fontWeight: "800" }}>STATUS</Text>{canEdit && <Text style={{ width: 75, color: palette.muted, fontSize: 10, fontWeight: "800" }}>ACTION</Text>}</View>{filtered.map((item, index) => { const program = programMap.get(String(item.program_id)); return <View key={String(item.id ?? index)} style={{ flexDirection: "row", alignItems: "center", padding: 14, borderBottomWidth: index === filtered.length - 1 ? 0 : 1, borderColor: palette.border }}><View style={{ flex: 2, gap: 3 }}><Text style={{ color: palette.text, fontWeight: "800" }}>{String(program?.code ?? "Unknown program")}</Text><Text style={{ color: palette.muted, fontSize: 12 }}>{String(program?.name ?? `Program ${String(item.program_id ?? "")}`)}</Text></View><Text style={{ flex: 1, color: palette.text, fontWeight: "700" }}>Semester {String(item.semester_number ?? "—")}</Text><Text style={{ flex: 1, color: item.is_active ? palette.success : palette.muted, fontSize: 12, fontWeight: "800" }}>{item.is_active ? "Active" : "Inactive"}</Text>{canEdit && <Pressable onPress={() => beginEdit(item)} style={{ width: 75, minHeight: 34, justifyContent: "center", alignItems: "center", borderRadius: 8, backgroundColor: palette.brandTint }}><Text style={{ color: palette.action, fontWeight: "800" }}>Edit</Text></Pressable>}</View>; })}</View> : filtered.map((item, index) => { const program = programMap.get(String(item.program_id)); return <View key={String(item.id ?? index)} style={card}><View style={{ flexDirection: "row", justifyContent: "space-between", gap: 12 }}><View style={{ flex: 1, gap: 4 }}><Text style={{ color: palette.action, fontSize: 12, fontWeight: "800" }}>{String(program?.code ?? "Unknown program")}</Text><Text style={{ color: palette.text, fontSize: 16, fontWeight: "700" }}>{String(program?.name ?? `Program ${String(item.program_id ?? "")}`)}</Text></View><Text style={{ color: item.is_active ? palette.success : palette.muted, fontSize: 11, fontWeight: "800" }}>{item.is_active ? "Active" : "Inactive"}</Text></View><View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center", borderTopWidth: 1, borderColor: palette.border, paddingTop: 10 }}><Text style={{ color: palette.text, fontWeight: "700" }}>Semester {String(item.semester_number ?? "—")}</Text>{canEdit && <Pressable onPress={() => beginEdit(item)} style={{ minHeight: 36, justifyContent: "center", paddingHorizontal: 12, borderRadius: 8, backgroundColor: palette.brandTint }}><Text style={{ color: palette.action, fontWeight: "800" }}>Edit</Text></Pressable>}</View></View>; })}
    <Modal visible={open} transparent animationType="fade" onRequestClose={() => setOpen(false)}><View style={{ flex: 1, justifyContent: wide ? "center" : "flex-end", alignItems: "center", padding: wide ? 24 : 0, backgroundColor: "#07182799" }}><Pressable accessibilityRole="button" accessibilityLabel="Close program semester dialog" onPress={() => setOpen(false)} style={{ position: "absolute", top: 0, right: 0, bottom: 0, left: 0 }} /><View style={{ width: "100%", maxWidth: 520, maxHeight: "90%", padding: 20, paddingBottom: wide ? 20 : 30, gap: 13, backgroundColor: palette.surface, borderColor: palette.border, borderWidth: 1, borderTopLeftRadius: 18, borderTopRightRadius: 18, borderBottomLeftRadius: wide ? 18 : 0, borderBottomRightRadius: wide ? 18 : 0 }}><View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "flex-start" }}><View style={{ flex: 1, gap: 4 }}><Text style={{ color: palette.text, fontSize: 20, fontWeight: "800" }}>{editing ? "Edit program semester" : "Add program semester"}</Text><Text style={{ color: palette.muted, fontSize: 12 }}>Choose a program by code or name.</Text></View><Pressable accessibilityRole="button" accessibilityLabel="Close dialog" onPress={() => setOpen(false)} style={{ minWidth: 40, minHeight: 40, alignItems: "center", justifyContent: "center", borderRadius: 9, backgroundColor: palette.background }}><Text style={{ color: palette.text, fontSize: 20 }}>×</Text></Pressable></View><TextInput value={programQuery} onChangeText={(value) => { setProgramQuery(value); setProgramId(""); }} placeholder="Search and select program" placeholderTextColor={palette.muted} style={input} autoCapitalize="none" />{!programId && <ScrollView keyboardShouldPersistTaps="handled" style={{ maxHeight: 180, borderWidth: 1, borderColor: palette.border, borderRadius: 10 }}>{visiblePrograms.map((program) => <Pressable key={String(program.id)} onPress={() => { setProgramId(String(program.id)); setProgramQuery(`${String(program.code ?? "")} · ${String(program.name ?? "")}`); }} style={{ minHeight: 46, justifyContent: "center", paddingHorizontal: 12, borderBottomWidth: 1, borderColor: palette.border }}><Text style={{ color: palette.text, fontWeight: "700" }}>{String(program.code ?? "—")} · {String(program.name ?? "—")}</Text></Pressable>)}{visiblePrograms.length === 0 && <Text style={{ color: palette.muted, padding: 12 }}>No matching programs.</Text>}</ScrollView>}{editing ? <TextInput value={semester} onChangeText={setSemester} placeholder="Semester number" placeholderTextColor={palette.muted} style={input} keyboardType="number-pad" /> : programId && <View style={{ gap: 8 }}><Text style={{ color: palette.text, fontSize: 12, fontWeight: "700" }}>Select semesters</Text><View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}>{Array.from({ length: 10 }, (_, index) => index + 1).map((number) => { const configured = configuredSet.has(number); const selected = selectedSemesters.includes(number); return <Pressable key={number} disabled={configured} accessibilityRole="checkbox" accessibilityState={{ checked: configured || selected, disabled: configured }} onPress={() => setSelectedSemesters((current) => selected ? current.filter((value) => value !== number) : [...current, number].sort((a, b) => a - b))} style={{ minWidth: 78, minHeight: 40, alignItems: "center", justifyContent: "center", borderRadius: 9, borderWidth: 1, borderColor: configured || selected ? palette.action : palette.border, backgroundColor: configured ? palette.brandTint : selected ? palette.action : palette.background, opacity: configured ? 0.72 : 1 }}><Text style={{ color: selected ? "white" : configured ? palette.action : palette.text, fontSize: 12, fontWeight: "700" }}>{`Sem ${number}${configured ? " · added" : ""}`}</Text></Pressable>; })}</View>{selectedSemesters.length ? <Text style={{ color: palette.muted, fontSize: 12 }}>{selectedSemesters.length} selected</Text> : null}</View>}{editing && <View style={{ flexDirection: "row", gap: 8 }}>{[{ label: "Active", value: true }, { label: "Inactive", value: false }].map((option) => { const selected = active === option.value; return <Pressable key={option.label} onPress={() => setActive(option.value)} style={{ minHeight: 40, justifyContent: "center", paddingHorizontal: 13, borderRadius: 9, borderWidth: 1, borderColor: selected ? palette.action : palette.border, backgroundColor: selected ? palette.brandTint : palette.background }}><Text style={{ color: selected ? palette.action : palette.text, fontWeight: "700" }}>{option.label}</Text></Pressable>; })}</View>}{error ? <Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text> : null}<View style={{ flexDirection: "row", justifyContent: "flex-end", gap: 9 }}><Pressable onPress={() => setOpen(false)} style={{ minHeight: 42, justifyContent: "center", paddingHorizontal: 14, borderRadius: 8, backgroundColor: palette.brandTint }}><Text style={{ color: palette.text, fontWeight: "700" }}>Cancel</Text></Pressable><Pressable disabled={saving || !programId || (editing ? !semester || Number(semester) < 1 : selectedSemesters.length === 0)} onPress={() => void save()} style={{ minHeight: 42, justifyContent: "center", paddingHorizontal: 14, borderRadius: 8, backgroundColor: palette.action, opacity: saving || !programId || (editing ? !semester || Number(semester) < 1 : selectedSemesters.length === 0) ? 0.6 : 1 }}><Text style={{ color: "white", fontWeight: "800" }}>{saving ? "Saving…" : editing ? "Save changes" : `Add ${selectedSemesters.length} semester${selectedSemesters.length === 1 ? "" : "s"}` }</Text></Pressable></View></View></View></Modal>
  </View>;
}

function ProgramUsagePanel({ rows, wide, canEdit, palette, onSaved }: { rows: Row[]; wide: boolean; canEdit: boolean; palette: ReturnType<typeof useAppTheme>["palette"]; onSaved: () => void }) {
  const [usage, setUsage] = useState<Record<string, ProgramUsage[]>>({});
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [addOpen, setAddOpen] = useState(false);
  const [form, setForm] = useState({ code: "", name: "" });
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState("");
  useEffect(() => {
    let current = true;
    async function loadUsage() {
      setLoading(true); setLoadError("");
      try {
        const termPage = await apiData<Page<Row>>("/terms?page=1&page_size=100");
        const allUsage = await Promise.all(termPage.results.map(async (term) => {
          const id = String(term.id);
          const firstPage = await apiData<Page<Row>>(`/term-placements?term_id=${encodeURIComponent(id)}&page=1&page_size=100`);
          const placements = [...firstPage.results];
          const pageCount = Math.ceil(firstPage.page.total / 100);
          for (let page = 2; page <= pageCount; page += 1) {
            const nextPage = await apiData<Page<Row>>(`/term-placements?term_id=${encodeURIComponent(id)}&page=${page}&page_size=100`);
            placements.push(...nextPage.results);
          }
          const counts = new Map<string, number>();
          for (const placement of placements) {
            if (placement.state === "active") {
              const programId = String(placement.program_id ?? "");
              if (programId) counts.set(programId, (counts.get(programId) ?? 0) + 1);
            }
          }
          const year = String(term.academic_year_label ?? term.academic_year_name ?? "Academic year");
          const label = `${year} · Term ${String(term.term_number ?? "—")}`;
          return [...counts.entries()].map(([programId, count]) => ({ programId, item: { termId: id, label, count } }));
        }));
        const next: Record<string, ProgramUsage[]> = {};
        for (const termUsage of allUsage) for (const { programId, item } of termUsage) (next[programId] ??= []).push(item);
        if (current) setUsage(next);
      } catch (error) {
        if (current) setLoadError(error instanceof Error ? error.message : "Could not load term placement usage.");
      } finally { if (current) setLoading(false); }
    }
    void loadUsage();
    return () => { current = false; };
  }, []);
  const filtered = useMemo(() => rows.filter((item) => {
    const query = search.trim().toLowerCase();
    const matches = !query || `${String(item.code ?? "")} ${String(item.name ?? "")}`.toLowerCase().includes(query);
    return matches && (!status || (status === "active" ? item.is_active === true : item.is_active === false));
  }).sort((a, b) => String(a.code ?? "").localeCompare(String(b.code ?? ""))), [rows, search, status]);
  const totalActivePlacements = Object.values(usage).flat().reduce((sum, item) => sum + item.count, 0);
  const card = { backgroundColor: palette.surface, borderColor: palette.border, borderWidth: 1, borderRadius: 14, padding: 16, gap: 12 } as const;
  const input = { minHeight: 44, borderColor: palette.border, borderWidth: 1, borderRadius: 10, paddingHorizontal: 12, color: palette.text, backgroundColor: palette.background } as const;
  const statusColor = (active: unknown) => active ? palette.success : palette.muted;
  async function saveProgram() {
    setSaving(true); setSaveError("");
    try {
      const response = await apiRequest("/programs", { method: "POST", body: JSON.stringify({ ...form, is_active: true }), headers: { "Idempotency-Key": idempotencyKey("program-create") } });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload?.error?.detail ?? `Could not create program (${response.status}).`);
      setAddOpen(false); setForm({ code: "", name: "" }); onSaved();
    } catch (error) { setSaveError(error instanceof Error ? error.message : "Could not create program."); }
    finally { setSaving(false); }
  }
  return <View style={{ gap: 14 }}>
    <View style={{ flexDirection: "row", alignItems: "flex-start", gap: 12, flexWrap: "wrap" }}><View style={{ flex: 1, minWidth: 210, gap: 5 }}><Text style={{ color: palette.text, fontSize: 21, fontWeight: "800" }}>Program catalog</Text><Text style={{ color: palette.muted, fontSize: 13, lineHeight: 19 }}>Programs are reusable across academic years. Term usage below is derived from active student placements.</Text></View>{canEdit && <Pressable accessibilityRole="button" onPress={() => { setForm({ code: "", name: "" }); setSaveError(""); setAddOpen(true); }} style={{ minHeight: 42, justifyContent: "center", paddingHorizontal: 15, borderRadius: 9, backgroundColor: palette.action }}><Text style={{ color: "white", fontWeight: "800" }}>Add program</Text></Pressable>}</View>
    <View style={{ flexDirection: wide ? "row" : "column", gap: 10 }}>
      {[{ label: "Programs", value: rows.length }, { label: "Active programs", value: rows.filter((row) => row.is_active).length }, { label: "Active placements", value: totalActivePlacements }].map((item) => <View key={item.label} style={{ ...card, flex: 1, padding: 14, gap: 5 }}><Text style={{ color: palette.muted, fontSize: 11, fontWeight: "700" }}>{item.label}</Text><Text style={{ color: palette.text, fontSize: 23, fontWeight: "800" }}>{item.value}</Text></View>)}
    </View>
    <View style={{ ...card, padding: 12 }}><TextInput value={search} onChangeText={setSearch} placeholder="Search program code or name" placeholderTextColor={palette.muted} style={input} autoCapitalize="none" /><View style={{ flexDirection: "row", gap: 7, flexWrap: "wrap" }}>{[{ label: "All statuses", value: "" }, { label: "Active", value: "active" }, { label: "Inactive", value: "inactive" }].map((option) => { const selected = status === option.value; return <Pressable key={option.value || "all"} accessibilityRole="button" accessibilityState={{ selected }} onPress={() => setStatus(option.value)} style={{ minHeight: 35, paddingHorizontal: 12, justifyContent: "center", borderRadius: 18, borderWidth: 1, borderColor: selected ? palette.action : palette.border, backgroundColor: selected ? palette.action : palette.background }}><Text style={{ color: selected ? "white" : palette.text, fontSize: 12, fontWeight: "700" }}>{option.label}</Text></Pressable>; })}</View></View>
    {loadError ? <Text accessibilityRole="alert" style={{ color: palette.error }}>{loadError}</Text> : null}
    {loading ? <View style={{ padding: 22, alignItems: "center" }}><ActivityIndicator color={palette.action} /><Text style={{ color: palette.muted, marginTop: 8 }}>Loading term usage…</Text></View> : null}
    {!loading && filtered.length === 0 ? <View style={card}><Text style={{ color: palette.muted, textAlign: "center" }}>{rows.length ? "No programs match these filters." : "No programs have been added yet."}</Text></View> : null}
    {!loading && wide && filtered.length > 0 ? <View style={{ ...card, padding: 0, overflow: "hidden", gap: 0 }}><View style={{ flexDirection: "row", padding: 13, backgroundColor: palette.brandTint, borderBottomWidth: 1, borderColor: palette.border }}><Text style={{ flex: 1, color: palette.muted, fontSize: 10, fontWeight: "800" }}>PROGRAM</Text><Text style={{ width: 100, color: palette.muted, fontSize: 10, fontWeight: "800" }}>STATUS</Text><Text style={{ flex: 1.5, color: palette.muted, fontSize: 10, fontWeight: "800" }}>TERM USAGE · ACTIVE PLACEMENTS</Text></View>{filtered.map((program, index) => { const items = usage[String(program.id)] ?? []; return <View key={String(program.id ?? index)} style={{ flexDirection: "row", alignItems: "center", padding: 14, borderBottomWidth: index === filtered.length - 1 ? 0 : 1, borderColor: palette.border }}><View style={{ flex: 1, gap: 3 }}><Text style={{ color: palette.text, fontWeight: "800" }}>{String(program.code ?? "—")}</Text><Text style={{ color: palette.muted, fontSize: 12 }}>{String(program.name ?? "—")}</Text></View><Text style={{ width: 100, color: statusColor(program.is_active), fontSize: 12, fontWeight: "700" }}>{program.is_active ? "Active" : "Inactive"}</Text><View style={{ flex: 1.5, gap: 5 }}>{items.length ? items.map((item) => <Text key={item.termId} style={{ color: palette.text, fontSize: 12 }}>{item.label}  <Text style={{ color: palette.action, fontWeight: "800" }}>{item.count}</Text></Text>) : <Text style={{ color: palette.muted, fontSize: 12 }}>No active term placements yet</Text>}</View></View>; })}</View> : null}
    {!loading && !wide && filtered.map((program, index) => { const items = usage[String(program.id)] ?? []; return <View key={String(program.id ?? index)} style={card}><View style={{ flexDirection: "row", justifyContent: "space-between", gap: 12 }}><View style={{ flex: 1, gap: 4 }}><Text style={{ color: palette.action, fontSize: 12, fontWeight: "800" }}>{String(program.code ?? "—")}</Text><Text style={{ color: palette.text, fontSize: 16, fontWeight: "700" }}>{String(program.name ?? "—")}</Text></View><Text style={{ color: statusColor(program.is_active), fontSize: 11, fontWeight: "800" }}>{program.is_active ? "Active" : "Inactive"}</Text></View><View style={{ borderTopWidth: 1, borderColor: palette.border, paddingTop: 10, gap: 7 }}><Text style={{ color: palette.muted, fontSize: 10, fontWeight: "800" }}>TERM USAGE · ACTIVE PLACEMENTS</Text>{items.length ? items.map((item) => <View key={item.termId} style={{ flexDirection: "row", justifyContent: "space-between", gap: 10 }}><Text style={{ color: palette.text, flex: 1, fontSize: 12 }}>{item.label}</Text><Text style={{ color: palette.action, fontWeight: "800" }}>{item.count}</Text></View>) : <Text style={{ color: palette.muted, fontSize: 12 }}>No active term placements yet</Text>}</View></View>; })}
    <Modal visible={addOpen} transparent animationType="fade" onRequestClose={() => setAddOpen(false)}><View style={{ flex: 1, justifyContent: wide ? "center" : "flex-end", alignItems: "center", padding: wide ? 24 : 0, backgroundColor: "#07182799" }}><Pressable accessibilityRole="button" accessibilityLabel="Close add program dialog" onPress={() => setAddOpen(false)} style={{ position: "absolute", top: 0, right: 0, bottom: 0, left: 0 }} /><View style={{ width: "100%", maxWidth: 500, padding: 20, paddingBottom: wide ? 20 : 30, gap: 13, backgroundColor: palette.surface, borderColor: palette.border, borderWidth: 1, borderTopLeftRadius: 18, borderTopRightRadius: 18, borderBottomLeftRadius: wide ? 18 : 0, borderBottomRightRadius: wide ? 18 : 0 }}><View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "flex-start" }}><View style={{ flex: 1, gap: 4 }}><Text style={{ color: palette.text, fontSize: 20, fontWeight: "800" }}>Add program</Text><Text style={{ color: palette.muted, fontSize: 12 }}>Create a reusable program in the global catalog.</Text></View><Pressable accessibilityRole="button" accessibilityLabel="Close add program" onPress={() => setAddOpen(false)} style={{ minWidth: 40, minHeight: 40, alignItems: "center", justifyContent: "center", borderRadius: 9, backgroundColor: palette.background }}><Text style={{ color: palette.text, fontSize: 20 }}>×</Text></Pressable></View><TextInput value={form.code} onChangeText={(code) => setForm((value) => ({ ...value, code }))} placeholder="Program code" placeholderTextColor={palette.muted} style={input} autoCapitalize="characters" /><TextInput value={form.name} onChangeText={(name) => setForm((value) => ({ ...value, name }))} placeholder="Program name" placeholderTextColor={palette.muted} style={input} />{saveError ? <Text accessibilityRole="alert" style={{ color: palette.error }}>{saveError}</Text> : null}<View style={{ flexDirection: "row", justifyContent: "flex-end", gap: 9 }}><Pressable onPress={() => setAddOpen(false)} style={{ minHeight: 42, justifyContent: "center", paddingHorizontal: 14, borderRadius: 8, backgroundColor: palette.brandTint }}><Text style={{ color: palette.text, fontWeight: "700" }}>Cancel</Text></Pressable><Pressable disabled={saving || !form.code.trim() || !form.name.trim()} onPress={() => void saveProgram()} style={{ minHeight: 42, justifyContent: "center", paddingHorizontal: 14, borderRadius: 8, backgroundColor: palette.action, opacity: saving || !form.code.trim() || !form.name.trim() ? 0.6 : 1 }}><Text style={{ color: "white", fontWeight: "800" }}>{saving ? "Saving…" : "Save program"}</Text></Pressable></View></View></View></Modal>
  </View>;
}

type AcademicYearValues = { label: string; start_date: string; end_date: string; state: string };

type AcademicYearsPanelProps = { rows: Row[]; wide: boolean; canEdit: boolean; palette: ReturnType<typeof useAppTheme>["palette"]; onSaved: () => void };

function AcademicYearsPanel({ rows, wide, canEdit, palette, onSaved }: AcademicYearsPanelProps) {
  const [editing, setEditing] = useState<Row | null>(null);
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [stateFilter, setStateFilter] = useState("");
  const [form, setForm] = useState<AcademicYearValues>({ label: "", start_date: "", end_date: "", state: "draft" });
  const input = { minHeight: 44, borderColor: palette.border, borderWidth: 1, borderRadius: 8, paddingHorizontal: 11, color: palette.text, backgroundColor: palette.background } as const;
  const sorted = useMemo(() => [...rows].sort((a, b) => String(b.start_date ?? "").localeCompare(String(a.start_date ?? ""))), [rows]);
  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase();
    return sorted.filter((item) => (!query || String(item.label ?? "").toLowerCase().includes(query)) && (!stateFilter || item.state === stateFilter));
  }, [sorted, search, stateFilter]);
  const counts = { active: rows.filter((item) => item.state === "active").length, draft: rows.filter((item) => item.state === "draft").length, archived: rows.filter((item) => item.state === "archived").length };
  const card = { backgroundColor: palette.surface, borderColor: palette.border, borderWidth: 1, borderRadius: 13, padding: 16, gap: 12 } as const;
  const statusColor = (state: unknown) => state === "active" ? palette.success : state === "archived" ? palette.muted : palette.action;
  const dateText = (raw: unknown) => {
    const value = String(raw ?? "");
    const date = new Date(`${value}T12:00:00`);
    return Number.isNaN(date.getTime()) ? value : date.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
  };
  function startCreate() { setEditing(null); setForm({ label: "", start_date: "", end_date: "", state: "draft" }); setError(""); setOpen(true); }
  function startEdit(item: Row) { setEditing(item); setForm({ label: String(item.label ?? ""), start_date: String(item.start_date ?? ""), end_date: String(item.end_date ?? ""), state: String(item.state ?? "draft") }); setError(""); setOpen(true); }
  async function save() {
    setError(""); setBusy(true);
    try {
      const response = await apiRequest(editing ? `/academic-years/${encodeURIComponent(String(editing.id))}` : "/academic-years", {
        method: editing ? "PATCH" : "POST", body: JSON.stringify(form),
        headers: editing ? { "If-Match": `"${String(editing.revision)}"` } : { "Idempotency-Key": idempotencyKey("academic-year-create") },
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload?.error?.detail ?? `Save failed (${response.status}).`);
      setOpen(false); setEditing(null); onSaved();
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Could not save the academic year."); }
    finally { setBusy(false); }
  }
  const statuses = [{ label: "All", value: "" }, { label: "Draft", value: "draft" }, { label: "Active", value: "active" }, { label: "Archived", value: "archived" }];
  return <View style={{ gap: 18 }}>
    <View style={{ flexDirection: "row", alignItems: "flex-start", justifyContent: "space-between", flexWrap: "wrap", gap: 12 }}><View style={{ flex: 1, minWidth: 220, gap: 4 }}><Text style={{ color: palette.text, fontSize: 21, fontWeight: "800" }}>Academic years</Text><Text style={{ color: palette.muted, fontSize: 12 }}>Set the university year boundaries and manage their lifecycle.</Text></View>{canEdit && <Pressable accessibilityRole="button" onPress={startCreate} style={{ minHeight: 44, justifyContent: "center", alignItems: "center", paddingHorizontal: 16, borderRadius: 9, backgroundColor: palette.action }}><Text style={{ color: "white", fontWeight: "800" }}>＋  Add academic year</Text></Pressable>}</View>
    <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 10 }}>{[{ label: "Total years", value: rows.length, color: palette.text }, { label: "Active", value: counts.active, color: palette.success }, { label: "Draft", value: counts.draft, color: palette.action }, { label: "Archived", value: counts.archived, color: palette.muted }].map((item) => <View key={item.label} style={{ flexGrow: 1, flexBasis: wide ? 150 : 125, padding: 14, gap: 4, borderWidth: 1, borderColor: palette.border, borderRadius: 12, backgroundColor: palette.surface }}><Text style={{ color: palette.muted, fontSize: 11, fontWeight: "600" }}>{item.label}</Text><Text style={{ color: item.color, fontSize: 22, fontWeight: "800" }}>{item.value}</Text></View>)}</View>
    <View style={{ flexDirection: wide ? "row" : "column", alignItems: wide ? "center" : "stretch", gap: 10, padding: 12, borderWidth: 1, borderColor: palette.border, borderRadius: 12, backgroundColor: palette.surface }}><View style={{ flex: 1, minHeight: 44, flexDirection: "row", alignItems: "center", gap: 8, paddingHorizontal: 11, borderWidth: 1, borderColor: search ? palette.action : palette.border, borderRadius: 8, backgroundColor: palette.background }}><Text style={{ color: palette.muted, fontSize: 19 }}>⌕</Text><TextInput accessibilityLabel="Search academic years" value={search} onChangeText={setSearch} placeholder="Search year label" placeholderTextColor={palette.muted} style={{ flex: 1, color: palette.text, minHeight: 42 }} />{search ? <Pressable accessibilityRole="button" onPress={() => setSearch("")}><Text style={{ color: palette.action, fontSize: 18 }}>×</Text></Pressable> : null}</View><View style={{ flexDirection: "row", flexWrap: "wrap", gap: 6 }}>{statuses.map((item) => { const selected = stateFilter === item.value; return <Pressable key={item.value || "all"} accessibilityRole="button" accessibilityState={{ selected }} onPress={() => setStateFilter(item.value)} style={{ minHeight: 34, paddingHorizontal: 12, justifyContent: "center", borderRadius: 18, borderWidth: 1, borderColor: selected ? palette.action : palette.border, backgroundColor: selected ? palette.action : palette.background }}><Text style={{ color: selected ? "white" : palette.text, fontSize: 11, fontWeight: "700" }}>{item.label}</Text></Pressable>; })}</View></View>
    {filtered.length === 0 ? <View style={{ ...card, alignItems: "center", paddingVertical: 26 }}><Text style={{ color: palette.muted }}>{rows.length ? "No academic years match these filters." : "No academic years have been set up yet."}</Text></View> : wide ? <View style={{ ...card, padding: 0, overflow: "hidden", gap: 0 }}><View style={{ flexDirection: "row", paddingHorizontal: 16, paddingVertical: 11, backgroundColor: palette.brandTint }}>{["Academic year", "Date range", "Status", ...(canEdit ? ["Actions"] : [])].map((label) => <Text key={label} style={{ flex: label === "Academic year" ? 1.2 : label === "Date range" ? 1.8 : 0.8, color: palette.muted, fontSize: 10, fontWeight: "800", textTransform: "uppercase" }}>{label}</Text>)}</View>{filtered.map((item) => <View key={String(item.id)} style={{ flexDirection: "row", alignItems: "center", paddingHorizontal: 16, paddingVertical: 14, borderTopWidth: 1, borderColor: palette.border }}><Text style={{ flex: 1.2, color: palette.text, fontSize: 14, fontWeight: "800" }}>{String(item.label)}</Text><View style={{ flex: 1.8, gap: 3 }}><Text style={{ color: palette.text, fontSize: 12 }}>{dateText(item.start_date)} – {dateText(item.end_date)}</Text><Text style={{ color: palette.muted, fontSize: 10 }}>Start and end dates</Text></View><View style={{ flex: 0.8 }}><Text style={{ color: statusColor(item.state), fontSize: 11, fontWeight: "800", textTransform: "capitalize" }}>●  {String(item.state)}</Text></View>{canEdit && <Pressable accessibilityRole="button" onPress={() => startEdit(item)} style={{ flex: 0.8 }}><Text style={{ color: palette.action, fontSize: 12, fontWeight: "800" }}>Edit</Text></Pressable>}</View>)}</View> : <View style={{ gap: 10 }}>{filtered.map((item) => <View key={String(item.id)} style={card}><View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "flex-start", gap: 10 }}><View style={{ flex: 1, gap: 4 }}><Text style={{ color: palette.text, fontSize: 16, fontWeight: "800" }}>{String(item.label)}</Text><Text style={{ color: palette.muted, fontSize: 11 }}>Academic year</Text></View><View style={{ paddingHorizontal: 10, paddingVertical: 5, borderRadius: 16, backgroundColor: `${statusColor(item.state)}18` }}><Text style={{ color: statusColor(item.state), fontSize: 10, fontWeight: "800", textTransform: "capitalize" }}>{String(item.state)}</Text></View></View><View style={{ height: 1, backgroundColor: palette.border }} /><View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}><View style={{ flex: 1 }}><Text style={{ color: palette.muted, fontSize: 10, fontWeight: "700" }}>START DATE</Text><Text style={{ color: palette.text, fontSize: 13, fontWeight: "600" }}>{dateText(item.start_date)}</Text></View><Text style={{ color: palette.muted }}>→</Text><View style={{ flex: 1 }}><Text style={{ color: palette.muted, fontSize: 10, fontWeight: "700" }}>END DATE</Text><Text style={{ color: palette.text, fontSize: 13, fontWeight: "600" }}>{dateText(item.end_date)}</Text></View></View>{canEdit && <Pressable accessibilityRole="button" onPress={() => startEdit(item)} style={{ alignSelf: "flex-start", minHeight: 36, justifyContent: "center", paddingHorizontal: 12, borderRadius: 8, backgroundColor: palette.brandTint }}><Text style={{ color: palette.action, fontSize: 12, fontWeight: "800" }}>Edit year</Text></Pressable>}</View>)}</View>}
    {canEdit && <Modal transparent visible={open} animationType={wide ? "fade" : "slide"} onRequestClose={() => setOpen(false)}><View style={{ flex: 1, justifyContent: wide ? "center" : "flex-end", alignItems: "center", padding: wide ? 24 : 0, backgroundColor: "#07182799" }}><Pressable onPress={() => setOpen(false)} style={{ position: "absolute", top: 0, right: 0, bottom: 0, left: 0 }} /><View style={{ width: "100%", maxWidth: 560, padding: wide ? 24 : 20, paddingBottom: wide ? 24 : 30, gap: 14, backgroundColor: palette.surface, borderWidth: 1, borderColor: palette.border, borderTopLeftRadius: 18, borderTopRightRadius: 18, borderBottomLeftRadius: wide ? 18 : 0, borderBottomRightRadius: wide ? 18 : 0 }}><View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "flex-start", gap: 12 }}><View style={{ flex: 1, gap: 3 }}><Text style={{ color: palette.text, fontSize: 20, fontWeight: "800" }}>{editing ? "Edit academic year" : "Add academic year"}</Text><Text style={{ color: palette.muted, fontSize: 12 }}>Choose the beginning and ending dates.</Text></View><Pressable accessibilityRole="button" accessibilityLabel="Close academic year form" onPress={() => setOpen(false)} style={{ width: 40, height: 40, alignItems: "center", justifyContent: "center", borderRadius: 9, backgroundColor: palette.background }}><Text style={{ color: palette.text, fontSize: 20 }}>×</Text></Pressable></View><TextInput style={input} placeholder="Year label (e.g. 2026-2027)" placeholderTextColor={palette.muted} value={form.label} onChangeText={(value) => setForm({ ...form, label: value })} /><DatePickerField label="Academic year start date" kind="date" value={form.start_date} onChange={(value) => setForm({ ...form, start_date: value })} palette={palette} disabled={busy} /><DatePickerField label="Academic year end date" kind="date" value={form.end_date} onChange={(value) => setForm({ ...form, end_date: value })} palette={palette} disabled={busy} /><View style={{ gap: 7 }}><Text style={{ color: palette.text, fontSize: 12, fontWeight: "700" }}>Status</Text><View style={{ flexDirection: "row", flexWrap: "wrap", gap: 7 }}>{["draft", "active", "archived"].map((value) => { const selected = form.state === value; return <Pressable key={value} accessibilityRole="button" accessibilityState={{ selected }} onPress={() => setForm({ ...form, state: value })} style={{ minHeight: 36, paddingHorizontal: 12, justifyContent: "center", borderRadius: 18, borderWidth: 1, borderColor: selected ? palette.action : palette.border, backgroundColor: selected ? palette.brandTint : palette.background }}><Text style={{ color: selected ? palette.action : palette.text, fontSize: 11, fontWeight: "800", textTransform: "capitalize" }}>{value}</Text></Pressable>; })}</View></View>{error ? <Text accessibilityRole="alert" style={{ color: palette.error, fontSize: 12 }}>{error}</Text> : null}<View style={{ flexDirection: "row", justifyContent: "flex-end", gap: 8 }}><Pressable onPress={() => setOpen(false)} style={{ minHeight: 42, paddingHorizontal: 14, alignItems: "center", justifyContent: "center", borderRadius: 8, backgroundColor: palette.brandTint }}><Text style={{ color: palette.text, fontWeight: "700" }}>Cancel</Text></Pressable><Pressable disabled={busy} onPress={() => void save()} style={{ minHeight: 42, paddingHorizontal: 16, alignItems: "center", justifyContent: "center", borderRadius: 8, backgroundColor: palette.action, opacity: busy ? 0.6 : 1 }}><Text style={{ color: "white", fontWeight: "800" }}>{busy ? "Saving…" : editing ? "Save changes" : "Create year"}</Text></Pressable></View></View></View></Modal>}
  </View>;
}

type SearchYearProps = { years: Row[]; value: string; onChange: (id: string) => void; palette: ReturnType<typeof useAppTheme>["palette"]; allowAll?: boolean };

function SearchableAcademicYearSelect({ years, value, onChange, palette, allowAll = false }: SearchYearProps) {
  const [expanded, setExpanded] = useState(false);
  const [query, setQuery] = useState("");
  const selectedYear = years.find((year) => String(year.id) === value);
  const matches = years.filter((year) => `${String(year.label ?? "")} ${String(year.start_date ?? "")} ${String(year.end_date ?? "")}`.toLowerCase().includes(query.trim().toLowerCase()));
  return <View style={{ gap: 7 }}>
    <Pressable accessibilityRole="button" accessibilityState={{ expanded }} onPress={() => { setExpanded((current) => !current); setQuery(""); }} style={{ minHeight: 46, flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 10, paddingHorizontal: 12, borderWidth: 1, borderColor: expanded ? palette.action : palette.border, borderRadius: 9, backgroundColor: palette.background }}><View style={{ flex: 1, gap: 2 }}><Text style={{ color: palette.muted, fontSize: 10, fontWeight: "700" }}>{allowAll ? "ACADEMIC YEAR FILTER" : "ACADEMIC YEAR"}</Text><Text numberOfLines={1} style={{ color: palette.text, fontSize: 13, fontWeight: "700" }}>{allowAll && !value ? "All academic years" : String(selectedYear?.label ?? "Choose an academic year")}</Text></View><Text style={{ color: palette.action, fontSize: 16, fontWeight: "800" }}>{expanded ? "⌃" : "⌄"}</Text></Pressable>
    {expanded && <View style={{ padding: 8, gap: 7, borderWidth: 1, borderColor: palette.border, borderRadius: 10, backgroundColor: palette.surface }}><View style={{ minHeight: 40, flexDirection: "row", alignItems: "center", gap: 7, paddingHorizontal: 9, borderRadius: 7, borderWidth: 1, borderColor: palette.border, backgroundColor: palette.background }}><Text style={{ color: palette.muted }}>⌕</Text><TextInput autoFocus accessibilityLabel="Search academic years" placeholder="Search academic year" placeholderTextColor={palette.muted} value={query} onChangeText={setQuery} style={{ flex: 1, minHeight: 38, color: palette.text }} /></View><ScrollView keyboardShouldPersistTaps="handled" style={{ maxHeight: 220 }} contentContainerStyle={{ gap: 4 }}>{allowAll && <Pressable onPress={() => { onChange(""); setExpanded(false); }} style={{ minHeight: 40, justifyContent: "center", paddingHorizontal: 10, borderRadius: 7, backgroundColor: value === "" ? palette.brandTint : "transparent" }}><Text style={{ color: value === "" ? palette.action : palette.text, fontSize: 12, fontWeight: "700" }}>All academic years</Text></Pressable>}{matches.map((year) => { const id = String(year.id); const selected = id === value; return <Pressable key={id} accessibilityRole="button" accessibilityState={{ selected }} onPress={() => { onChange(id); setExpanded(false); }} style={{ minHeight: 44, justifyContent: "center", paddingHorizontal: 10, borderRadius: 7, backgroundColor: selected ? palette.brandTint : "transparent" }}><Text style={{ color: selected ? palette.action : palette.text, fontSize: 12, fontWeight: "700" }}>{String(year.label ?? `Academic year ${id}`)}</Text><Text style={{ color: palette.muted, fontSize: 10, marginTop: 2 }}>{String(year.start_date ?? "")} – {String(year.end_date ?? "")}</Text></Pressable>; })}{matches.length === 0 && <Text style={{ color: palette.muted, padding: 10, fontSize: 12 }}>No matching academic years.</Text>}</ScrollView></View>}
  </View>;
}

type TermsPanelProps = { rows: Row[]; wide: boolean; canEdit: boolean; palette: ReturnType<typeof useAppTheme>["palette"]; onSaved: () => void };

function TermsPanel({ rows, wide, canEdit, palette, onSaved }: TermsPanelProps) {
  const [years, setYears] = useState<Row[]>([]);
  const [editing, setEditing] = useState<Row | null>(null);
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [yearFilter, setYearFilter] = useState("");
  const [stateFilter, setStateFilter] = useState("");
  const [form, setForm] = useState({ academic_year_id: "", term_number: "1", start_date: "", end_date: "", state: "draft" });
  useEffect(() => { void apiData<Page<Row>>("/academic-years?page=1&page_size=100").then((page) => setYears(page.results)).catch((caught) => setError(caught instanceof Error ? caught.message : "Could not load academic years.")); }, []);
  const yearById = useMemo(() => new Map(years.map((year) => [String(year.id), year])), [years]);
  const sorted = useMemo(() => [...rows].sort((a, b) => String(yearById.get(String(b.academic_year_id))?.start_date ?? "").localeCompare(String(yearById.get(String(a.academic_year_id))?.start_date ?? "")) || Number(b.term_number ?? 0) - Number(a.term_number ?? 0)), [rows, yearById]);
  const filtered = useMemo(() => { const query = search.trim().toLowerCase(); return sorted.filter((item) => { const year = yearById.get(String(item.academic_year_id)); return (!query || `${String(year?.label ?? "")} term ${String(item.term_number ?? "")}`.toLowerCase().includes(query)) && (!yearFilter || String(item.academic_year_id) === yearFilter) && (!stateFilter || item.state === stateFilter); }); }, [sorted, search, yearFilter, stateFilter, yearById]);
  const counts = { active: rows.filter((item) => item.state === "active").length, draft: rows.filter((item) => item.state === "draft").length, archived: rows.filter((item) => item.state === "archived").length };
  const card = { backgroundColor: palette.surface, borderColor: palette.border, borderWidth: 1, borderRadius: 13, padding: 16, gap: 12 } as const;
  const dateText = (raw: unknown) => { const value = String(raw ?? ""); const date = new Date(`${value}T12:00:00`); return Number.isNaN(date.getTime()) ? value : date.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" }); };
  const statusColor = (state: unknown) => state === "active" ? palette.success : state === "archived" ? palette.muted : palette.action;
  function startCreate() { setEditing(null); setForm({ academic_year_id: "", term_number: "1", start_date: "", end_date: "", state: "draft" }); setError(""); setOpen(true); }
  function startEdit(item: Row) { setEditing(item); setForm({ academic_year_id: String(item.academic_year_id), term_number: String(item.term_number), start_date: String(item.start_date), end_date: String(item.end_date), state: String(item.state) }); setError(""); setOpen(true); }
  async function save() {
    setBusy(true); setError("");
    try {
      const response = await apiRequest(editing ? `/terms/${encodeURIComponent(String(editing.id))}` : "/terms", { method: editing ? "PATCH" : "POST", body: JSON.stringify({ ...form, term_number: Number(form.term_number) }), headers: editing ? { "If-Match": `"${String(editing.setup_revision)}"` } : { "Idempotency-Key": idempotencyKey("term-create") } });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload?.error?.detail ?? `Save failed (${response.status}).`);
      setOpen(false); setEditing(null); onSaved();
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Could not save the term."); }
    finally { setBusy(false); }
  }
  const states = [{ label: "All statuses", value: "" }, { label: "Draft", value: "draft" }, { label: "Active", value: "active" }, { label: "Archived", value: "archived" }];
  return <View style={{ gap: 18 }}>
    <View style={{ flexDirection: "row", alignItems: "flex-start", justifyContent: "space-between", flexWrap: "wrap", gap: 12 }}><View style={{ flex: 1, minWidth: 220, gap: 4 }}><Text style={{ color: palette.text, fontSize: 21, fontWeight: "800" }}>Terms</Text><Text style={{ color: palette.muted, fontSize: 12 }}>Set term dates inside each academic year.</Text></View>{canEdit && <Pressable accessibilityRole="button" onPress={startCreate} style={{ minHeight: 44, justifyContent: "center", alignItems: "center", paddingHorizontal: 16, borderRadius: 9, backgroundColor: palette.action }}><Text style={{ color: "white", fontWeight: "800" }}>＋  Add term</Text></Pressable>}</View>
    <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 10 }}>{[{ label: "Total terms", value: rows.length, color: palette.text }, { label: "Active", value: counts.active, color: palette.success }, { label: "Draft", value: counts.draft, color: palette.action }, { label: "Academic years", value: years.length, color: palette.brand }].map((item) => <View key={item.label} style={{ flexGrow: 1, flexBasis: wide ? 150 : 125, padding: 14, gap: 4, borderWidth: 1, borderColor: palette.border, borderRadius: 12, backgroundColor: palette.surface }}><Text style={{ color: palette.muted, fontSize: 11, fontWeight: "600" }}>{item.label}</Text><Text style={{ color: item.color, fontSize: 22, fontWeight: "800" }}>{item.value}</Text></View>)}</View>
    <View style={{ flexDirection: "row", flexWrap: "wrap", alignItems: "flex-start", gap: 10, padding: 12, borderWidth: 1, borderColor: palette.border, borderRadius: 12, backgroundColor: palette.surface }}><View style={{ flex: 1, minWidth: wide ? 250 : "100%" }}><SearchableAcademicYearSelect years={years} value={yearFilter} onChange={setYearFilter} palette={palette} allowAll /></View><View style={{ flex: 1, minWidth: wide ? 230 : "100%", gap: 6 }}><Text style={{ color: palette.muted, fontSize: 10, fontWeight: "800", letterSpacing: 0.6 }}>FILTER BY STATUS</Text><View style={{ flexDirection: "row", flexWrap: "wrap", gap: 6 }}>{states.map((item) => { const selected = stateFilter === item.value; return <Pressable key={item.value || "all"} accessibilityRole="button" accessibilityState={{ selected }} onPress={() => setStateFilter(item.value)} style={{ minHeight: 34, paddingHorizontal: 11, justifyContent: "center", borderRadius: 18, borderWidth: 1, borderColor: selected ? palette.action : palette.border, backgroundColor: selected ? palette.action : palette.background }}><Text style={{ color: selected ? "white" : palette.text, fontSize: 11, fontWeight: "700" }}>{item.label}</Text></Pressable>; })}</View></View><View style={{ width: wide ? 240 : "100%", minHeight: 44, flexDirection: "row", alignItems: "center", gap: 8, paddingHorizontal: 10, borderWidth: 1, borderColor: search ? palette.action : palette.border, borderRadius: 8, backgroundColor: palette.background }}><Text style={{ color: palette.muted, fontSize: 18 }}>⌕</Text><TextInput accessibilityLabel="Search terms" value={search} onChangeText={setSearch} placeholder="Search year or term number" placeholderTextColor={palette.muted} style={{ flex: 1, color: palette.text, minHeight: 42 }} />{search ? <Pressable accessibilityRole="button" onPress={() => setSearch("")}><Text style={{ color: palette.action, fontSize: 18 }}>×</Text></Pressable> : null}</View></View>
    {error && !open ? <Text accessibilityRole="alert" style={{ color: palette.error, fontSize: 12 }}>{error}</Text> : null}
    {filtered.length === 0 ? <View style={{ ...card, alignItems: "center", paddingVertical: 26 }}><Text style={{ color: palette.muted }}>{rows.length ? "No terms match these filters." : "No terms have been set up yet."}</Text></View> : wide ? <View style={{ ...card, padding: 0, overflow: "hidden", gap: 0 }}><View style={{ flexDirection: "row", paddingHorizontal: 16, paddingVertical: 11, backgroundColor: palette.brandTint }}>{["Academic year", "Term", "Date range", "Status", ...(canEdit ? ["Actions"] : [])].map((label) => <Text key={label} style={{ flex: label === "Date range" ? 1.7 : label === "Academic year" ? 1.3 : 0.7, color: palette.muted, fontSize: 10, fontWeight: "800", textTransform: "uppercase" }}>{label}</Text>)}</View>{filtered.map((item) => <View key={String(item.id)} style={{ flexDirection: "row", alignItems: "center", paddingHorizontal: 16, paddingVertical: 14, borderTopWidth: 1, borderColor: palette.border }}><Text style={{ flex: 1.3, color: palette.text, fontSize: 13, fontWeight: "800" }}>{String(yearById.get(String(item.academic_year_id))?.label ?? "Unknown year")}</Text><Text style={{ flex: 0.7, color: palette.text, fontSize: 13, fontWeight: "700" }}>Term {String(item.term_number)}</Text><Text style={{ flex: 1.7, color: palette.text, fontSize: 12 }}>{dateText(item.start_date)} – {dateText(item.end_date)}</Text><Text style={{ flex: 0.7, color: statusColor(item.state), fontSize: 11, fontWeight: "800", textTransform: "capitalize" }}>●  {String(item.state)}</Text>{canEdit && <Pressable accessibilityRole="button" onPress={() => startEdit(item)} style={{ flex: 0.7 }}><Text style={{ color: palette.action, fontSize: 12, fontWeight: "800" }}>Edit</Text></Pressable>}</View>)}</View> : <View style={{ gap: 10 }}>{filtered.map((item) => <View key={String(item.id)} style={card}><View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "flex-start", gap: 10 }}><View style={{ flex: 1, gap: 3 }}><Text style={{ color: palette.text, fontSize: 15, fontWeight: "800" }}>Term {String(item.term_number)} · {String(yearById.get(String(item.academic_year_id))?.label ?? "Unknown year")}</Text><Text style={{ color: palette.muted, fontSize: 11 }}>Academic term</Text></View><Text style={{ color: statusColor(item.state), fontSize: 11, fontWeight: "800", textTransform: "capitalize" }}>{String(item.state)}</Text></View><View style={{ height: 1, backgroundColor: palette.border }} /><View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}><View style={{ flex: 1 }}><Text style={{ color: palette.muted, fontSize: 10, fontWeight: "700" }}>START DATE</Text><Text style={{ color: palette.text, fontSize: 13, fontWeight: "600" }}>{dateText(item.start_date)}</Text></View><Text style={{ color: palette.muted }}>→</Text><View style={{ flex: 1 }}><Text style={{ color: palette.muted, fontSize: 10, fontWeight: "700" }}>END DATE</Text><Text style={{ color: palette.text, fontSize: 13, fontWeight: "600" }}>{dateText(item.end_date)}</Text></View></View>{canEdit && <Pressable accessibilityRole="button" onPress={() => startEdit(item)} style={{ alignSelf: "flex-start", minHeight: 36, justifyContent: "center", paddingHorizontal: 12, borderRadius: 8, backgroundColor: palette.brandTint }}><Text style={{ color: palette.action, fontSize: 12, fontWeight: "800" }}>Edit term</Text></Pressable>}</View>)}</View>}
    {canEdit && <Modal transparent visible={open} animationType={wide ? "fade" : "slide"} onRequestClose={() => setOpen(false)}><View style={{ flex: 1, justifyContent: wide ? "center" : "flex-end", alignItems: "center", padding: wide ? 24 : 0, backgroundColor: "#07182799" }}><Pressable onPress={() => setOpen(false)} style={{ position: "absolute", top: 0, right: 0, bottom: 0, left: 0 }} /><View style={{ width: "100%", maxWidth: 580, maxHeight: "92%", padding: wide ? 24 : 20, paddingBottom: wide ? 24 : 30, gap: 13, backgroundColor: palette.surface, borderWidth: 1, borderColor: palette.border, borderTopLeftRadius: 18, borderTopRightRadius: 18, borderBottomLeftRadius: wide ? 18 : 0, borderBottomRightRadius: wide ? 18 : 0 }}><View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "flex-start", gap: 12 }}><View style={{ flex: 1, gap: 3 }}><Text style={{ color: palette.text, fontSize: 20, fontWeight: "800" }}>{editing ? "Edit term" : "Add term"}</Text><Text style={{ color: palette.muted, fontSize: 12 }}>Choose the academic year and term dates.</Text></View><Pressable accessibilityRole="button" onPress={() => setOpen(false)} style={{ width: 40, height: 40, alignItems: "center", justifyContent: "center", borderRadius: 9, backgroundColor: palette.background }}><Text style={{ color: palette.text, fontSize: 20 }}>×</Text></Pressable></View><SearchableAcademicYearSelect years={years} value={form.academic_year_id} onChange={(id) => setForm({ ...form, academic_year_id: id })} palette={palette} /><View style={{ gap: 6 }}><Text style={{ color: palette.text, fontSize: 12, fontWeight: "700" }}>Term number</Text><View style={{ flexDirection: "row", gap: 8 }}>{["1", "2"].map((value) => { const selected = form.term_number === value; return <Pressable key={value} accessibilityRole="button" accessibilityState={{ selected }} onPress={() => setForm({ ...form, term_number: value })} style={{ minHeight: 38, paddingHorizontal: 14, justifyContent: "center", borderWidth: 1, borderColor: selected ? palette.action : palette.border, borderRadius: 19, backgroundColor: selected ? palette.brandTint : palette.background }}><Text style={{ color: selected ? palette.action : palette.text, fontWeight: "800" }}>Term {value}</Text></Pressable>; })}</View></View><DatePickerField label="Term start date" kind="date" value={form.start_date} onChange={(value) => setForm({ ...form, start_date: value })} palette={palette} disabled={busy} /><DatePickerField label="Term end date" kind="date" value={form.end_date} onChange={(value) => setForm({ ...form, end_date: value })} palette={palette} disabled={busy} /><View style={{ gap: 6 }}><Text style={{ color: palette.text, fontSize: 12, fontWeight: "700" }}>Status</Text><View style={{ flexDirection: "row", flexWrap: "wrap", gap: 7 }}>{["draft", "active", "archived"].map((value) => { const selected = form.state === value; return <Pressable key={value} accessibilityRole="button" accessibilityState={{ selected }} onPress={() => setForm({ ...form, state: value })} style={{ minHeight: 36, paddingHorizontal: 12, justifyContent: "center", borderWidth: 1, borderColor: selected ? palette.action : palette.border, borderRadius: 18, backgroundColor: selected ? palette.brandTint : palette.background }}><Text style={{ color: selected ? palette.action : palette.text, fontSize: 11, fontWeight: "800", textTransform: "capitalize" }}>{value}</Text></Pressable>; })}</View></View>{error ? <Text accessibilityRole="alert" style={{ color: palette.error, fontSize: 12 }}>{error}</Text> : null}<View style={{ flexDirection: "row", justifyContent: "flex-end", gap: 8 }}><Pressable onPress={() => setOpen(false)} style={{ minHeight: 42, paddingHorizontal: 14, justifyContent: "center", borderRadius: 8, backgroundColor: palette.brandTint }}><Text style={{ color: palette.text, fontWeight: "700" }}>Cancel</Text></Pressable><Pressable disabled={busy || !form.academic_year_id} onPress={() => void save()} style={{ minHeight: 42, paddingHorizontal: 16, justifyContent: "center", borderRadius: 8, backgroundColor: palette.action, opacity: busy || !form.academic_year_id ? 0.6 : 1 }}><Text style={{ color: "white", fontWeight: "800" }}>{busy ? "Saving…" : editing ? "Save changes" : "Create term"}</Text></Pressable></View></View></View></Modal>}
  </View>;
}

type ModuleCatalogPanelProps = {
  rows: Row[];
  total: number;
  search: string;
  setSearch: (value: string) => void;
  semesterFilter: string;
  setSemesterFilter: (value: string) => void;
  statusFilter: string;
  setStatusFilter: (value: string) => void;
  semesters: number[];
  wide: boolean;
  palette: ReturnType<typeof useAppTheme>["palette"];
  onEdit: (row: Row) => void;
};

function ModuleCatalogPanel({ rows, total, search, setSearch, semesterFilter, setSemesterFilter, statusFilter, setStatusFilter, semesters, wide, palette, onEdit }: ModuleCatalogPanelProps) {
  const card = { backgroundColor: palette.surface, borderColor: palette.border, borderWidth: 1, borderRadius: 13, padding: 16, gap: 12 } as const;
  const columns: { label: string; flex: number }[] = [{ label: "Module code", flex: 1.1 }, { label: "Module name", flex: 2.2 }, { label: "Semester", flex: 0.7 }, { label: "Status", flex: 0.7 }, { label: "Actions", flex: 0.7 }];
  return <View style={{ gap: 12 }}>
    <View><Text style={{ color: palette.text, fontSize: 18, fontWeight: "800" }}>Module catalog</Text><Text style={{ color: palette.muted, fontSize: 12 }}>Showing {rows.length} of {total} modules</Text></View>
    <View style={{ gap: 12, padding: wide ? 14 : 12, borderRadius: 12, borderWidth: 1, borderColor: palette.border, backgroundColor: palette.surface }}>
      <View style={{ minHeight: 48, flexDirection: "row", alignItems: "center", gap: 9, paddingHorizontal: 12, borderRadius: 9, borderWidth: 1, borderColor: search ? palette.action : palette.border, backgroundColor: palette.background }}>
        <Text accessibilityElementsHidden style={{ color: palette.muted, fontSize: 21, fontWeight: "700" }}>⌕</Text>
        <TextInput accessibilityLabel="Search module code or name" style={{ flex: 1, minHeight: 44, paddingVertical: 8, color: palette.text, outlineStyle: "none" } as never} placeholder="Search by module code or name" placeholderTextColor={palette.muted} value={search} onChangeText={setSearch} autoCapitalize="none" autoCorrect={false} returnKeyType="search" />
        {search.length > 0 && <Pressable accessibilityRole="button" accessibilityLabel="Clear module search" onPress={() => setSearch("")} style={{ minWidth: 32, minHeight: 32, alignItems: "center", justifyContent: "center", borderRadius: 16, backgroundColor: palette.brandTint }}><Text style={{ color: palette.action, fontSize: 18, fontWeight: "700" }}>×</Text></Pressable>}
      </View>
      <View style={{ flexDirection: wide ? "row" : "column", gap: wide ? 18 : 11 }}>
        <View style={{ flex: 1, gap: 7 }}><Text style={{ color: palette.muted, fontSize: 10, fontWeight: "800", letterSpacing: 0.8 }}>SEMESTER</Text><View style={{ flexDirection: "row", flexWrap: "wrap", gap: 6 }}>
          {[{ label: "All", value: "" }, ...semesters.map((semester) => ({ label: String(semester), value: String(semester) }))].map((item) => { const selected = semesterFilter === item.value; return <Pressable key={item.value || "all-semesters"} accessibilityRole="button" accessibilityState={{ selected }} onPress={() => setSemesterFilter(item.value)} style={{ minHeight: 32, paddingHorizontal: 11, alignItems: "center", justifyContent: "center", borderRadius: 17, borderWidth: 1, borderColor: selected ? palette.action : palette.border, backgroundColor: selected ? palette.action : palette.background }}><Text style={{ color: selected ? "white" : palette.text, fontSize: 11, fontWeight: selected ? "800" : "600" }}>{item.label === "All" ? "All semesters" : `Sem ${item.label}`}</Text></Pressable>; })}
        </View></View>
        <View style={{ gap: 7 }}><Text style={{ color: palette.muted, fontSize: 10, fontWeight: "800", letterSpacing: 0.8 }}>STATUS</Text><View style={{ flexDirection: "row", flexWrap: "wrap", gap: 6 }}>
          {[{ label: "All", value: "" }, { label: "Active", value: "active" }, { label: "Inactive", value: "inactive" }].map((item) => { const selected = statusFilter === item.value; return <Pressable key={item.value || "all-statuses"} accessibilityRole="button" accessibilityState={{ selected }} onPress={() => setStatusFilter(item.value)} style={{ minHeight: 32, paddingHorizontal: 11, alignItems: "center", justifyContent: "center", borderRadius: 17, borderWidth: 1, borderColor: selected ? palette.action : palette.border, backgroundColor: selected ? palette.action : palette.background }}><Text style={{ color: selected ? "white" : palette.text, fontSize: 11, fontWeight: selected ? "800" : "600" }}>{item.label === "All" ? "All statuses" : item.label}</Text></Pressable>; })}
        </View></View>
      </View>
      {(search || semesterFilter || statusFilter) && <Pressable accessibilityRole="button" onPress={() => { setSearch(""); setSemesterFilter(""); setStatusFilter(""); }} style={{ alignSelf: "flex-start", paddingVertical: 3 }}><Text style={{ color: palette.action, fontSize: 11, fontWeight: "700" }}>Clear all filters</Text></Pressable>}
    </View>
    {rows.length === 0 ? <View style={{ padding: 18, borderWidth: 1, borderColor: palette.border, borderRadius: 12, backgroundColor: palette.surface }}><Text style={{ color: palette.muted, textAlign: "center" }}>{total ? "No modules match these filters." : "No modules yet. Import a workbook or add a module."}</Text></View> : wide ? <View style={{ ...card, padding: 0, overflow: "hidden", gap: 0 }}>
      <View style={{ flexDirection: "row", paddingHorizontal: 16, paddingVertical: 11, backgroundColor: palette.brandTint, borderBottomWidth: 1, borderColor: palette.border }}>{columns.map(({ label, flex }) => <Text key={label} style={{ flex, color: palette.muted, fontSize: 11, fontWeight: "800", textTransform: "uppercase" }}>{label}</Text>)}</View>
      {rows.map((row, index) => <View key={String(row.id ?? index)} style={{ flexDirection: "row", alignItems: "center", paddingHorizontal: 16, paddingVertical: 13, borderBottomWidth: index === rows.length - 1 ? 0 : 1, borderColor: palette.border }}>
        {[row.code, row.name, `Semester ${String(row.semester_number ?? "—")}`, row.is_active ? "Active" : "Inactive"].map((value, column) => <Text key={column} numberOfLines={2} style={{ flex: [1.1, 2.2, 0.7, 0.7][column], color: column === 3 && !row.is_active ? palette.muted : palette.text, fontSize: 13, fontWeight: column === 0 ? "700" : "500" }}>{String(value ?? "—")}</Text>)}
        <Pressable accessibilityRole="button" onPress={() => onEdit(row)} style={{ flex: 0.7, alignItems: "flex-start" }}><Text style={{ color: palette.action, fontSize: 12, fontWeight: "800" }}>Edit</Text></Pressable>
      </View>)}
    </View> : <View style={{ gap: 10 }}>{rows.map((row, index) => <View key={String(row.id ?? index)} style={{ ...card, gap: 8 }}><View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "flex-start", gap: 12 }}><Text style={{ color: palette.text, fontWeight: "800", flex: 1 }}>{String(row.code ?? "Module")}</Text><Text style={{ color: row.is_active ? palette.success : palette.muted, fontSize: 11, fontWeight: "700" }}>{row.is_active ? "Active" : "Inactive"}</Text></View><Text style={{ color: palette.text, fontSize: 14 }}>{String(row.name ?? "—")}</Text><Text style={{ color: palette.muted, fontSize: 12 }}>Semester {String(row.semester_number ?? "—")}</Text><Pressable accessibilityRole="button" onPress={() => onEdit(row)} style={{ alignSelf: "flex-start", minHeight: 36, justifyContent: "center", paddingHorizontal: 12, borderRadius: 8, backgroundColor: palette.brandTint }}><Text style={{ color: palette.action, fontWeight: "800" }}>Edit module</Text></Pressable></View>)}</View>}
  </View>;
}

function PeopleDirectoryPanel({ rows, kind, wide, search, setSearch, status, setStatus, palette }: { rows: Row[]; kind: "student" | "lecturer"; wide: boolean; search: string; setSearch: (value: string) => void; status: string; setStatus: (value: string) => void; palette: ReturnType<typeof useAppTheme>["palette"] }) {
  const filtered = rows.filter((row) => {
    const query = search.trim().toLowerCase();
    const matchesQuery = !query || `${String(row.display_name ?? "")} ${String(row.email ?? "")}`.toLowerCase().includes(query);
    const matchesStatus = !status || (status === "active" ? row.is_active === true : row.is_active === false);
    return matchesQuery && matchesStatus;
  });
  const activeCount = rows.filter((row) => row.is_active === true).length;
  const inactiveCount = rows.length - activeCount;
  const card = { backgroundColor: palette.surface, borderColor: palette.border, borderWidth: 1, borderRadius: 13, padding: 15, gap: 11 } as const;
  const input = { minHeight: 44, borderColor: palette.border, borderWidth: 1, borderRadius: 9, paddingHorizontal: 12, color: palette.text, backgroundColor: palette.background } as const;
  const label = kind === "student" ? "Student" : "Lecturer";
  return <View style={{ gap: 13 }}>
    <View style={{ flexDirection: wide ? "row" : "column", gap: 10 }}>
      {[{ name: `${label} accounts`, value: rows.length }, { name: "Active", value: activeCount }, { name: "Inactive", value: inactiveCount }].map((item) => <View key={item.name} style={{ ...card, flex: 1, padding: 13, gap: 4 }}><Text style={{ color: palette.muted, fontSize: 11, fontWeight: "700" }}>{item.name}</Text><Text style={{ color: palette.text, fontSize: 22, fontWeight: "800" }}>{item.value}</Text></View>)}
    </View>
    <View style={{ ...card, padding: 12, flexDirection: wide ? "row" : "column", alignItems: wide ? "center" : "stretch", gap: 10 }}>
      <TextInput value={search} onChangeText={setSearch} placeholder={`Search ${kind} name or email`} placeholderTextColor={palette.muted} style={{ ...input, flex: 1 }} autoCapitalize="none" autoCorrect={false} />
      <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 7 }}>{[{ label: "All statuses", value: "" }, { label: "Active", value: "active" }, { label: "Inactive", value: "inactive" }].map((item) => { const selected = status === item.value; return <Pressable key={item.value || "all"} accessibilityRole="button" accessibilityState={{ selected }} onPress={() => setStatus(item.value)} style={{ minHeight: 36, paddingHorizontal: 12, justifyContent: "center", borderRadius: 18, borderWidth: 1, borderColor: selected ? palette.action : palette.border, backgroundColor: selected ? palette.action : palette.background }}><Text style={{ color: selected ? "white" : palette.text, fontSize: 12, fontWeight: "700" }}>{item.label}</Text></Pressable>; })}</View>
    </View>
    {filtered.length === 0 ? <View style={card}><Text style={{ color: palette.muted, textAlign: "center" }}>{rows.length ? `No ${kind} accounts match these filters.` : `No ${kind} accounts have been added yet.`}</Text></View> : wide ? <View style={{ ...card, padding: 0, overflow: "hidden", gap: 0 }}>
      <View style={{ flexDirection: "row", padding: 13, backgroundColor: palette.brandTint, borderBottomWidth: 1, borderColor: palette.border }}><Text style={{ flex: 2, color: palette.muted, fontSize: 10, fontWeight: "800" }}>NAME</Text><Text style={{ flex: 3, color: palette.muted, fontSize: 10, fontWeight: "800" }}>EMAIL / LOGIN ID</Text><Text style={{ flex: 1, color: palette.muted, fontSize: 10, fontWeight: "800" }}>STATUS</Text></View>
      {filtered.map((row, index) => <View key={String(row.id ?? index)} style={{ flexDirection: "row", alignItems: "center", padding: 14, borderBottomWidth: index === filtered.length - 1 ? 0 : 1, borderColor: palette.border }}><Text numberOfLines={1} style={{ flex: 2, color: palette.text, fontWeight: "800" }}>{String(row.display_name ?? "Unnamed account")}</Text><Text numberOfLines={1} style={{ flex: 3, color: palette.muted, fontSize: 12 }}>{String(row.email ?? row.login_id ?? "—")}</Text><Text style={{ flex: 1, color: row.is_active ? palette.success : palette.error, fontSize: 12, fontWeight: "800" }}>{row.is_active ? "Active" : "Inactive"}</Text></View>)}
    </View> : filtered.map((row, index) => <View key={String(row.id ?? index)} style={card}><View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "flex-start", gap: 12 }}><Text style={{ flex: 1, color: palette.text, fontSize: 15, fontWeight: "800" }}>{String(row.display_name ?? "Unnamed account")}</Text><Text style={{ color: row.is_active ? palette.success : palette.error, fontSize: 11, fontWeight: "800" }}>{row.is_active ? "Active" : "Inactive"}</Text></View><Text selectable style={{ color: palette.muted, fontSize: 12 }}>{String(row.email ?? row.login_id ?? "—")}</Text></View>)}
  </View>;
}

function PeopleImportPanel({ kind, batch, filenames, wide, termSelected, palette, onPick, onConfirm }: { kind: "student_roll_call" | "lecturer_timetable"; batch: Row | null; filenames: string[]; wide: boolean; termSelected: boolean; palette: ReturnType<typeof useAppTheme>["palette"]; onPick: () => void; onConfirm: () => void }) {
  const students = kind === "student_roll_call";
  const errors = Array.isArray(batch?.errors) ? batch.errors as Row[] : [];
  const warnings = Array.isArray(batch?.warnings) ? batch.warnings as Row[] : [];
  const rows = Array.isArray(batch?.rows) ? batch.rows as Row[] : [];
  const counts = (batch?.proposed_counts ?? {}) as Row;
  const card = { backgroundColor: palette.surface, borderColor: palette.border, borderWidth: 1, borderRadius: 13, padding: wide ? 18 : 14, gap: 12 } as const;
  const button = { minHeight: 44, paddingHorizontal: 15, justifyContent: "center" as const, alignItems: "center" as const, borderRadius: 9, backgroundColor: palette.action };
  const summary = [
    { key: "accounts_created", label: "New accounts" },
    { key: "student_profiles_created", label: "Student profiles" },
    { key: "lecturer_profiles_created", label: "Lecturer profiles" },
    { key: "student_roles_added", label: "Student roles added" },
    { key: "lecturer_roles_added", label: "Lecturer roles added" },
    { key: "placements_created", label: "Placements created" },
    { key: "placements_updated", label: "Placements updated" },
    { key: "placements_unchanged", label: "Placements unchanged" },
    { key: "source_rows_deduplicated", label: "Duplicate rows removed" },
  ];
  const canConfirm = batch?.state === "previewed" && errors.length === 0 && rows.length > 0;
  return <View style={card}>
    <View style={{ flexDirection: wide ? "row" : "column", alignItems: wide ? "center" : "stretch", justifyContent: "space-between", gap: 12 }}>
      <View style={{ flex: 1, gap: 5 }}>
        <Text style={{ color: palette.text, fontSize: 18, fontWeight: "800" }}>{students ? "Import student roll calls" : "Import lecturer timetable"}</Text>
        <Text style={{ color: palette.muted, fontSize: 12, lineHeight: 18 }}>{students ? "Select one or more .xlsx semester roll-call files. The selected term is used for term placements." : "Select the university Time Table.xls workbook. Lecturer names are read from its module summary rows."}</Text>
        <Text style={{ color: palette.muted, fontSize: 12, lineHeight: 18 }}>{students ? "The first import can create studentN@gmail.com accounts. Later imports need a StudentEmails sheet to reconnect term-specific roll numbers to email." : "The first import can create lecturerN@gmail.com accounts. Later imports need a LecturerEmails sheet that maps each timetable name to email."} New accounts use that email as the initial password and require a change at first login.</Text>
        {filenames.length > 0 && <Text numberOfLines={2} style={{ color: palette.text, fontSize: 12, fontWeight: "600" }}>Selected: {filenames.join(", ")}</Text>}
      </View>
      <Pressable accessibilityRole="button" accessibilityState={{ disabled: students && !termSelected }} disabled={students && !termSelected} onPress={onPick} style={{ ...button, minWidth: wide ? 210 : undefined, opacity: students && !termSelected ? 0.5 : 1 }}><Text style={{ color: "white", fontWeight: "800" }}>{students ? "Choose roll-call files" : "Choose timetable workbook"}</Text></Pressable>
    </View>
    {batch && <View style={{ borderTopWidth: 1, borderColor: palette.border, paddingTop: 14, gap: 12 }}>
      <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}><View><Text style={{ color: palette.text, fontSize: 16, fontWeight: "800" }}>Import preview</Text><Text style={{ color: palette.muted, fontSize: 11 }}>Batch {String(batch.id)} · {String(batch.state)} · {rows.length} rows</Text></View><View style={{ paddingHorizontal: 10, paddingVertical: 5, borderRadius: 20, backgroundColor: errors.length ? `${palette.error}18` : `${palette.success}18` }}><Text style={{ color: errors.length ? palette.error : palette.success, fontSize: 11, fontWeight: "800" }}>{errors.length ? `${errors.length} errors` : "Ready to review"}</Text></View></View>
      <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 7 }}>{summary.map((item) => <View key={item.key} style={{ flexGrow: 1, flexBasis: wide ? 135 : 100, padding: 10, borderRadius: 9, borderWidth: 1, borderColor: palette.border, backgroundColor: palette.background }}><Text style={{ color: palette.muted, fontSize: 10 }}>{item.label}</Text><Text style={{ color: palette.text, fontSize: 18, fontWeight: "800" }}>{String(counts[item.key] ?? 0)}</Text></View>)}</View>
      {errors.map((issue, index) => <View key={`e-${index}`} style={{ padding: 10, borderRadius: 8, backgroundColor: `${palette.error}12` }}><Text style={{ color: palette.error, fontSize: 11, fontWeight: "800" }}>{String(issue.sheet ?? "Workbook")} · row {String(issue.row ?? "—")} · {String(issue.code ?? "invalid")}</Text><Text style={{ color: palette.text, fontSize: 12, marginTop: 2 }}>{String(issue.message ?? "Fix this workbook row.")}</Text></View>)}
      {warnings.map((issue, index) => <View key={`w-${index}`} style={{ padding: 10, borderRadius: 8, backgroundColor: palette.brandTint }}><Text style={{ color: palette.action, fontSize: 11, fontWeight: "800" }}>Warning · {String(issue.sheet ?? "Workbook")} · row {String(issue.row ?? "—")}</Text><Text style={{ color: palette.text, fontSize: 12, marginTop: 2 }}>{String(issue.message ?? "Review this workbook row.")}</Text></View>)}
      {rows.length > 0 && <View style={{ gap: 8 }}><Text style={{ color: palette.text, fontWeight: "800" }}>Rows to import</Text><ScrollView nestedScrollEnabled style={{ maxHeight: 420 }} contentContainerStyle={{ gap: 7 }}>{rows.map((row, index) => <View key={`${String(row.source_file)}-${String(row.sheet)}-${String(row.source_row)}-${index}`} style={{ padding: 10, borderWidth: 1, borderColor: palette.border, borderRadius: 9, backgroundColor: palette.background, gap: 3 }}><Text style={{ color: palette.text, fontSize: 12, fontWeight: "800" }}>{String(students ? row.display_name : row.lecturer_name)}</Text><Text selectable style={{ color: palette.muted, fontSize: 11 }}>{String(row.email ?? "Email mapping required")}</Text>{students && <Text style={{ color: palette.muted, fontSize: 11 }}>{String(row.program_code)} · Semester {String(row.semester_number)} · Section {String(row.section_code || "—")} · Roll {String(row.roll_number)}</Text>}<Text style={{ color: palette.action, fontSize: 10, fontWeight: "700" }}>{String(row.profile_action ?? "")} {students ? `· placement ${String(row.placement_action ?? "")}` : ""} · {String(row.sheet)} row {String(row.source_row)}</Text></View>)}</ScrollView></View>}
      <Pressable accessibilityRole="button" accessibilityState={{ disabled: !canConfirm }} disabled={!canConfirm} onPress={onConfirm} style={{ ...button, alignSelf: wide ? "flex-end" : "stretch", minWidth: wide ? 170 : undefined, opacity: canConfirm ? 1 : 0.5 }}><Text style={{ color: "white", fontWeight: "800" }}>Confirm import</Text></Pressable>
    </View>}
  </View>;
}

function RecordCard({ row, style, textStyle, mutedStyle }: { row: Row; style: object; textStyle: object; mutedStyle: object }) {
  const entries = Object.entries(row).filter(([key, value]) => !key.startsWith("_" ) && value !== null && typeof value !== "object");
  return <View style={style}><Text style={{ ...textStyle, fontWeight: "700" }}>{String(row.display_name ?? row.module_name ?? row.label ?? row.action_code ?? row.roll_number ?? row.code ?? row.id ?? "Record")}</Text>{entries.map(([key, value]) => <View key={key} style={{ flexDirection: "row", gap: 8, flexWrap: "wrap" }}><Text style={mutedStyle}>{key.replaceAll("_", " ")}:</Text><Text style={{ ...textStyle, flexShrink: 1, fontSize: 12 }}>{String(value)}</Text></View>)}</View>;
}

type ModuleImportPanelProps = { batch: Row | null; filename: string; wide: boolean; palette: ReturnType<typeof useAppTheme>["palette"]; onPick: () => void; onConfirm: () => void };

function ModuleImportPanel({ batch, filename, wide, palette, onPick, onConfirm }: ModuleImportPanelProps) {
  const card = { backgroundColor: palette.surface, borderColor: palette.border, borderWidth: 1, borderRadius: 14, padding: wide ? 20 : 15, gap: 14 } as const;
  const button = { minHeight: 46, paddingHorizontal: 16, justifyContent: "center" as const, alignItems: "center" as const, borderRadius: 9, backgroundColor: palette.action };
  const previewRows = Array.isArray(batch?.rows) ? batch.rows as Row[] : [];
  const counts = (batch?.proposed_counts ?? {}) as Row;
  const errors = Array.isArray(batch?.errors) ? batch.errors as Row[] : [];
  const canConfirm = batch?.state === "previewed" && errors.length === 0;
  const columns: { label: string; flex: number }[] = [{ label: "Row", flex: 0.45 }, { label: "Code", flex: 1 }, { label: "Module name", flex: 2 }, { label: "Semester", flex: 0.8 }, { label: "Change", flex: 0.8 }];
  return <View style={card}>
    <View style={{ flexDirection: wide ? "row" : "column", alignItems: wide ? "center" : "stretch", justifyContent: "space-between", gap: 14 }}>
      <View style={{ flex: 1, gap: 5 }}>
        <Text style={{ color: palette.text, fontSize: 18, fontWeight: "800" }}>Import modules from Excel</Text>
        <Text style={{ color: palette.muted, fontSize: 12, lineHeight: 18 }}>Choose one .xlsx file with a Modules sheet: code, name, semester_number. Review the proposed changes before saving.</Text>
        {filename ? <Text numberOfLines={1} style={{ color: palette.text, fontSize: 12, fontWeight: "600" }}>Selected: {filename}</Text> : null}
      </View>
      <Pressable onPress={onPick} accessibilityRole="button" style={{ ...button, minWidth: wide ? 210 : undefined }}><Text style={{ color: "white", fontWeight: "800" }}>Choose Excel workbook</Text></Pressable>
    </View>
    {batch && <View style={{ borderTopWidth: 1, borderColor: palette.border, paddingTop: 15, gap: 13 }}>
      <View style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: 8 }}>
        <View><Text style={{ color: palette.text, fontSize: 16, fontWeight: "800" }}>Import preview</Text><Text style={{ color: palette.muted, fontSize: 11 }}>Batch {String(batch.id)} · {String(batch.state)}</Text></View>
        <View style={{ paddingHorizontal: 10, paddingVertical: 5, borderRadius: 20, backgroundColor: errors.length ? `${palette.error}18` : `${palette.success}18` }}><Text style={{ color: errors.length ? palette.error : palette.success, fontSize: 11, fontWeight: "800" }}>{errors.length ? `${errors.length} issues` : "Ready to review"}</Text></View>
      </View>
      <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}>
        {[{ label: "New", value: counts.modules_created ?? 0, color: palette.action }, { label: "Updates", value: counts.modules_updated ?? 0, color: palette.brand }, { label: "Unchanged", value: counts.modules_unchanged ?? 0, color: palette.muted }].map((item) => <View key={item.label} style={{ flexGrow: 1, flexBasis: wide ? 130 : 90, padding: 12, borderRadius: 10, backgroundColor: palette.background, borderWidth: 1, borderColor: palette.border }}><Text style={{ color: palette.muted, fontSize: 11 }}>{item.label}</Text><Text style={{ color: item.color, fontSize: 19, fontWeight: "800" }}>{String(item.value)}</Text></View>)}
      </View>
      {errors.map((issue, index) => <View key={index} style={{ padding: 10, borderRadius: 8, backgroundColor: `${palette.error}12` }}><Text style={{ color: palette.error, fontSize: 12, fontWeight: "700" }}>Row {String(issue.row)} · {String(issue.code)}</Text><Text style={{ color: palette.text, fontSize: 12, marginTop: 2 }}>{String(issue.message)}</Text></View>)}
      {previewRows.length > 0 ? <View style={{ gap: 8 }}>
        <Text style={{ color: palette.text, fontWeight: "800" }}>Rows to import ({previewRows.length})</Text>
        {wide ? <View style={{ borderWidth: 1, borderColor: palette.border, borderRadius: 10, overflow: "hidden" }}>
          <View style={{ flexDirection: "row", gap: 8, paddingHorizontal: 12, paddingVertical: 9, backgroundColor: palette.brandTint }}>
          {columns.map((cell) => <Text key={cell.label} style={{ flex: cell.flex, color: palette.muted, fontSize: 10, fontWeight: "800", textTransform: "uppercase" }}>{cell.label}</Text>)}
          </View>
          {previewRows.map((item, index) => <View key={`${String(item.row)}-${String(item.code)}`} style={{ flexDirection: "row", gap: 8, paddingHorizontal: 12, paddingVertical: 10, borderTopWidth: index ? 1 : 0, borderColor: palette.border, alignItems: "center" }}>
            {[item.row, item.code, item.name, `Sem ${String(item.semester_number)}`, item.action].map((value, cell) => <Text key={cell} style={{ flex: [0.45, 1, 2, 0.8, 0.8][cell], color: palette.text, fontSize: 12, fontWeight: cell === 1 || cell === 4 ? "700" : "400" }} numberOfLines={2}>{String(value ?? "—")}</Text>)}
          </View>)}
        </View> : <View style={{ gap: 8 }}>{previewRows.map((item) => <View key={`${String(item.row)}-${String(item.code)}`} style={{ padding: 12, gap: 5, borderRadius: 10, borderWidth: 1, borderColor: palette.border, backgroundColor: palette.background }}><View style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 8 }}><Text style={{ color: palette.text, fontWeight: "800", flex: 1 }}>{String(item.code)}</Text><Text style={{ color: palette.action, fontSize: 11, fontWeight: "800", textTransform: "capitalize" }}>{String(item.action)}</Text></View><Text style={{ color: palette.text, fontSize: 13 }}>{String(item.name)}</Text><Text style={{ color: palette.muted, fontSize: 11 }}>Row {String(item.row)} · Semester {String(item.semester_number)}</Text>{item.current_name ? <Text style={{ color: palette.muted, fontSize: 11 }}>Current: {String(item.current_name)} · Semester {String(item.current_semester_number)}</Text> : null}</View>)}</View>}
      </View> : <View style={{ padding: 12, borderRadius: 9, backgroundColor: palette.background }}><Text style={{ color: palette.muted, fontSize: 12 }}>This server response has counts but no staged row details. Update the API to the approved v2.6 contract to show the full preview here.</Text></View>}
      <Pressable disabled={!canConfirm} onPress={onConfirm} accessibilityRole="button" style={{ ...button, opacity: canConfirm ? 1 : 0.45 }}><Text style={{ color: "white", fontWeight: "800" }}>{errors.length ? "Fix workbook issues to continue" : "Confirm module import"}</Text></Pressable>
      <Text style={{ color: palette.muted, fontSize: 11 }}>Preview expires {String(batch.expires_at ?? "in one hour")}. No catalog changes are made until you confirm.</Text>
    </View>}
  </View>;
}

