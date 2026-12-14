import { useEffect, useState, type FormEvent } from "react";
import { useColorScheme } from "react-native";

import { authenticatedFetch } from "@/features/auth/data/authenticated-fetch";
import { readJson } from "@/shared/api/client";
import type {
  CurriculumSemestersRecord, EnrollmentDirectoryPage, EnrollmentStudentOption, EnrollmentStudentOptionPage,
  SectionsRecord, SemesterEnrollmentsInput, SemesterEnrollmentsRecord,
} from "@/shared/api/generated";
import { color, darkColor } from "@/shared/theme/tokens";

import { listChoices, saveCatalog } from "../data/catalog-api";
import { ImportEditor } from "./catalog-screen";
import { Pager, Steps, problem, useAcademicTerms } from "./web-placement";

const blankFilters = { search: "", academic_period_id: "", section_id: "" };
const studentLabel = (student: EnrollmentStudentOption) => student.name
  ? `${student.name} (${student.username})` : student.username;
const stageLabel = (stage: CurriculumSemestersRecord) =>
  `${stage.program_code} · Semester ${(stage.study_year - 1) * 2 + stage.term} · ${stage.curriculum_version}`;

function EnrollmentWizard({ sections, periods, close, onSaved }: {
  sections: SectionsRecord[]; periods: NonNullable<ReturnType<typeof useAcademicTerms>["periods"]>;
  close: () => void; onSaved: (student: EnrollmentStudentOption) => void;
}) {
  const [step, setStep] = useState(1);
  const [query, setQuery] = useState("");
  const [lookup, setLookup] = useState<{search: string; page: number}>();
  const [result, setResult] = useState<EnrollmentStudentOptionPage>();
  const [student, setStudent] = useState<EnrollmentStudentOption>();
  const [stages, setStages] = useState<CurriculumSemestersRecord[]>([]);
  const [period, setPeriod] = useState("");
  const [stage, setStage] = useState("");
  const [section, setSection] = useState("");
  const [roll, setRoll] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const periodSections = sections.filter((row) => row.academic_period_id === period);
  const stageOptions = stages.filter((row) => periodSections.some((group) => group.curriculum_semester_id === row.id));
  const sectionOptions = periodSections.filter((row) => row.curriculum_semester_id === stage);

  useEffect(() => {
    let active = true;
    void listChoices<CurriculumSemestersRecord>("curriculum-semesters")
      .then((rows) => { if (active) setStages(rows); })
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
    if (!student || !section || !stage || !period || !roll.trim()) return;
    setBusy(true);
    setError("");
    try {
      const input: SemesterEnrollmentsInput = {
        student_id: student.id, academic_period_id: period, curriculum_semester_id: stage,
        section_id: section, roll_number: roll.trim(),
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
            <label htmlFor="enroll-student-search">Student username or full name</label>
            <input id="enroll-student-search" type="search" maxLength={301} value={query}
              onChange={(event) => setQuery(event.target.value)} required />
          </div>
          <button className="am-button am-primary" type="submit" disabled={!query.trim()}>Find students</button>
        </form>
        {lookup && !result && !error && <p role="status">Searching students…</p>}
        {result && (result.results.length ? <>
          <div className="am-actions">{result.results.map((row) => (
            <button key={row.id} className="am-button" type="button" onClick={() => {
              setStudent(row); setError(""); setStep(2);
            }}>{studentLabel(row)}</button>
          ))}</div>
          <Pager page={lookup?.page ?? 1} previous={result.previous} next={result.next}
            onChange={(page) => { if (lookup) { setResult(undefined); setLookup({ ...lookup, page }); } }} />
        </> : <p>No active students match your search.</p>)}
      </>}
      {step === 2 && <form className="am-flow" onSubmit={(event) => {
        event.preventDefault(); setError(""); setStep(3);
      }}>
        <p>{student && studentLabel(student)}</p>
        <div className="am-form-grid">
          <div className="am-field"><label htmlFor="enroll-term">Academic term</label>
            <select id="enroll-term" value={period} required onChange={(event) => {
              setPeriod(event.target.value); setStage(""); setSection("");
            }}>
              <option value="">Choose a term</option>
              {periods.map((row) => <option key={row.id} value={row.id}>{row.label}</option>)}
            </select>
          </div>
          <div className="am-field"><label htmlFor="enroll-stage">Curriculum semester</label>
            <select id="enroll-stage" disabled={!period} value={stage} required onChange={(event) => {
              setStage(event.target.value); setSection("");
            }}>
              <option value="">Choose a semester</option>
              {stageOptions.map((row) => <option key={row.id} value={row.id}>{stageLabel(row)}</option>)}
            </select>
          </div>
          <div className="am-field"><label htmlFor="enroll-section">Section</label>
            <select id="enroll-section" disabled={!stage} value={section} required onChange={(event) => setSection(event.target.value)}>
              <option value="">Choose a section</option>
              {sectionOptions.map((row) => <option key={row.id} value={row.id}>{row.name}</option>)}
            </select>
          </div>
          <div className="am-field"><label htmlFor="enroll-roll">Roll number</label>
            <input id="enroll-roll" value={roll} maxLength={32} required onChange={(event) => setRoll(event.target.value)} />
          </div>
        </div>
        {period && !periodSections.length && <p>No sections are set up for this term.</p>}
        <div className="am-actions">
          <button className="am-button" type="button" onClick={() => setStep(1)}>Back to student</button>
          <button className="am-button am-primary" type="submit" disabled={!period || !stage || !section || !roll.trim()}>Review enrollment</button>
        </div>
      </form>}
      {step === 3 && <>
        <dl className="am-review-list">
          <div><dt>Student</dt><dd>{student && studentLabel(student)}</dd></div>
          <div><dt>Term</dt><dd>{periods.find((row) => row.id === period)?.label}</dd></div>
          <div><dt>Curriculum</dt><dd>{stageOptions.filter((row) => row.id === stage).map(stageLabel)}</dd></div>
          <div><dt>Section</dt><dd>{sectionOptions.find((row) => row.id === section)?.name}</dd></div>
          <div><dt>Roll number</dt><dd>{roll.trim()}</dd></div>
        </dl>
        <div className="am-actions">
          <button className="am-button" type="button" disabled={busy} onClick={() => { setError(""); setStep(2); }}>Edit placement</button>
          <button className="am-button am-primary" type="button" disabled={busy} onClick={() => void save()}>
            {busy ? "Confirming…" : "Confirm enrollment"}</button>
        </div>
      </>}
      {error && <p role="alert" className="am-message am-error">{error}</p>}
      <div><button className="am-button" disabled={busy} type="button" onClick={close}>Cancel enrollment</button></div>
    </section>
  </>;
}

export function EnrollmentWorkspace() {
  const { periods, error: termsError } = useAcademicTerms();
  const palette = useColorScheme() === "dark" ? darkColor : color;
  const [sections, setSections] = useState<SectionsRecord[]>([]);
  const [filters, setFilters] = useState(blankFilters);
  const [applied, setApplied] = useState(blankFilters);
  const [page, setPage] = useState(1);
  const [revision, setRevision] = useState(0);
  const [data, setData] = useState<EnrollmentDirectoryPage>();
  const [error, setError] = useState("");
  const [catalogError, setCatalogError] = useState("");
  const [notice, setNotice] = useState("");
  const [mode, setMode] = useState<"directory" | "add" | "import">("directory");

  useEffect(() => {
    let active = true;
    void listChoices<SectionsRecord>("sections").then((rows) => { if (active) setSections(rows); })
      .catch((caught: unknown) => { if (active) setCatalogError(problem(caught)); });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    let active = true;
    const query = new URLSearchParams({ page: String(page) });
    Object.entries(applied).forEach(([key, value]) => { if (value.trim()) query.set(key, value.trim()); });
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
  const controlSections = filters.academic_period_id
    ? sections.filter((row) => row.academic_period_id === filters.academic_period_id) : sections;
  return (
    <div className="am-flow">
      <header className="am-page-head">
        <div><h1>Enrollment</h1><p>Find students and place them in an academic term.</p></div>
        {mode === "directory" && <div className="am-actions">
          <button className="am-button" type="button" onClick={() => { setNotice(""); setMode("import"); }}>Bulk import</button>
          <button className="am-button am-primary" type="button" disabled={!periods || !!catalogError}
            onClick={() => { setNotice(""); setMode("add"); }}>Enroll student</button>
        </div>}
      </header>
      {(termsError || catalogError) && <p role="alert" className="am-message am-error">{termsError || catalogError}</p>}
      {notice && <p role="status" className="am-message am-good">{notice}</p>}
      {mode === "add" && periods && <EnrollmentWizard periods={periods} sections={sections} close={close}
        onSaved={(student) => {
          const next = { ...blankFilters, search: student.username };
          setFilters(next); apply(next); setNotice(`Enrolled ${studentLabel(student)}.`); close();
        }} />}
      {mode === "import" && <section className="am-panel">
        <h2>Bulk import placements</h2>
        <ImportEditor palette={palette} close={close} saved={() => {
          setRevision((current) => current + 1); setNotice("Placements imported."); close();
        }} />
      </section>}
      {mode === "directory" && <section className="am-panel">
        <form className="am-form-grid" onSubmit={(event) => { event.preventDefault(); setNotice(""); apply(filters); }}>
          <div className="am-field"><label htmlFor="enrolled-search">Student or roll number</label>
            <input id="enrolled-search" type="search" value={filters.search} maxLength={301}
              onChange={(event) => setFilters({ ...filters, search: event.target.value })} />
          </div>
          <div className="am-field"><label htmlFor="enrolled-term">Academic term</label>
            <select id="enrolled-term" value={filters.academic_period_id}
              onChange={(event) => setFilters({ ...filters, academic_period_id: event.target.value, section_id: "" })}>
              <option value="">All terms</option>
              {periods?.map((row) => <option key={row.id} value={row.id}>{row.label}</option>)}
            </select>
          </div>
          <div className="am-field"><label htmlFor="enrolled-section">Section</label>
            <select id="enrolled-section" value={filters.section_id} disabled={!filters.academic_period_id}
              onChange={(event) => setFilters({ ...filters, section_id: event.target.value })}>
              <option value="">All sections</option>
              {controlSections.map((row) => <option key={row.id} value={row.id}>{row.name}</option>)}
            </select>
          </div>
          <div className="am-actions">
            <button className="am-button am-primary" type="submit">Apply filters</button>
            <button className="am-button" type="button" onClick={() => {
              setFilters(blankFilters); setNotice(""); apply(blankFilters);
            }}>Clear</button>
          </div>
        </form>
        {error ? <p role="alert" className="am-message am-error">{error}</p> :
          !data ? <p role="status">Loading enrollments…</p> : <>
            <p role="status" className="am-meta">{data.count} {data.count === 1 ? "enrollment" : "enrollments"}</p>
            {data.results.length ? <div className="am-table-wrap"><table className="am-table" role="table" aria-label="Enrollments">
              <thead role="rowgroup"><tr role="row">
                <th scope="col" role="columnheader">Student</th><th scope="col" role="columnheader">Academic term</th>
                <th scope="col" role="columnheader">Curriculum</th><th scope="col" role="columnheader">Section</th>
                <th scope="col" role="columnheader">Roll number</th>
              </tr></thead><tbody role="rowgroup">{data.results.map((row) => (
                <tr role="row" key={row.id}>
                  <th scope="row" role="rowheader">{row.student_name || row.username}
                    {row.student_name && <div className="am-meta">{row.username}</div>}</th>
                  <td role="cell" data-label="Academic term">{row.academic_year} · Term {row.term}</td>
                  <td role="cell" data-label="Curriculum"><span className="am-badge">{row.program_code} · Semester {row.semester}</span></td>
                  <td role="cell" data-label="Section">{row.section_name}</td>
                  <td role="cell" data-label="Roll number">{row.roll_number}</td>
                </tr>
              ))}</tbody>
            </table></div> : <p>No enrollments match these filters.</p>}
            <Pager page={page} previous={data.previous} next={data.next} onChange={(next) => {
              setData(undefined); setPage(next); setError("");
            }} />
          </>}
      </section>}
    </div>
  );
}
