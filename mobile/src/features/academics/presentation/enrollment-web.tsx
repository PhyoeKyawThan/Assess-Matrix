import { LocaleText, LocalizedInput } from "@/shared/i18n/localized-text";
import { useEffect, useState, type FormEvent } from "react";

import { authenticatedFetch } from "@/features/auth/data/authenticated-fetch";
import { readJson } from "@/shared/api/client";
import type {
  EnrollmentDirectoryPage, EnrollmentStudentOption, EnrollmentStudentOptionPage,
  ModulesRecord, SemesterEnrollmentsInput, SemesterEnrollmentsRecord,
} from "@/shared/api/generated";

import { listChoices, saveCatalog } from "../data/catalog-api";
import { EnrollmentExcelImport } from "./enrollment-excel-import";
import { Pager, Steps, problem, useAcademicTerms } from "./web-placement";

const blankFilters = { section: "", search: "", academic_period_id: "", program_code: "", semester: "" };
const studentLabel = (student: EnrollmentStudentOption) => student.name
  ? `${student.name} (${student.username})` : student.username;
function EnrollmentWizard({ periods, close, onSaved }: {
  periods: NonNullable<ReturnType<typeof useAcademicTerms>["periods"]>;
  close: () => void; onSaved: (student: EnrollmentStudentOption) => void;
}) {
  const [step, setStep] = useState(1);
  const [query, setQuery] = useState("");
  const [lookup, setLookup] = useState<{search: string; page: number}>();
  const [result, setResult] = useState<EnrollmentStudentOptionPage>();
  const [student, setStudent] = useState<EnrollmentStudentOption>();
  const [modules, setModules] = useState<ModulesRecord[]>([]);
  const [period, setPeriod] = useState("");
  const [section, setSection] = useState("");
  const [programCode, setProgramCode] = useState("");
  const [semester, setSemester] = useState("");
  const [roll, setRoll] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const programOptions = [...new Set(modules.flatMap((row) => row.program_codes ?? []))].sort();
  const semesterOptions = [...new Set(modules
    .filter((row) => row.program_codes?.includes(programCode as "CS" | "CT" | "CST"))
    .map((row) => row.semester)
    .filter((value): value is number => value !== null))].sort((a, b) => a - b);

  useEffect(() => {
    let active = true;
    void listChoices<ModulesRecord>("modules")
      .then((rows) => { if (active) setModules(rows); })
      .catch((caught: unknown) => { if (active) setError(problem(caught)); });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (!lookup) return;
    let active = true;
    const params = new URLSearchParams({ search: lookup.search, page: String(lookup.page) });
    void authenticatedFetch(`/semester-enrollments/student-options/?${params}`)
      .then(readJson<EnrollmentStudentOptionPage>)
      .then((rows) => { if (active) setResult(rows); })
      .catch((caught: unknown) => { if (active) setError(problem(caught)); });
    return () => { active = false; };
  }, [lookup]);

  function search(event: FormEvent) {
    event.preventDefault();
    if (!query.trim()) return;
    setError("");
    setResult(undefined);
    setLookup({ search: query.trim(), page: 1 });
  }

  async function save() {
    if (!student || !programCode || !semester || !period || !roll.trim()) return;
    setBusy(true);
    setError("");
    try {
      const input: SemesterEnrollmentsInput = {
        student_id: student.id, academic_period_id: period, program_code: programCode as "CS" | "CT" | "CST",
        semester: Number(semester), roll_number: roll.trim(), section: section.trim().toUpperCase(),
      };
      await saveCatalog<SemesterEnrollmentsRecord>("semester-enrollments", input);
      onSaved(student);
    } catch (caught) {
      setError(problem(caught));
    } finally {
      setBusy(false);
    }
  }

  return <>
    <Steps labels={["Find student", "Choose placement", "Confirm"]} current={step} />
    <section className="am-panel" aria-labelledby="enrollment-step">
      <h2 id="enrollment-step">{["Find student", "Choose placement", "Confirm enrollment"][step - 1]}</h2>
      {step === 1 && <>
        <form onSubmit={search} className="am-form-grid">
          <div className="am-field">
            <label htmlFor="enroll-student-search"><LocaleText>Student username or full name</LocaleText></label>
            <LocalizedInput id="enroll-student-search" type="search" maxLength={301} value={query}
              onChange={(event) => setQuery(event.target.value)} required />
          </div>
          <button className="am-button am-primary" type="submit" disabled={!query.trim()}><LocaleText>Find students</LocaleText></button>
        </form>
        {lookup && !result && !error && <p role="status"><LocaleText>Searching students…</LocaleText></p>}
        {result && (result.results.length ? <>
          <div className="am-actions">{result.results.map((row) => (
            <button key={row.id} className="am-button" type="button" onClick={() => {
              setStudent(row); setError(""); setStep(2);
            }}>{studentLabel(row)}</button>
          ))}</div>
          <Pager page={lookup?.page ?? 1} previous={result.previous} next={result.next}
            onChange={(page) => { if (lookup) { setResult(undefined); setLookup({ ...lookup, page }); } }} />
        </> : <p><LocaleText>No active students match your search.</LocaleText></p>)}
      </>}
      {step === 2 && <form className="am-flow" onSubmit={(event) => {
        event.preventDefault(); setError(""); setStep(3);
      }}>
        <p>{student && studentLabel(student)}</p>
        <div className="am-form-grid">
          <div className="am-field"><label htmlFor="enroll-term"><LocaleText>Academic term</LocaleText></label>
            <select id="enroll-term" value={period} required onChange={(event) => {
              setPeriod(event.target.value);
            }}>
              <option value=""><LocaleText>Choose a term</LocaleText></option>
              {periods.map((row) => <option key={row.id} value={row.id}>{row.label}</option>)}
            </select>
          </div>
          <div className="am-field"><label htmlFor="enroll-program"><LocaleText>Program</LocaleText></label>
            <select id="enroll-program" value={programCode} required onChange={(event) => {
              setProgramCode(event.target.value); setSemester("");
            }}>
              <option value="">Choose a program</option>
              {programOptions.map((program) => <option key={program} value={program}>{program}</option>)}
            </select>
          </div>
          <div className="am-field"><label htmlFor="enroll-semester"><LocaleText>Available semester</LocaleText></label>
            <select id="enroll-semester" disabled={!programCode} value={semester} required onChange={(event) => {setSemester(event.target.value); }}>
              <option value="">Choose a semester</option>
              {semesterOptions.map((value) => <option key={value} value={value}>Semester {value}</option>)}
            </select>
          </div>

          <label className="am-field"><LocaleText>Section (optional)</LocaleText>
            <LocalizedInput value={section} maxLength={12} onChange={(e) => {setSection(e.target.value); }} placeholder="A, B, C…" />
          </label>
          <div className="am-field"><label htmlFor="enroll-roll"><LocaleText>Roll number</LocaleText></label>
            <LocalizedInput id="enroll-roll" value={roll} maxLength={32} required onChange={(event) => setRoll(event.target.value)} />
          </div>
        </div>
        {!modules.length && <p><LocaleText>No modules define available programs and semesters.</LocaleText></p>}
        <div className="am-actions">
          <button className="am-button" type="button" onClick={() => setStep(1)}><LocaleText>Back to student</LocaleText></button>
          <button className="am-button am-primary" type="submit" disabled={!period || !programCode || !semester || !roll.trim()}><LocaleText>Review enrollment</LocaleText></button>
        </div>
      </form>}
      {step === 3 && <>
        <dl className="am-review-list">
          <div><dt><LocaleText>Student</LocaleText></dt><dd>{student && studentLabel(student)}</dd></div>
          <div><dt><LocaleText>Term</LocaleText></dt><dd>{periods.find((row) => row.id === period)?.label}</dd></div>
          <div><dt><LocaleText>Program and semester</LocaleText></dt><dd>{programCode} · Semester {semester} · {section.trim().toUpperCase() || <LocaleText>Unsplit</LocaleText>}</dd></div>
          <div><dt><LocaleText>Roll number</LocaleText></dt><dd>{roll.trim()}</dd></div>
        </dl>
        <div className="am-actions">
          <button className="am-button" type="button" disabled={busy} onClick={() => { setError(""); setStep(2); }}><LocaleText>Edit placement</LocaleText></button>
          <button className="am-button am-primary" type="button" disabled={busy} onClick={() => void save()}>
            {busy ? "Confirming…" : "Confirm enrollment"}</button>
        </div>
      </>}
      {error && <p role="alert" className="am-message am-error">{error}</p>}
      <div><button className="am-button" disabled={busy} type="button" onClick={close}><LocaleText>Cancel enrollment</LocaleText></button></div>
    </section>
  </>;
}

export function EnrollmentWorkspace() {
  const { periods, error: termsError } = useAcademicTerms();
  const [filters, setFilters] = useState(blankFilters);
  const [applied, setApplied] = useState(blankFilters);
  const [page, setPage] = useState(1);
  const [change, setChange] = useState<{ id: string; section: string }>();
  const [moveError,setMoveError] = useState("");
  const [moving, setMoving] = useState(false);
  const [revision, setRevision] = useState(0);
  const [data, setData] = useState<EnrollmentDirectoryPage>();
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [mode, setMode] = useState<"directory" | "add" | "import">("directory");

  useEffect(() => {
    let active = true;
    const query = new URLSearchParams({ page: String(page) });
    Object.entries(applied).forEach(([key, value]) => { if (value.trim()) query.set(key, key === "section" && value.trim() === "*" ? "" : value.trim()); });
    void authenticatedFetch(`/semester-enrollments/?${query}`).then(readJson<EnrollmentDirectoryPage>)
      .then((rows) => { if (active) setData(rows); })
      .catch((caught: unknown) => { if (active) setError(problem(caught)); });
    return () => { active = false; };
  }, [applied, page, revision]);

  function apply(next: typeof blankFilters) {
    setError("");
    setData(undefined);
    setPage(1);
    setApplied({ ...next });
  }

  const close = () => setMode("directory");
  return (
    <div className="am-flow">
      <header className="am-page-head">
        <div><h1><LocaleText>Enrollment</LocaleText></h1><p><LocaleText>Find students and place them in an academic term.</LocaleText></p></div>
        {mode === "directory" && <div className="am-actions">
          <button className="am-button" type="button" onClick={() => { setNotice(""); setMode("import"); }}><LocaleText>Bulk import</LocaleText></button>
          <button className="am-button am-primary" type="button" disabled={!periods}
            onClick={() => { setNotice(""); setMode("add"); }}><LocaleText>Enroll student</LocaleText></button>
        </div>}
      </header>
      {termsError && <p role="alert" className="am-message am-error">{termsError}</p>}
      {notice && <p role="status" className="am-message am-good">{notice}</p>}
      {mode === "add" && periods && <EnrollmentWizard periods={periods} close={close}
        onSaved={(student) => {
          const next = { ...blankFilters, search: student.username };
          setFilters(next); apply(next); setNotice(`Enrolled ${studentLabel(student)}.`); close();
        }} />}
      {mode === "import" && <section className="am-panel">
        <h2><LocaleText>Bulk import placements</LocaleText></h2>
        <EnrollmentExcelImport onClose={close} onSaved={(count) => {
          setRevision((current) => current + 1); setNotice(`Imported ${count} placement${count === 1 ? "" : "s"}.`); close();
        }} />
      </section>}
      {mode === "directory" && <dl className="am-student-metrics">
        <div><dt><LocaleText>Matching enrollments</LocaleText></dt><dd>{data?.count ?? "—"}</dd></div>
        <div><dt><LocaleText>Academic term</LocaleText></dt><dd>{periods?.find((period) => period.id === applied.academic_period_id)?.label ?? <LocaleText>All terms</LocaleText>}</dd></div>
        <div><dt><LocaleText>Program</LocaleText></dt><dd>{applied.program_code || <LocaleText>All programs</LocaleText>}</dd></div>
      </dl>}
      {mode === "directory" && <section className="am-panel">
        <form className="am-form-grid" onSubmit={(event) => { event.preventDefault(); setNotice(""); apply(filters); }}>
          <div className="am-field"><label htmlFor="enrolled-search"><LocaleText>Student or roll number</LocaleText></label>
            <LocalizedInput id="enrolled-search" type="search" value={filters.search} maxLength={301}
              onChange={(event) => setFilters({ ...filters, search: event.target.value })} />
          </div>
          <div className="am-field"><label htmlFor="enrolled-term"><LocaleText>Academic term</LocaleText></label>
            <select id="enrolled-term" value={filters.academic_period_id}
              onChange={(event) => setFilters({ ...filters, academic_period_id: event.target.value })}>
              <option value=""><LocaleText>All terms</LocaleText></option>
              {periods?.map((row) => <option key={row.id} value={row.id}>{row.label}</option>)}
            </select>
          </div>
          <div className="am-field"><label htmlFor="enrolled-program"><LocaleText>Program</LocaleText></label>
            <select id="enrolled-program" value={filters.program_code}
              onChange={(event) => setFilters({ ...filters, program_code: event.target.value, semester: "" })}>
              <option value=""><LocaleText>All programs</LocaleText></option>
              {["CS", "CT", "CST"].map((row) => <option key={row} value={row}>{row}</option>)}
            </select>
          </div>
          <label className="am-field"><LocaleText>Section</LocaleText>
            <LocalizedInput maxLength={12} value={filters.section} onChange={(e) => setFilters({...filters, section:e.target.value})}/>
            <small><LocaleText>Leave empty for all, or use * for unsplit.</LocaleText></small>
          </label>
          <div className="am-field"><label htmlFor="enrolled-semester"><LocaleText>Semester</LocaleText></label>
            <select id="enrolled-semester" value={filters.semester}
              onChange={(event) => setFilters({ ...filters, semester: event.target.value })}>
              <option value=""><LocaleText>All semesters</LocaleText></option>
              {[1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map((row) => <option key={row} value={row}>{row}</option>)}
            </select>
          </div>
          <div className="am-actions">
            <button className="am-button am-primary" type="submit"><LocaleText>Apply filters</LocaleText></button>
            <button className="am-button" type="button" onClick={() => {
              setFilters(blankFilters); setNotice(""); apply(blankFilters);
            }}><LocaleText>Clear</LocaleText></button>
          </div>
        </form>
        {error ? <p role="alert" className="am-message am-error">{error}</p> :
          !data ? <p role="status"><LocaleText>Loading enrollments…</LocaleText></p> : <>
            <p role="status" className="am-meta">{data.count} {data.count === 1 ? "enrollment" : "enrollments"}</p>
            {data.results.length ? <div className="am-table-wrap"><table className="am-table" role="table" aria-label="Enrollments">
              <thead role="rowgroup"><tr role="row">
                <th scope="col" role="columnheader"><LocaleText>Student</LocaleText></th><th scope="col" role="columnheader"><LocaleText>Academic term</LocaleText></th>
                <th scope="col" role="columnheader"><LocaleText>Program and semester</LocaleText></th>
                <th scope="col" role="columnheader"><LocaleText>Roll number</LocaleText></th>
              </tr></thead><tbody role="rowgroup">{data.results.map((row) => (
                <tr role="row" key={row.id}>
                  <th scope="row" role="rowheader">{row.student_name || row.username}
                    {row.student_name && <div className="am-meta">{row.username}</div>}</th>
                  <td role="cell" data-label="Academic term">{row.academic_year} · Term {row.term}</td>
                  <td role="cell" data-label="Program and semester"><span className="am-badge">{row.program_code} · Semester {row.semester} · {row.section || <LocaleText>Unsplit</LocaleText>}</span>
                  {change?.id === row.id ? <form onSubmit={async (event) => {
                    event.preventDefault();
                    setMoving(true); setNotice(""); setMoveError("");
                    try {
                      await authenticatedFetch(`/semester-enrollments/${row.id}/`, {method:"PATCH", body:JSON.stringify({section:change.section.trim(),expected_section:row.section})}).then(readJson<SemesterEnrollmentsRecord>);
                      setChange(undefined); setRevision((value) => value + 1);
                    } catch(caught) {setMoveError(problem(caught));} finally {setMoving(false);}
                  }}>
                    <label className="am-field"><LocaleText>Section (optional)</LocaleText>
                      <LocalizedInput value={change.section} maxLength={12} onChange={(e)=>setChange({id:row.id,section:e.target.value})} />
                    </label>
                    {moveError && <p role="alert" className="am-error">{moveError}</p>}
                    <button className="am-button am-primary" disabled={moving}><LocaleText>Save</LocaleText></button>
                    <button type="button" className="am-button" disabled={moving} onClick={()=>setChange(undefined)}><LocaleText>Cancel</LocaleText></button>
                  </form> : <button className="am-button" disabled={moving} onClick={()=>{setMoveError("");setChange({id:row.id,section:row.section});}}><LocaleText>Change section</LocaleText></button>}</td>
                  <td role="cell" data-label="Roll number">{row.roll_number}</td>
                </tr>
              ))}</tbody>
            </table></div> : <p><LocaleText>No enrollments match these filters.</LocaleText></p>}
            <Pager page={page} previous={data.previous} next={data.next} onChange={(next) => {
              setData(undefined); setPage(next); setError("");
            }} />
          </>}
      </section>}
    </div>
  );
}
