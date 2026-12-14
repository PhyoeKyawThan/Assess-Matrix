import { useEffect, useState, type FormEvent } from "react";

import { authenticatedFetch } from "@/features/auth/data/authenticated-fetch";
import { readJson } from "@/shared/api/client";
import type { AcademicPeriodsRecord, AcademicYearsRecord, TermPreparationChoice,
  TermPreparationInput, TermPreparationPage, TermPreparationReceipt, TermPreparationRow } from "@/shared/api/generated";

import { listChoices } from "../data/catalog-api";

type Period = AcademicPeriodsRecord & { label: string };
type Terms = Pick<TermPreparationInput, "source_period_id" | "target_period_id">;
type Choices = Record<string, TermPreparationChoice>;

function choicesForPage(rows: TermPreparationRow[]): Choices {
  return Object.fromEntries(rows.filter((row) => !row.target_enrollment_id).map((row) => {
    const outcome = row.saved_outcome ??
      (row.approved && row.promotion_sections.length ? "PROMOTE" : "PENDING");
    const section = outcome === "PROMOTE" && row.promotion_sections.length === 1
      ? row.promotion_sections[0]?.id : undefined;
    return [row.source_enrollment_id, { source_enrollment_id: row.source_enrollment_id,
      outcome, section_id: section, roll_number: row.roll_number }];
  }));
}

const problem = (error: unknown) => error instanceof Error ? error.message : "The request failed.";
const counted = (count: number, singular: string, plural = singular + "s") =>
  `${count} ${count === 1 ? singular : plural}`;

function ReviewRow({ row, choice, change }: {
  row: TermPreparationRow; choice?: TermPreparationChoice; change: (next: TermPreparationChoice) => void;
}) {
  const name = row.student_name === row.username ? row.username : `${row.student_name} (${row.username})`;
  const promote = !!choice && choice.outcome === "PROMOTE";
  const sections = promote ? row.promotion_sections : choice?.outcome === "REPEAT" ? row.repeat_sections : [];
  function setOutcome(outcome: TermPreparationChoice["outcome"]) {
    if (!choice) return;
    change({ ...choice, outcome, section_id: outcome === "PROMOTE" && row.promotion_sections.length === 1
      ? row.promotion_sections[0]?.id : undefined });
  }
  return (
    <tr>
      <th scope="row">{name}
        <div className="term-muted">{row.program} · Semester {row.semester} · {row.section} · {row.roll_number}</div>
      </th>
      <td>{row.target_enrollment_id ? "Enrolled" : <>
        {row.approved ? "Approved for promotion" : row.decision_reason ? "Promotion not approved" : "Awaiting decision"}
        {row.decision_reason && <div className="term-muted">{row.decision_reason}</div>}
      </>}</td>
      <td>{choice ? <>
        <label className="term-check">
          <input type="checkbox" checked={promote}
            disabled={!row.approved || !row.promotion_sections.length}
            aria-label={`Promote ${row.username}`}
            onChange={(event) => setOutcome(event.target.checked ? "PROMOTE" : "PENDING")} />
          Promote
        </label>
        {!promote && <select aria-label={`If not promoted: ${row.username}`} value={choice.outcome}
          onChange={(event) => setOutcome(event.target.value === "REPEAT" ? "REPEAT" : "PENDING")}>
          <option value="PENDING">Pending</option>
          <option value="REPEAT">Repeat</option>
        </select>}
        {row.saved_outcome && <div className="term-muted">Last saved: {row.saved_outcome.toLowerCase()}</div>}
      </> : row.saved_outcome === "REPEAT" ? "Repeat enrolled" : "Placement confirmed"}</td>
      <td>{choice && choice.outcome !== "PENDING" ? <>
        {sections.length > 0 ? <select aria-label={`Destination for ${row.username}`} value={choice.section_id ?? ""}
          onChange={(event) => change({ ...choice, section_id: event.target.value || undefined })}>
          <option value="">{promote ? "Select a section" : "Defer repeat"}</option>
          {sections.map((section) => <option key={section.id} value={section.id}>{section.label}</option>)}
        </select> : <span>Repeat deferred until a compatible term</span>}
        {choice.section_id && <input aria-label={`New roll number for ${row.username}`}
          value={choice.roll_number ?? ""} maxLength={32}
          onChange={(event) => change({ ...choice, roll_number: event.target.value })} />}
      </> : "—"}</td>
    </tr>
  );
}

export function PrepareNextTerm() {
  const [periods, setPeriods] = useState<Period[]>();
  const [source, setSource] = useState("");
  const [target, setTarget] = useState("");
  const [terms, setTerms] = useState<Terms>();
  const [page, setPage] = useState(1);
  const [data, setData] = useState<TermPreparationPage>();
  const [choices, setChoices] = useState<Choices>({});
  const [error, setError] = useState("");
  const [receipt, setReceipt] = useState("");
  const [busy, setBusy] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const [revision, setRevision] = useState(0);
  const sourcePeriod = periods?.find((period) => period.id === source);
  const targetPeriods = periods?.filter((period) => sourcePeriod &&
    Date.parse(period.starts_at) >= Date.parse(sourcePeriod.ends_at));

  useEffect(() => {
    let active = true;
    void Promise.all([listChoices<AcademicPeriodsRecord>("academic-periods"),
      listChoices<AcademicYearsRecord>("academic-years")]).then(([rows, years]) => {
      if (active) setPeriods(rows.map((row) => ({
        ...row, label: `${years.find((year) => year.id === row.academic_year_id)?.name ?? row.starts_at.slice(0, 10)} · Term ${row.term}`,
      })));
    }).catch((caught: unknown) => { if (active) setError(problem(caught)); });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (!terms) return;
    let active = true;
    const query = new URLSearchParams({ ...terms, page: String(page), page_size: "20" });
    void authenticatedFetch(`/term-preparation/?${query}`).then(readJson<TermPreparationPage>).then((result) => {
      if (active) {
        setData(result);
        setChoices(choicesForPage(result.results));
      }
    }).catch((caught: unknown) => { if (active) setError(problem(caught)); });
    return () => { active = false; };
  }, [terms, page, revision]);

  function load(event: FormEvent) {
    event.preventDefault();
    if (!source || !target) return;
    setError("");
    setReceipt("");
    setData(undefined);
    setPage(1);
    setConfirm(false);
    setTerms({ source_period_id: source, target_period_id: target });
  }

  const reviewed = Object.values(choices);
  const placements = reviewed.filter((choice) => choice.section_id && choice.outcome !== "PENDING").length;
  const pending = reviewed.filter((choice) => choice.outcome === "PENDING").length;
  const deferred = reviewed.length - placements - pending;
  const missing = reviewed.some((choice) => (choice.outcome === "PROMOTE" && !choice.section_id) ||
    (choice.section_id && !choice.roll_number?.trim()));

  async function save() {
    if (!terms || missing || busy || !reviewed.length) return;
    setBusy(true);
    setError("");
    try {
      const payload: TermPreparationInput = { ...terms, choices: reviewed.map((choice) => ({
        source_enrollment_id: choice.source_enrollment_id, outcome: choice.outcome,
        ...(choice.section_id ? { section_id: choice.section_id, roll_number: choice.roll_number?.trim() } : {}),
      })) };
      const response = await authenticatedFetch("/term-preparation/", {
        method: "POST", body: JSON.stringify(payload),
      });
      const done = await readJson<TermPreparationReceipt>(response);
      const enrolled = done.results.filter((row) => row.enrollment_id).length;
      setReceipt(`${counted(enrolled, "enrollment")} confirmed. ${counted(done.results.length - enrolled, "review")} saved without enrollment.`);
      setConfirm(false);
      setData(undefined);
      setRevision((current) => current + 1);
    } catch (caught) {
      setError(problem(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="term-review">
      <style>{styles}</style>
      <h1>Prepare Next Term</h1>
      <form onSubmit={load}>
        <div className="term-field"><label htmlFor="term-source">Source term</label>
        <select id="term-source" value={source} disabled={busy} onChange={(e) => {
          setSource(e.target.value); setTarget(""); setTerms(undefined); setData(undefined); setConfirm(false); setReceipt(""); setError("");
        }} required>
          <option value="">Select source term</option>
          {periods?.map((period) => <option key={period.id} value={period.id}>{period.label}</option>)}
        </select></div>
        <div className="term-field"><label htmlFor="term-target">Target term</label>
        <select id="term-target" value={target} disabled={busy || !source} onChange={(e) => {
          setTarget(e.target.value); setTerms(undefined); setData(undefined); setConfirm(false); setReceipt(""); setError("");
        }} required>
          <option value="">Select later term</option>
          {targetPeriods?.map((period) => <option key={period.id} value={period.id}>{period.label}</option>)}
        </select></div>
        <button type="submit" disabled={busy || !source || !target}>Review students</button>
      </form>
      {error && <p role="alert">{error}</p>}
      {receipt && <p role="status">{receipt}</p>}
      {terms && !data && !error && <p role="status">Loading students…</p>}
      {data && (data.results.length ? <>
        <p>Students with an approved progression decision and a compatible destination are suggested for promotion.</p>
        <fieldset disabled={busy || confirm}>
          <legend>Term placements</legend>
          <div className="term-table">
            <table aria-label="Term placements">
              <thead><tr><th scope="col">Student</th><th scope="col">Eligibility</th><th scope="col">Decision</th><th scope="col">Destination</th></tr></thead>
              <tbody>{data.results.map((row) => <ReviewRow key={row.source_enrollment_id} row={row}
                choice={choices[row.source_enrollment_id]}
                change={(choice) => setChoices((current) => ({ ...current, [row.source_enrollment_id]: choice }))} />)}</tbody>
            </table>
          </div>
        </fieldset>
        {reviewed.length > 0 && <>
          {missing && <p>Select a section and enter a roll number for each proposed enrollment.</p>}
          {confirm ? <div className="term-actions">
            <p>{counted(placements, "enrollment")} · {pending} pending · {counted(deferred, "deferred repeat")}</p>
            <button type="button" disabled={busy} onClick={() => void save()}>Confirm enrollments</button>
            <button type="button" disabled={busy} onClick={() => setConfirm(false)}>Back to review</button>
          </div> : <button type="button" disabled={missing || busy} onClick={() => setConfirm(true)}>Review this page</button>}
        </>}
        {(data.previous || data.next) && <nav className="term-actions" aria-label="Student pages">
          <button type="button" disabled={!data.previous || busy || confirm} onClick={() => { setData(undefined); setPage(page - 1); }}>Previous</button>
          <span>Page {page}</span>
          <button type="button" disabled={!data.next || busy || confirm} onClick={() => { setData(undefined); setPage(page + 1); }}>Next</button>
        </nav>}
      </> : <p>No active students were found for these terms.</p>)}
    </div>
  );
}

const styles = `
.term-review { color: #102d40; }
.term-review h1 { font-size: 26px; margin: 0 0 16px; }
.term-review form, .term-actions { display: flex; align-items: end; flex-wrap: wrap; gap: 12px; margin: 12px 0; }
.term-field { display: grid; gap: 4px; max-width: 100%; }
.term-review button, .term-review select, .term-review input:not([type=checkbox]) { min-height: 44px; padding: 0 10px; border: 1px solid #8196a3; border-radius: 6px; font: inherit; color: inherit; background: #fff; max-width: 100%; box-sizing: border-box; }
.term-review button:disabled { opacity: .6; }
.term-review fieldset { border: 1px solid #8196a3; border-radius: 6px; min-width: 0; margin: 12px 0; }
.term-table { overflow: auto; }
.term-table table { min-width: 640px; width: 100%; border-collapse: collapse; }
.term-table th, .term-table td { padding: 8px; text-align: left; vertical-align: top; border-top: 1px solid #8196a3; }
.term-table select, .term-table input:not([type=checkbox]) { display: block; width: 100%; margin: 4px 0; }
.term-check { display: flex; align-items: center; min-height: 44px; gap: 8px; }
.term-muted { font-size: .9em; font-weight: normal; }
@media (prefers-color-scheme: dark) {
  .term-review { color: #f2f8fa; }
  .term-review button, .term-review select, .term-review input:not([type=checkbox]) { background: #132733; }
}
`;
