import { useEffect, useState } from "react";
import { Pressable, Text, TextInput, useColorScheme, View } from "react-native";

import type {
  CurriculaRecord, CurriculumEditorRecord, CurriculumEditorSemester, ModulesRecord, ProgramsRecord,
} from "@/shared/api/generated";
import { color, darkColor, spacing, type Palette } from "@/shared/theme/tokens";

import { addSemesterModule, getCurriculumEditor, listChoices, saveCatalog } from "../data/catalog-api";
import { CatalogScreen } from "./catalog-screen";

const errorText = (error: unknown) => error instanceof Error ? error.message : "The request failed.";

function loadCurriculumLists() {
  return Promise.all([listChoices<ProgramsRecord>("programs"), listChoices<CurriculaRecord>("curricula")]);
}

function Action({ label, press, palette, selected = false, disabled = false }: {
  label: string; press: () => void; palette: Palette; selected?: boolean; disabled?: boolean;
}) {
  return (
    <Pressable accessibilityRole="button" accessibilityState={{ selected, disabled }} disabled={disabled}
      onPress={press} style={{ minHeight: 44, justifyContent: "center", borderWidth: 1, borderColor: palette.border,
        borderRadius: 6, paddingHorizontal: spacing.md, backgroundColor: selected ? palette.brand : palette.surface,
        opacity: disabled ? 0.5 : 1 }}>
      <Text style={{ color: selected ? palette.onBrand : palette.text }}>{label}</Text>
    </Pressable>
  );
}

function Field({ label, value, change, palette, uppercase = false }: {
  label: string; value: string; change: (value: string) => void; palette: Palette; uppercase?: boolean;
}) {
  return <View style={{ gap: spacing.xs }}>
    <Text style={{ color: palette.text }}>{label}</Text>
    <TextInput accessibilityLabel={label} value={value} onChangeText={change} autoCapitalize={uppercase ? "characters" : "sentences"}
      style={{ minHeight: 44, borderWidth: 1, borderColor: palette.border, borderRadius: 6,
        paddingHorizontal: spacing.sm, color: palette.text }} />
  </View>;
}

function DurationChoices({ value, change, palette }: {
  value: 4 | 5 | undefined; change: (years: 4 | 5) => void; palette: Palette;
}) {
  return <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm }}>
    {([4, 5] as const).map((years) => <Action key={years} label={`${years} years · ${years * 2} semesters`}
      palette={palette} selected={value === years} press={() => change(years)} />)}
  </View>;
}

function ModuleEditor({ semester, palette, locked, onSaved, report }: {
  semester: CurriculumEditorSemester; palette: Palette; locked: boolean;
  onSaved: () => Promise<void>; report: (message: string) => void;
}) {
  const [mode, setMode] = useState<"new" | "existing">("new");
  const [code, setCode] = useState("");
  const [title, setTitle] = useState("");
  const [query, setQuery] = useState("");
  const [modules, setModules] = useState<ModulesRecord[]>();
  const [busy, setBusy] = useState(false);
  const assigned = new Set(semester.modules.map((module) => module.id));
  const matches = modules?.filter((module) =>
    !assigned.has(module.id) && `${module.code} ${module.title}`.toLowerCase().includes(query.trim().toLowerCase()));

  async function chooseExisting() {
    setMode("existing");
    setBusy(true);
    report("");
    try {
      setModules(await listChoices<ModulesRecord>("modules"));
    } catch (error) {
      report(errorText(error));
    } finally {
      setBusy(false);
    }
  }

  async function add(module?: ModulesRecord) {
    setBusy(true);
    report("");
    try {
      await addSemesterModule(semester.id, module
        ? { module_id: module.id }
        : { new_module: { code: code.trim().toUpperCase(), title: title.trim() } });
      setCode("");
      setTitle("");
      await onSaved();
    } catch (error) {
      report(errorText(error));
    } finally {
      setBusy(false);
    }
  }

  return <View style={{ gap: spacing.md }}>
    {semester.modules.length ? semester.modules.map((module) => (
      <Text key={module.id} style={{ color: palette.text }}>{module.code} · {module.title}</Text>
    )) : <Text style={{ color: palette.muted }}>No modules in this semester yet.</Text>}
    {!locked && <>
      <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm }}>
        <Action label="New module" palette={palette} selected={mode === "new"} disabled={busy} press={() => setMode("new")} />
        <Action label="Use existing module" palette={palette} selected={mode === "existing"} disabled={busy}
          press={() => void chooseExisting()} />
      </View>
      {mode === "new" ? <>
        <Field label="Module code" value={code} change={setCode} palette={palette} uppercase />
        <Field label="Module title" value={title} change={setTitle} palette={palette} />
        <Action label="Add module to semester" palette={palette} disabled={busy || !code.trim() || !title.trim()}
          press={() => void add()} />
      </> : <>
        <Field label="Search modules" value={query} change={setQuery} palette={palette} />
        {matches?.slice(0, 8).map((module) => (
          <Action key={module.id} label={`Add ${module.code} · ${module.title}`} palette={palette}
            disabled={busy} press={() => void add(module)} />
        ))}
        {matches?.length === 0 && <Text style={{ color: palette.muted }}>No matching modules available.</Text>}
        {matches && matches.length > 8 && <Text style={{ color: palette.muted }}>Search to narrow the list.</Text>}
      </>}
    </>}
  </View>;
}

export function CurriculumEditor({ palette, embedded = false }: { palette: Palette; embedded?: boolean }) {
  const [programs, setPrograms] = useState<ProgramsRecord[]>([]);
  const [versions, setVersions] = useState<CurriculaRecord[]>([]);
  const [programId, setProgramId] = useState<string>();
  const [versionId, setVersionId] = useState<string>();
  const [semesterId, setSemesterId] = useState<string>();
  const [editor, setEditor] = useState<CurriculumEditorRecord>();
  const [newProgram, setNewProgram] = useState(false);
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [version, setVersion] = useState("");
  const [duration, setDuration] = useState<4 | 5>();
  const [newVersion, setNewVersion] = useState(false);
  const [confirmFreeze, setConfirmFreeze] = useState(false);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const program = programs.find((entry) => entry.id === programId);
  const programVersions = versions.filter((entry) => entry.program_id === programId);
  const curriculum = versionId && editor?.id === versionId ? editor : undefined;
  const semester = curriculum?.semesters.find((entry) => entry.id === semesterId) ?? curriculum?.semesters[0];
  const draftCode = code.trim().toUpperCase();

  async function refreshLists() {
    const [programRows, versionRows] = await loadCurriculumLists();
    setPrograms(programRows);
    setVersions(versionRows);
  }

  useEffect(() => {
    let ignore = false;
    void loadCurriculumLists().then(([programRows, versionRows]) => {
      if (ignore) return;
      setPrograms(programRows);
      setVersions(versionRows);
    }).catch((caught: unknown) => {
      if (!ignore) setError(errorText(caught));
    }).finally(() => {
      if (!ignore) setLoading(false);
    });
    return () => { ignore = true; };
  }, []);

  useEffect(() => {
    if (!versionId) return;
    let ignore = false;
    void getCurriculumEditor(versionId)
      .then((data) => { if (!ignore) setEditor(data); })
      .catch((caught: unknown) => { if (!ignore) setError(errorText(caught)); });
    return () => { ignore = true; };
  }, [versionId]);

  async function run(work: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await work();
    } catch (caught) {
      setError(errorText(caught));
    } finally {
      setBusy(false);
    }
  }

  function selectProgram(id: string) {
    setProgramId(id);
    setVersionId(undefined);
    setSemesterId(undefined);
    setNewProgram(false);
    setNewVersion(false);
    setConfirmFreeze(false);
    setDuration(undefined);
    setError("");
  }

  function openProgramForm() {
    setNewProgram(true);
    setDuration(undefined);
    setError("");
  }

  function selectVersion(id: string) {
    setVersionId(id || undefined);
    setSemesterId(undefined);
    setNewVersion(false);
    setConfirmFreeze(false);
    setError("");
  }

  function selectSemester(id: string) {
    setSemesterId(id);
    setError("");
  }

  async function createProgram() {
    if (!duration && draftCode !== "CST") return;
    const saved = await saveCatalog<ProgramsRecord>("programs", {
      code: draftCode, name: name.trim(),
      ...(draftCode !== "CST" && duration ? { duration_years: duration } : {}),
    });
    await refreshLists();
    selectProgram(saved.id);
    setCode("");
    setName("");
    setNewVersion(true);
  }

  async function createVersion() {
    if (!programId) return;
    const saved = await saveCatalog<CurriculaRecord>("curricula", { program_id: programId, version: version.trim() });
    await refreshLists();
    setVersionId(saved.id);
    setSemesterId(undefined);
    setVersion("");
    setNewVersion(false);
  }

  return <View style={{ gap: spacing.lg }}>
    {!embedded && <Text accessibilityRole="header" style={{ fontSize: 26, fontWeight: "700", color: palette.text }}>Curriculum editor</Text>}
    {loading && <Text style={{ color: palette.muted }}>Loading programs…</Text>}
    {embedded ? (
      <div className="am-form-grid">
        <div className="am-field"><label htmlFor="academic-program">Program</label>
          <select id="academic-program" value={newProgram ? "" : programId ?? ""} disabled={busy || loading}
            onChange={(event) => selectProgram(event.target.value)}>
            <option value="">Select program</option>
            {programs.map((entry) => <option key={entry.id} value={entry.id}>{entry.code} · {entry.name}</option>)}
          </select></div>
        <div><button type="button" className="am-button" disabled={busy} onClick={openProgramForm}>New program</button></div>
      </div>
    ) : <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm }}>
      {programs.map((entry) => <Action key={entry.id} label={`${entry.code} · ${entry.name}`} palette={palette}
        selected={programId === entry.id && !newProgram} disabled={busy} press={() => selectProgram(entry.id)} />)}
      <Action label="New program" palette={palette} selected={newProgram} disabled={busy}
        press={openProgramForm} />
    </View>}
    {newProgram && <View style={{ gap: spacing.sm }}>
      <Field label="Program code" value={code} change={setCode} palette={palette} uppercase />
      <Field label="Program name" value={name} change={setName} palette={palette} />
      {draftCode === "CST" ? <Text style={{ color: palette.muted }}>Common first year · Semesters 1 and 2</Text> :
        <DurationChoices value={duration} change={setDuration} palette={palette} />}
      <Action label="Create program" palette={palette}
        disabled={busy || (!duration && draftCode !== "CST") || !draftCode || !name.trim()}
        press={() => void run(createProgram)} />
    </View>}
    {program && !newProgram && <>
      <Text accessibilityRole="header" style={{ color: palette.text, fontSize: 20, fontWeight: "600" }}>{program.name}</Text>
      {program.code === "CST" ? <Text style={{ color: palette.muted }}>Common first year · Semesters 1 and 2</Text> :
        program.duration_years ? <Text style={{ color: palette.muted }}>
        {program.code === "CS" || program.code === "CT"
          ? `Semesters 3 to ${program.duration_years * 2} · First year uses CST`
          : `${program.duration_years} years · ${program.duration_years * 2} semesters per new version`}
      </Text> : <View style={{ gap: spacing.sm }}>
        <Text style={{ color: palette.text }}>Set the duration to fill missing semesters in draft versions.</Text>
        <DurationChoices value={duration} change={setDuration} palette={palette} />
        <Action label="Set program duration" palette={palette} disabled={busy || !duration} press={() => void run(async () => {
          if (!duration) return;
          await saveCatalog("programs", { duration_years: duration }, program.id);
          await refreshLists();
          if (versionId) setEditor(await getCurriculumEditor(versionId));
        })} />
      </View>}
      {embedded ? (
        <div className="am-form-grid">
          <div className="am-field"><label htmlFor="academic-curriculum">Curriculum version</label>
            <select id="academic-curriculum" value={newVersion ? "" : versionId ?? ""} disabled={busy}
              onChange={(event) => selectVersion(event.target.value)}>
              <option value="">Select version</option>
              {programVersions.map((entry) => <option key={entry.id} value={entry.id}>
                {entry.version} · {entry.is_frozen ? "Frozen" : "Draft"}
              </option>)}
            </select></div>
          <div><button className="am-button" type="button" disabled={busy || (program.code !== "CST" && !program.duration_years)}
            onClick={() => { setNewVersion(true); setConfirmFreeze(false); }}>New curriculum version</button></div>
        </div>
      ) : <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm }}>
        {programVersions.map((entry) => <Action key={entry.id} label={`${entry.version} · ${entry.is_frozen ? "Frozen" : "Draft"}`}
          palette={palette} selected={versionId === entry.id} disabled={busy} press={() => selectVersion(entry.id)} />)}
        <Action label="New curriculum version" palette={palette}
          disabled={busy || (program.code !== "CST" && !program.duration_years)}
          selected={newVersion} press={() => { setNewVersion(true); setConfirmFreeze(false); }} />
      </View>}
      {newVersion && <View style={{ gap: spacing.sm }}>
        <Field label="Version name" value={version} change={setVersion} palette={palette} />
        <Action label="Create version and semesters" palette={palette} disabled={busy || !version.trim()}
          press={() => void run(createVersion)} />
      </View>}
      {!!versionId && !curriculum && !error && <Text style={{ color: palette.muted }}>Loading semesters…</Text>}
      {curriculum && !newVersion && <>
        {embedded ? <div className="am-field"><label htmlFor="academic-semester">Curriculum semester</label>
          <select id="academic-semester" value={semester?.id ?? ""} onChange={(event) => selectSemester(event.target.value)}>
            {curriculum.semesters.length === 0 && <option value="">No semesters</option>}
            {curriculum.semesters.map((entry) => <option key={entry.id} value={entry.id}>
              Semester {(entry.study_year - 1) * 2 + entry.term}
            </option>)}
          </select></div> : <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm }}>
          {curriculum.semesters.map((entry) => <Action key={entry.id} label={`Semester ${(entry.study_year - 1) * 2 + entry.term}`}
            palette={palette} selected={semester?.id === entry.id} press={() => selectSemester(entry.id)} />)}
        </View>}
        {semester && <ModuleEditor key={semester.id} semester={semester} palette={palette} locked={curriculum.is_frozen}
          report={setError} onSaved={async () => {
            const updated = await getCurriculumEditor(curriculum.id);
            setEditor((current) => current?.id === updated.id ? updated : current);
          }} />}
        {confirmFreeze && !curriculum.is_frozen && <Text style={{ color: palette.text }}>
          Freezing prevents further edits and makes this version available for section setup.
        </Text>}
        {!curriculum.is_frozen && curriculum.semesters.length > 0 && <Action
          label={confirmFreeze ? "Confirm freeze" : "Freeze curriculum"}
          palette={palette} disabled={busy || curriculum.semesters.some((entry) => !entry.modules.length)}
          press={() => {
            if (!confirmFreeze) {
              setConfirmFreeze(true);
              return;
            }
            void run(async () => {
              await saveCatalog("curricula", { is_frozen: true }, curriculum.id);
              setConfirmFreeze(false);
              setEditor(await getCurriculumEditor(curriculum.id));
              await refreshLists();
            });
          }} />}
        {!curriculum.is_frozen && curriculum.semesters.some((entry) => !entry.modules.length) &&
          <Text style={{ color: palette.muted }}>Add a module to every semester before freezing this version.</Text>}
      </>}
    </>}
    {error.length > 0 && <View style={{ gap: spacing.sm }}>
      <Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text>
      <Action label="Reload curriculum data" palette={palette} disabled={busy} press={() => void run(async () => {
        await refreshLists();
        if (versionId) setEditor(await getCurriculumEditor(versionId));
      })} />
    </View>}
  </View>;
}

export function AcademicSetup() {
  const palette = useColorScheme() === "dark" ? darkColor : color;
  const [tab, setTab] = useState<"curriculum" | "calendar">("curriculum");
  return <View style={{ gap: spacing.lg }}>
    <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm }}>
      <Action label="Curriculum" palette={palette} selected={tab === "curriculum"} press={() => setTab("curriculum")} />
      <Action label="Academic calendar and sections" palette={palette} selected={tab === "calendar"} press={() => setTab("calendar")} />
    </View>
    {tab === "calendar" && <CatalogScreen title="Academic calendar and sections"
      sections={["academic-years", "academic-periods", "sections"]} />}
    {tab === "curriculum" && <CurriculumEditor palette={palette} />}
  </View>;
}
