import { LocaleText, LocalizedInput } from "@/shared/i18n/localized-text";
import { useEffect, useState, type FormEvent } from "react";

import { authenticatedFetch } from "@/features/auth/data/authenticated-fetch";
import { readJson } from "@/shared/api/client";
import type { TermPreparationChoice,
  TermPreparationInput, TermPreparationPage, TermPreparationReceipt, TermPreparationRow } from "@/shared/api/generated";

import { Pager, Steps, problem, useAcademicTerms } from "./web-placement";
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
    <tr role="row">
      <th scope="row" role="rowheader">{name}
        <div className="am-meta">{row.program} · Semester {row.semester} · {row.section} · {row.roll_number}</div>
      </th>
      <td role="cell" data-label="Eligibility">{row.target_enrollment_id ? <span className="am-badge am-good"><LocaleText>Enrolled</LocaleText></span> : <>
        <span className={`am-badge ${row.approved ? "am-good" : "am-warn"}`}>
          {row.approved ? "Approved" : row.decision_reason ? "Not approved" : "Awaiting decision"}
        </span>
        {row.decision_reason && <div className="am-meta">{row.decision_reason}</div>}
      </>}</td>
      <td role="cell" data-label="Decision">{choice ? <>
        <label >
          <LocalizedInput type="checkbox" checked={promote}
            disabled={!row.approved || !row.promotion_sections.length}
            aria-label={`Promote ${row.username}`}
            onChange={(event) => setOutcome(event.target.checked ? "PROMOTE" : "PENDING")} /><LocaleText>Promote</LocaleText></label>
        {!promote && <select aria-label={`If not promoted: ${row.username}`} value={choice.outcome}
          onChange={(event) => setOutcome(event.target.value === "REPEAT" ? "REPEAT" : "PENDING")}>
          <option value="PENDING"><LocaleText>Pending</LocaleText></option>
          <option value="REPEAT"><LocaleText>Repeat</LocaleText></option>
        </select>}
        {row.saved_outcome && <div className="am-meta">Last saved: {row.saved_outcome.toLowerCase()}</div>}
      </> : row.saved_outcome === "REPEAT" ? "Repeat enrolled" : "Placement confirmed"}</td>
      <td role="cell" data-label="Destination">{choice && choice.outcome !== "PENDING" ? <>
        {sections.length > 0 ? <select aria-label={`Destination for ${row.username}`} value={choice.section_id ?? ""}
          onChange={(event) => change({ ...choice, section_id: event.target.value || undefined })}>
          <option value="">{promote ? "Select a section" : "Defer repeat"}</option>
          {sections.map((section) => <option key={section.id} value={section.id}>{section.label}</option>)}
        </select> : <span><LocaleText>Repeat deferred until a compatible term</LocaleText></span>}
        {choice.section_id && <LocalizedInput aria-label={`New roll number for ${row.username}`}
          value={choice.roll_number ?? ""} maxLength={32}
          onChange={(event) => change({ ...choice, roll_number: event.target.value })} />}
      </> : "—"}</td>
    </tr>
  );
}

const blankFilters = { search: "", status: "" };
const columns = ["Student", "Eligibility", "Decision", "Destination"] as const;
const steps = ["Choose terms", "Review students", "Confirm"] as const;
const outcomeLabel = { PROMOTE: "Promote", REPEAT: "Repeat", PENDING: "Pending" } as const;

export function PrepareNextTerm() {
  const { periods, error: termsError } = useAcademicTerms();
  const [source, setSource] = useState("");
  const [target, setTarget] = useState("");
  const [terms, setTerms] = useState<Terms>();
  const [step, setStep] = useState(1);
  const [filters, setFilters] = useState(blankFilters);
  const [applied, setApplied] = useState(blankFilters);
  const [page, setPage] = useState(1);
  const [data, setData] = useState<TermPreparationPage>();
  const [edits, setEdits] = useState<Choices>({});
  const [error, setError] = useState("");
  const [receipt, setReceipt] = useState("");
  const [busy, setBusy] = useState(false);
  const [revision, setRevision] = useState(0);
  const sourcePeriod = periods?.find((period) => period.id === source);
  const targetPeriod = periods?.find((period) => period.id === target);
  const targetPeriods = periods?.filter((period) => sourcePeriod &&
    Date.parse(period.starts_at) >= Date.parse(sourcePeriod.ends_at));

  useEffect(() => {
    if (!terms) return;
    let active = true;
    const query = new URLSearchParams({ ...terms, page: String(page), page_size: "20" });
    if (applied.search.trim()) query.set("search", applied.search.trim());
    if (applied.status) query.set("status", applied.status);
    void authenticatedFetch(`/term-preparation/?${query}`).then(readJson<TermPreparationPage>)
      .then((result) => { if (active) setData(result); })
      .catch((caught: unknown) => { if (active) setError(problem(caught)); });
    return () => { active = false; };
  }, [terms, page, revision, applied]);

  function apply(next: typeof blankFilters) {
    setData(undefined);
    setError("");
    setPage(1);
    setApplied({ ...next });
  }

  function load(event: FormEvent) {
    event.preventDefault();
    if (!source || !target) return;
    setReceipt("");
    setEdits({});
    setFilters(blankFilters);
    apply(blankFilters);
    setTerms({ source_period_id: source, target_period_id: target });
    setStep(2);
  }

  const choices = choicesForPage(data?.results ?? []);
  for (const id of Object.keys(choices)) {
    const edited = edits[id];
    if (edited) choices[id] = edited;
  }
  const reviewed = Object.values(choices);
  const placements = reviewed.filter((choice) => choice.section_id && choice.outcome !== "PENDING").length;
  const pending = reviewed.filter((choice) => choice.outcome === "PENDING").length;
  const missing = reviewed.some((choice) => (choice.outcome === "PROMOTE" && !choice.section_id) ||
    (choice.section_id && !choice.roll_number?.trim()));

  async function save() {
    if (!terms || missing || busy || !reviewed.length) return;
    setBusy(true);
    setError("");
    try {
      const payload: TermPreparationInput = {
        ...terms, choices: reviewed.map((choice) => ({
          source_enrollment_id: choice.source_enrollment_id, outcome: choice.outcome,
          ...(choice.section_id ? { section_id: choice.section_id, roll_number: choice.roll_number?.trim() } : {}),
        })),
      };
      const response = await authenticatedFetch("/term-preparation/", {
        method: "POST", body: JSON.stringify(payload),
      });
      const done = await readJson<TermPreparationReceipt>(response);
      const enrolled = done.results.filter((row) => row.enrollment_id).length;
      setReceipt(`${counted(enrolled, "enrollment")} confirmed. ${counted(done.results.length - enrolled, "review")} saved without enrollment.`);
      setEdits((current) => Object.fromEntries(Object.entries(current)
        .filter(([id]) => !done.results.some((row) => row.source_enrollment_id === id))));
      setData(undefined);
      setPage(1);
      setRevision((current) => current + 1);
      setStep(2);
    } catch (caught) {
      setError(problem(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="am-flow">
      <header className="am-page-head"><div><h1><LocaleText>Prepare Next Term</LocaleText></h1>
        <p><LocaleText>Review promotions, repeat placements, and pending decisions.</LocaleText></p></div></header>
      <Steps labels={steps} current={step} />
      {(error || termsError) && <p role="alert" className="am-message am-error">{error || termsError}</p>}
      {receipt && <p role="status" className="am-message am-good">{receipt}</p>}
      {step === 1 && <section className="am-panel">
        <h2><LocaleText>Choose terms</LocaleText></h2>
        <form className="am-form-grid" onSubmit={load}>
          <div className="am-field"><label htmlFor="term-source"><LocaleText>Source term</LocaleText></label>
            <select id="term-source" value={source} onChange={(event) => {
              setSource(event.target.value); setTarget(""); setError("");
            }} required>
              <option value=""><LocaleText>Select source term</LocaleText></option>
              {periods?.map((period) => <option key={period.id} value={period.id}>{period.label}</option>)}
            </select></div>
          <div className="am-field"><label htmlFor="term-target"><LocaleText>Target term</LocaleText></label>
            <select id="term-target" value={target} disabled={!source} onChange={(event) => setTarget(event.target.value)} required>
              <option value=""><LocaleText>Select later term</LocaleText></option>
              {targetPeriods?.map((period) => <option key={period.id} value={period.id}>{period.label}</option>)}
            </select></div>
          <div><button type="submit" className="am-button am-primary" disabled={!source || !target}><LocaleText>Review students</LocaleText></button></div>
        </form>
      </section>}
      {step === 2 && <section className="am-panel">
        <div className="am-page-head"><div><h2><LocaleText>Review students</LocaleText></h2>
          <p>{sourcePeriod?.label} → {targetPeriod?.label}</p></div>
          <button className="am-button" type="button" onClick={() => {
            setStep(1); setTerms(undefined); setError(""); setReceipt("");
          }}><LocaleText>Change terms</LocaleText></button></div>
        <form className="am-form-grid" onSubmit={(event) => { event.preventDefault(); apply(filters); }}>
          <div className="am-field"><label htmlFor="term-search"><LocaleText>Student or roll number</LocaleText></label>
            <LocalizedInput id="term-search" type="search" maxLength={301} value={filters.search}
              onChange={(event) => setFilters({ ...filters, search: event.target.value })} />
          </div>
          <div className="am-field"><label htmlFor="term-status"><LocaleText>Review status</LocaleText></label>
            <select id="term-status" value={filters.status} onChange={(event) => setFilters({ ...filters, status: event.target.value })}>
              <option value=""><LocaleText>All statuses</LocaleText></option><option value="APPROVED"><LocaleText>Approved for promotion</LocaleText></option>
              <option value="UNREVIEWED"><LocaleText>Not reviewed</LocaleText></option><option value="PENDING"><LocaleText>Pending</LocaleText></option>
              <option value="REPEAT"><LocaleText>Repeat</LocaleText></option><option value="ENROLLED"><LocaleText>Enrolled</LocaleText></option>
            </select>
          </div>
          <div className="am-actions">
            <button className="am-button am-primary" type="submit"><LocaleText>Apply filters</LocaleText></button>
            <button className="am-button" type="button" onClick={() => {
              setFilters(blankFilters); apply(blankFilters);
            }}><LocaleText>Clear</LocaleText></button>
          </div>
        </form>
        {!data && !error && <p role="status"><LocaleText>Loading students…</LocaleText></p>}
        {data && <>
          <p role="status" className="am-meta">{counted(data.count, "student")}</p>
          {data.results.length ? <>
            <div className="am-table-wrap"><table role="table" aria-label="Term placements" className="am-table">
              <thead role="rowgroup"><tr role="row">{columns.map((name) => <th key={name} scope="col" role="columnheader">{name}</th>)}</tr></thead>
              <tbody role="rowgroup">{data.results.map((row) => <ReviewRow key={row.source_enrollment_id} row={row}
                choice={choices[row.source_enrollment_id]}
                change={(choice) => setEdits((current) => ({ ...current, [row.source_enrollment_id]: choice }))} />)}</tbody>
            </table></div>
            {reviewed.length > 0 && <div className="am-actions">
              <button className="am-button am-primary" type="button" disabled={missing} onClick={() => {
                setError(""); setStep(3);
              }}><LocaleText>Review this page</LocaleText></button>
              <span className="am-meta">{missing ? "Select a destination and roll number for each proposed enrollment." :
                `${counted(reviewed.length, "decision")} on this page`}</span>
            </div>}
            <Pager page={page} previous={data.previous} next={data.next}
              onChange={(next) => { setError(""); setData(undefined); setPage(next); }} />
          </> : <p><LocaleText>No students match these filters for the selected terms.</LocaleText></p>}
        </>}
      </section>}
      {step === 3 && <section className="am-panel">
        <h2><LocaleText>Confirm enrollments</LocaleText></h2>
        <p>{targetPeriod?.label} · {counted(placements, "enrollment")} · {pending} pending · {counted(reviewed.length - placements - pending, "deferred repeat")}</p>
        <div className="am-table-wrap"><table role="table" className="am-table" aria-label="Selections to confirm">
          <thead role="rowgroup"><tr role="row">
            <th scope="col" role="columnheader"><LocaleText>Student</LocaleText></th><th scope="col" role="columnheader"><LocaleText>Decision</LocaleText></th>
            <th scope="col" role="columnheader"><LocaleText>Destination</LocaleText></th>
          </tr></thead>
          <tbody role="rowgroup">{data?.results.map((row) => {
            const choice = choices[row.source_enrollment_id];
            if (!choice) return null;
            const options = choice.outcome === "PROMOTE" ? row.promotion_sections : row.repeat_sections;
            const destination = options.find((option) => option.id === choice.section_id);
            return <tr role="row" key={row.source_enrollment_id}>
              <th scope="row" role="rowheader">{row.student_name || row.username}</th>
              <td role="cell" data-label="Decision"><span className="am-badge">{outcomeLabel[choice.outcome]}</span></td>
              <td role="cell" data-label="Destination">{destination
                ? `${destination.label} · Roll ${choice.roll_number}`
                : choice.outcome === "REPEAT" ? "Repeat deferred" : "No enrollment"}</td>
            </tr>;
          })}</tbody>
        </table></div>
        <div className="am-actions">
          <button type="button" className="am-button" disabled={busy} onClick={() => { setError(""); setStep(2); }}><LocaleText>Back to review</LocaleText></button>
          <button type="button" className="am-button am-primary" disabled={busy} onClick={() => void save()}>
            {busy ? "Confirming…" : "Confirm enrollments"}</button>
        </div>
      </section>}
    </div>
  );
}
