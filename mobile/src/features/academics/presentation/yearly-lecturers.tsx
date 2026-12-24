import { LocaleText, LocalizedInput } from "@/shared/i18n/localized-text";
import { assignmentKey, cohortParams } from "../domain/teaching";
import { useEffect, useRef, useState, type FormEvent } from "react";

import { authenticatedFetch } from "@/features/auth/data/authenticated-fetch";
import { listUsers } from "@/features/users/data/users-api";
import { readJson } from "@/shared/api/client";
import type {
  AcademicYearsRecord, AcademicPeriodsRecord, AdminUser, ModulesRecord, ModuleAssignmentModule, ModuleAssignmentPage, ModuleAssignmentReceipt,
} from "@/shared/api/generated";

import { listChoices, saveCatalog } from "../data/catalog-api";
import { Pager, Steps, problem } from "./web-placement";

const count = (amount: number, word: string) => `${amount} ${word}${amount === 1 ? "" : "s"}`;
const steps = ["Choose lecturer", "Review and save"] as const;
const emptyFilters = { program:"", section:"", search: "", semester: "" };

function NewYear({ onCreated, onCancel }: {
  onCreated: (year: AcademicYearsRecord) => void; onCancel: () => void;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  const [name, setName] = useState("");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => heading.current?.focus(), []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (busy || !name.trim()) return;
    setBusy(true);
    setError("");
    try {
      onCreated(await saveCatalog<AcademicYearsRecord>("academic-years", {
        name: name.trim(), starts_on: start, ends_on: end,
      }));
    } catch (caught) {
      setError(problem(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={(event) => void submit(event)} className="am-panel" aria-labelledby="yearly-new">
      <h2 id="yearly-new" ref={heading} tabIndex={-1}><LocaleText>New academic year</LocaleText></h2>
      {error && <p role="alert" className="am-message am-error">{error}</p>}
      <div className="am-form-grid">
        <div className="am-field"><label htmlFor="yearly-name"><LocaleText>Academic year name</LocaleText></label>
          <LocalizedInput id="yearly-name" maxLength={150} required value={name} onChange={(e) => setName(e.target.value)} /></div>
        <div className="am-field"><label htmlFor="yearly-start"><LocaleText>Start date</LocaleText></label>
          <LocalizedInput id="yearly-start" type="date" required value={start} onChange={(e) => setStart(e.target.value)} /></div>
        <div className="am-field"><label htmlFor="yearly-end"><LocaleText>End date</LocaleText></label>
          <LocalizedInput id="yearly-end" type="date" required min={start} value={end} onChange={(e) => setEnd(e.target.value)} /></div>
      </div>
      <div className="am-actions">
        <button className="am-button am-primary" type="submit" disabled={busy || !name.trim()}><LocaleText>Create academic year</LocaleText></button>
        <button className="am-button" type="button" onClick={onCancel} disabled={busy}><LocaleText>Cancel</LocaleText></button>
      </div>
    </form>
  );
}

function LecturerEditor({ period, yearName, module, onSaved, onCancel }: {
  period: AcademicPeriodsRecord; yearName: string; module: ModuleAssignmentModule;
  onSaved: (receipt: ModuleAssignmentReceipt) => void; onCancel: () => void;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  const [step, setStep] = useState(1);
  const [input, setInput] = useState("");
  const [query, setQuery] = useState({ search: "" });
  const [lecturers, setLecturers] = useState<AdminUser[]>([]);
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(true);
  const [team,setTeam]=useState<string[]>(module.lecturer_ids ?? []);
  const [names,setNames]=useState<Record<string,string>>(()=>Object.fromEntries((module.lecturer_ids??[]).map((id,i)=>[id,module.lecturer_label?.split(", ")[i]??id])));
  function toggle(id:string,name:string){
    setNames(old=>({...old,[id]:name}));
    setTeam(old=>old.includes(id)?old.filter(key=>key!==id):[...old,id]);
  }
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const lecturer=team.length>0;

  useEffect(() => heading.current?.focus(), [step]);
  useEffect(() => {
    let active = true;
    void listUsers({ search: query.search, role: "LECTURER", status: "true" }, 1).then((result) => {
      if (active) {
        setLecturers(result.results);
        setHasMore(!!result.next);
      }
    }).catch((caught: unknown) => { if (active) setError(problem(caught)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [query]);

  async function save() {
    if (!lecturer || saving) return;
    setSaving(true);
    setError("");
    try {
      const response = await authenticatedFetch(`/academic-periods/${period.id}/module-assignments/`, {
        method: "POST", body: JSON.stringify({ module_id: module.module_id, program_code:module.program_code, section:module.section, lecturer_ids:team }),
      });
      onSaved(await readJson<ModuleAssignmentReceipt>(response, "lecturer_id"));
    } catch (caught) {
      setError(problem(caught));
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="am-panel" aria-labelledby="yearly-editor-heading">
      <h2 id="yearly-editor-heading" ref={heading} tabIndex={-1}>{steps[step - 1]}</h2>
      <p className="am-meta">{module.code} · {module.program_code} {module.section} · {module.title} · {yearName} · Term {period.term}</p>
      <Steps labels={steps} current={step} />
      {error && <p role="alert" className="am-message am-error">{error}</p>}
      {step === 1 ? <>
        <form className="am-form-grid" onSubmit={(event) => {
          event.preventDefault();
          setLoading(true);
          setLecturers([]);
          setError("");
          setQuery({ search: input.trim() });
        }}>
          <div className="am-field"><label htmlFor="yearly-lecturer-search"><LocaleText>Lecturer username or email</LocaleText></label>
            <LocalizedInput id="yearly-lecturer-search" type="search" value={input} maxLength={254} onChange={(e) => setInput(e.target.value)} /></div>
          <div><button className="am-button" type="submit" disabled={loading}><LocaleText>Find lecturers</LocaleText></button></div>
        </form>
        {loading ? <p role="status"><LocaleText>Loading lecturers…</LocaleText></p> : lecturers.length > 0 ? (
          <fieldset className="am-form-grid"><legend><LocaleText>Lecturers</LocaleText></legend>
          {lecturers.map(row=><label key={row.id}><input type="checkbox" checked={team.includes(row.id)} onChange={()=>toggle(row.id,row.name ? row.name + " (" + row.username + ")" : row.username)}/> {row.name || row.username} · {row.username}</label>)}</fieldset>
        ) : !error && <p><LocaleText>No active lecturers match.</LocaleText></p>}
        <p>{team.map(id=>names[id]).join(", ")}</p>
        {hasMore && !loading && !error && <p className="am-meta"><LocaleText>Search by username or email to narrow the list.</LocaleText></p>}
        <div className="am-actions">
          <button className="am-button am-primary" type="button" disabled={!lecturer} onClick={() => setStep(2)}><LocaleText>Review assignment</LocaleText></button>
          <button className="am-button" type="button" onClick={onCancel}><LocaleText>Cancel</LocaleText></button>
        </div>
      </> : <>
        <dl className="am-review-list">
          <div><dt><LocaleText>Academic year</LocaleText></dt><dd>{yearName} · Term {period.term}</dd></div>
          <div><dt><LocaleText>Module</LocaleText></dt><dd>{module.code} · {module.program_code} {module.section} · {module.title}</dd></div>
          <div><dt><LocaleText>Current lecturer</LocaleText></dt><dd>{module.lecturer_label ?? "Unassigned"}</dd></div>
          <div><dt><LocaleText>New lecturer</LocaleText></dt><dd>{team.map(id=>names[id]).join(", ")}</dd></div>
        </dl>
        <p><LocaleText>This assignment applies to this term only.</LocaleText></p>
        <div className="am-actions">
          <button className="am-button" type="button" disabled={saving} onClick={() => { setError(""); setStep(1); }}><LocaleText>Back to lecturer</LocaleText></button>
          <button className="am-button am-primary" type="button" disabled={saving} onClick={() => void save()}>
            {saving ? "Saving…" : "Save assignment"}
          </button>
        </div>
      </>}
    </section>
  );
}

export function YearlyLecturers() {
  const [years, setYears] = useState<AcademicYearsRecord[]>();
  const [modulesCatalog, setModulesCatalog] = useState<ModulesRecord[]>();
  const [periods, setPeriods] = useState<AcademicPeriodsRecord[]>([]);
  const [year, setYear] = useState("");
  const [periodId, setPeriodId] = useState("");
  const [creating, setCreating] = useState(false);
  const [filters, setFilters] = useState(emptyFilters);
  const [applied, setApplied] = useState(emptyFilters);
  const [page, setPage] = useState(1);
  const [modules, setModules] = useState<ModuleAssignmentPage>();
  const [editing, setEditing] = useState<ModuleAssignmentModule>();
  const [optionsError, setOptionsError] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const returnFocus = useRef("");
  const selectedYear = years?.find(({ id }) => id === year);
  const selectedPeriod = periods.find((row) => row.id === periodId && row.academic_year_id === year);
  const yearPeriods = periods.filter((period) => period.academic_year_id === year);

  useEffect(() => {
    let active = true;
    const fail = (caught: unknown) => { if (active) setOptionsError(problem(caught)); };
    void listChoices<AcademicYearsRecord>("academic-years")
      .then((rows) => { if (active) setYears(rows); }).catch(fail);
    void listChoices<AcademicPeriodsRecord>("academic-periods").then((rows) => { if (active) setPeriods(rows); }).catch(fail);
    void listChoices<ModulesRecord>("modules")
      .then((rows) => { if (active) setModulesCatalog(rows); }).catch(fail);
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (!periodId) return;
    let active = true;
    const params = new URLSearchParams({ search: applied.search.trim(), page: String(page) });
    cohortParams(params,applied.program,applied.section);
    if (applied.semester) params.set("semester", applied.semester);
    void authenticatedFetch(`/academic-periods/${periodId}/module-assignments/?${params}`)
      .then(readJson<ModuleAssignmentPage>)
      .then((rows) => { if (active) setModules(rows); })
      .catch((caught: unknown) => { if (active) setError(problem(caught)); });
    return () => { active = false; };
  }, [periodId, applied, page]);

  function selectYear(id: string) {
    setYear(id);
    setPeriodId("");
    setPage(1);
    setModules(undefined);
    setNotice("");
    setError("");
  }

  function apply(next: typeof emptyFilters) {
    setPage(1);
    setModules(undefined);
    setError("");
    setNotice("");
    setApplied({ ...next });
  }

  function restoreFocus() {
    requestAnimationFrame(() => document.getElementById(returnFocus.current)?.focus());
  }

  if (creating) return <NewYear onCancel={() => { setCreating(false); restoreFocus(); }} onCreated={(item) => {
    setYears((rows) => [item, ...(rows ?? [])]);
    setCreating(false);
    selectYear(item.id);
    setNotice(`Created ${item.name}.`);
    restoreFocus();
  }} />;

  function closeEditor() {
    setEditing(undefined);
    restoreFocus();
  }

  if (editing && selectedPeriod && selectedYear) return <LecturerEditor period={selectedPeriod} yearName={selectedYear.name} module={editing} onCancel={closeEditor}
    onSaved={(receipt) => {
      setModules((current) => current && ({
        ...current, results: current.results.map((row) => assignmentKey(row) === assignmentKey(receipt)
          ? { ...row, ...receipt, module_offering_id: receipt.module_offering_id, lecturer_id: receipt.lecturer_id, lecturer_label: receipt.lecturer_label } : row),
      }));
      closeEditor();
      setNotice(`${editing.code} ${editing.program_code} ${editing.section} assigned to ${receipt.lecturer_label} for Term ${selectedPeriod?.term}.`);
    }} />;

  return (
    <section className="am-panel" aria-labelledby="yearly-heading">
      <div className="am-page-head"><div>
        <h2 id="yearly-heading"><LocaleText>Module assignments</LocaleText></h2>
        <p><LocaleText>Assign lecturers to each program and section for this term.</LocaleText></p>
      </div>
      <button id="yearly-new-button" type="button" className="am-button" onClick={(event) => {
          returnFocus.current = event.currentTarget.id;
          setCreating(true);
        }}><LocaleText>New academic year</LocaleText></button></div>
      {optionsError && <p role="alert" className="am-message am-error">{optionsError}</p>}
      {notice && <p role="status" className="am-message am-good">{notice}</p>}
      <div className="am-form-grid">
      <div className="am-field"><label htmlFor="yearly-select"><LocaleText>Academic year</LocaleText></label>
        <select id="yearly-select" value={year} disabled={!years} onChange={(e) => { selectYear(e.target.value); }}>
          <option value="">{years ? "Select academic year" : "Loading academic years…"}</option>
          {years?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
        </select></div>
      {selectedYear && <div className="am-field"><label htmlFor="assignment-term"><LocaleText>Term</LocaleText></label>
        <select id="assignment-term" value={periodId} onChange={(e) => { setPeriodId(e.target.value); setPage(1); setNotice(""); setError(""); setModules(undefined); }}>
          <option value="">Select term</option>{yearPeriods.map((period) => <option key={period.id} value={period.id}>Term {period.term}</option>)}
        </select></div>}
      </div>
      {selectedYear && selectedPeriod && <>
        <form className="am-form-grid" onSubmit={(event) => { event.preventDefault(); apply(filters); }}>
          <div className="am-field"><label htmlFor="yearly-module-search"><LocaleText>Module code or title</LocaleText></label>
            <LocalizedInput id="yearly-module-search" type="search" value={filters.search} maxLength={150}
              onChange={(e) => setFilters({ ...filters, search: e.target.value })} /></div>
          <div className="am-field"><label htmlFor="yearly-program"><LocaleText>Program</LocaleText></label>
            <select id="yearly-program" value={filters.program} onChange={(event)=>setFilters({...filters,program:event.target.value})}>
              <option value=""><LocaleText>All programs</LocaleText></option>{["CST","CS","CT"].map(code=><option key={code}>{code}</option>)}
            </select>
          </div>
          <div className="am-field"><label htmlFor="yearly-section"><LocaleText>Section</LocaleText></label>
            <LocalizedInput id="yearly-section" aria-describedby="section-help" value={filters.section} maxLength={12} placeholder="A, B, C…" onChange={(event)=>setFilters({...filters,section:event.target.value})}/>
          </div>
          <div className="am-field"><label htmlFor="yearly-semester"><LocaleText>Semester</LocaleText></label>
            <select id="yearly-semester" value={filters.semester} disabled={!modulesCatalog}
              onChange={(e) => setFilters({ ...filters, semester: e.target.value })}>
              <option value="">All semesters</option>
              {[...new Set((modulesCatalog ?? []).map((row) => row.semester))].sort((a,b) => a-b).map((value) => <option key={value} value={value}>{value}</option>)}
            </select></div>
          <div className="am-summary-row" style={{ gridColumn: "1 / -1" }}>
            <p className="am-meta" id="section-help"><LocaleText>Enter a section to plan a class. Leave empty for all, or use * for unsplit.</LocaleText></p>
            <div className="am-actions">
            <button className="am-button am-primary" type="submit"><LocaleText>Apply filters</LocaleText></button>
            <button className="am-button" type="button" onClick={() => { setFilters(emptyFilters); apply(emptyFilters); }}><LocaleText>Clear</LocaleText></button>
            </div>
          </div>
        </form>
        {error && <p role="alert" className="am-message am-error">{error}</p>}
        {!modules && !error && <p role="status"><LocaleText>Loading modules…</LocaleText></p>}
        {modules && <>
          <p role="status" className="am-meta">{count(modules.count, "module")}</p>
          {modules.results.length ? <div className="am-table-wrap">
            <table role="table" aria-label="Module assignments" className="am-table am-assignments">
              <thead role="rowgroup"><tr role="row">
                <th scope="col" role="columnheader"><LocaleText>Module</LocaleText></th><th scope="col" role="columnheader"><LocaleText>Assigned lecturer</LocaleText></th>
                <th scope="col" role="columnheader"><LocaleText>Assignment</LocaleText></th>
              </tr></thead>
              <tbody role="rowgroup">{modules.results.map((module) => <tr role="row" key={assignmentKey(module)}>
                <th scope="row" role="rowheader">{module.code} <span className="am-badge">{module.program_code} {module.section || (module.program_code !== "LEGACY" && <LocaleText>Unsplit</LocaleText>)}</span><div className="am-meta">{module.title}</div></th>
                <td role="cell" data-label="Assigned lecturer"><span className={`am-badge ${module.lecturer_id ? "am-good" : "am-warn"}`}>
                  {module.lecturer_label ?? "Unassigned"}</span></td>
                <td role="cell" data-label="Assignment">
                  <button id={`yearly-module-${assignmentKey(module)}`} className="am-button" type="button"
                    aria-label={`${module.lecturer_id ? "Change" : "Assign"} lecturer for ${module.code} ${module.program_code} ${module.section}`} disabled={module.program_code==="LEGACY"}
                    onClick={(event) => {
                      returnFocus.current = event.currentTarget.id;
                      setNotice("");
                      setEditing(module);
                    }}>{module.lecturer_id ? "Change" : "Assign"}</button>
                </td>
              </tr>)}</tbody>
            </table>
          </div> : <p><LocaleText>No modules match these filters.</LocaleText></p>}
          <Pager page={page} previous={modules.previous} next={modules.next} onChange={(next) => {
            setModules(undefined); setError(""); setPage(next);
          }} />
        </>}
      </>}
    </section>
  );
}
