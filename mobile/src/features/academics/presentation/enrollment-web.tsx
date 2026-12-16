import { LocaleText, LocalizedInput } from "@/shared/i18n/localized-text";
import { useEffect, useState, type FormEvent } from "react";
import { useAppTheme } from "@/shared/theme/theme-provider";

import { authenticatedFetch } from "@/features/auth/data/authenticated-fetch";
import { readJson } from "@/shared/api/client";
import type {
  CurriculumSemestersRecord, EnrollmentDirectoryPage, EnrollmentStudentOption, EnrollmentStudentOptionPage,
  SectionsRecord, SemesterEnrollmentsInput, SemesterEnrollmentsRecord,
} from "@/shared/api/generated";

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
              setPeriod(event.target.value); setStage(""); setSection("");
            }}>
              <option value=""><LocaleText>Choose a term</LocaleText></option>
              {periods.map((row) => <option key={row.id} value={row.id}>{row.label}</option>)}
            </select>
          </div>
          <div className="am-field"><label htmlFor="enroll-stage"><LocaleText>Curriculum semester</LocaleText></label>
            <select id="enroll-stage" disabled={!period} value={stage} required onChange={(event) => {
              setStage(event.target.value); setSection("");
            }}>
              <option value=""><LocaleText>Choose a semester</LocaleText></option>
              {stageOptions.map((row) => <option key={row.id} value={row.id}>{stageLabel(row)}</option>)}
            </select>
          </div>
          <div className="am-field"><label htmlFor="enroll-section"><LocaleText>Section</LocaleText></label>
            <select id="enroll-section" disabled={!stage} value={section} required onChange={(event) => setSection(event.target.value)}>
              <option value=""><LocaleText>Choose a section</LocaleText></option>
              {sectionOptions.map((row) => <option key={row.id} value={row.id}>{row.name}</option>)}
            </select>
          </div>
          <div className="am-field"><label htmlFor="enroll-roll"><LocaleText>Roll number</LocaleText></label>
            <LocalizedInput id="enroll-roll" value={roll} maxLength={32} required onChange={(event) => setRoll(event.target.value)} />
          </div>
        </div>
        {period && !periodSections.length && <p><LocaleText>No sections are set up for this term.</LocaleText></p>}
        <div className="am-actions">
          <button className="am-button" type="button" onClick={() => setStep(1)}><LocaleText>Back to student</LocaleText></button>
          <button className="am-button am-primary" type="submit" disabled={!period || !stage || !section || !roll.trim()}><LocaleText>Review enrollment</LocaleText></button>
        </div>
      </form>}
      {step === 3 && <>
        <dl className="am-review-list">
          <div><dt><LocaleText>Student</LocaleText></dt><dd>{student && studentLabel(student)}</dd></div>
          <div><dt><LocaleText>Term</LocaleText></dt><dd>{periods.find((row) => row.id === period)?.label}</dd></div>
          <div><dt><LocaleText>Curriculum</LocaleText></dt><dd>{stageOptions.filter((row) => row.id === stage).map(stageLabel)}</dd></div>
          <div><dt><LocaleText>Section</LocaleText></dt><dd>{sectionOptions.find((row) => row.id === section)?.name}</dd></div>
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
  const palette = useAppTheme().palette;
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
        <div><h1><LocaleText>Enrollment</LocaleText></h1><p><LocaleText>Find students and place them in an academic term.</LocaleText></p></div>
        {mode === "directory" && <div className="am-actions">
          <button className="am-button" type="button" onClick={() => { setNotice(""); setMode("import"); }}><LocaleText>Bulk import</LocaleText></button>
          <button className="am-button am-primary" type="button" disabled={!periods || !!catalogError}
            onClick={() => { setNotice(""); setMode("add"); }}><LocaleText>Enroll student</LocaleText></button>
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
        <h2><LocaleText>Bulk import placements</LocaleText></h2>
        <ImportEditor palette={palette} close={close} saved={() => {
          setRevision((current) => current + 1); setNotice("Placements imported."); close();
        }} />
      </section>}
      {mode === "directory" && <section className="am-panel">
        <form className="am-form-grid" onSubmit={(event) => { event.preventDefault(); setNotice(""); apply(filters); }}>
          <div className="am-field"><label htmlFor="enrolled-search"><LocaleText>Student or roll number</LocaleText></label>
            <LocalizedInput id="enrolled-search" type="search" value={filters.search} maxLength={301}
              onChange={(event) => setFilters({ ...filters, search: event.target.value })} />
          </div>
          <div className="am-field"><label htmlFor="enrolled-term"><LocaleText>Academic term</LocaleText></label>
            <select id="enrolled-term" value={filters.academic_period_id}
              onChange={(event) => setFilters({ ...filters, academic_period_id: event.target.value, section_id: "" })}>
              <option value=""><LocaleText>All terms</LocaleText></option>
              {periods?.map((row) => <option key={row.id} value={row.id}>{row.label}</option>)}
            </select>
          </div>
          <div className="am-field"><label htmlFor="enrolled-section"><LocaleText>Section</LocaleText></label>
            <select id="enrolled-section" value={filters.section_id} disabled={!filters.academic_period_id}
              onChange={(event) => setFilters({ ...filters, section_id: event.target.value })}>
              <option value=""><LocaleText>All sections</LocaleText></option>
              {controlSections.map((row) => <option key={row.id} value={row.id}>{row.name}</option>)}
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
                <th scope="col" role="columnheader"><LocaleText>Curriculum</LocaleText></th><th scope="col" role="columnheader"><LocaleText>Section</LocaleText></th>
                <th scope="col" role="columnheader"><LocaleText>Roll number</LocaleText></th>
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
            </table></div> : <p><LocaleText>No enrollments match these filters.</LocaleText></p>}
            <Pager page={page} previous={data.previous} next={data.next} onChange={(next) => {
              setData(undefined); setPage(next); setError("");
            }} />
          </>}
      </section>}
    </div>
  );
}
