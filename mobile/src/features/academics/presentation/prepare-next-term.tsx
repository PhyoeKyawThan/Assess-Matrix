import { useEffect, useState } from "react";
import { LocaleText, LocalizedInput } from "@/shared/i18n/localized-text";
import { authenticatedFetch } from "@/features/auth/data/authenticated-fetch";
import { readJson } from "@/shared/api/client";
import type { TermPreparationChoice, TermPreparationInput, TermPreparationPage, TermPreparationReceipt, TermPreparationRow } from "@/shared/api/generated";
import { Pager, Steps, problem, useAcademicTerms } from "./web-placement";

type Terms = Pick<TermPreparationInput, "source_period_id" | "target_period_id">;
type Choices = Record<string, TermPreparationChoice>;
const blank = { search: "", status: "" };

function makeChoices(rows: TermPreparationRow[]): Choices {
  return Object.fromEntries(rows.filter((row) => !row.target_enrollment_id).map((row) => {
    const outcome: TermPreparationChoice["outcome"] = row.saved_outcome
      ? row.saved_outcome === "PROMOTE" && row.target_program_options.length ? "PROMOTE" : "PENDING"
      : row.target_program_options.length ? "PROMOTE" : "PENDING";
    const target = row.target_program_options.length === 1 ? row.target_program_options[0] : undefined;
    return [row.source_enrollment_id, {
      source_enrollment_id: row.source_enrollment_id,
      outcome,
      ...(outcome === "PROMOTE" && target && target !== row.program
        ? { target_program_code: target as "CS" | "CT" } : {}),
    }];
  }));
}

export function PrepareNextTerm() {
  const { periods, error: periodsError } = useAcademicTerms();
  const [source, setSource] = useState(""); const [target, setTarget] = useState("");
  const [terms, setTerms] = useState<Terms>(); const [step, setStep] = useState(1);
  const [filters, setFilters] = useState(blank); const [applied, setApplied] = useState(blank);
  const [page, setPage] = useState(1); const [data, setData] = useState<TermPreparationPage>();
  const [edits, setEdits] = useState<Choices>({}); const [error, setError] = useState("");
  const [notice, setNotice] = useState(""); const [busy, setBusy] = useState(false); const [revision, setRevision] = useState(0);
  const sourcePeriod = periods?.find((row) => row.id === source);
  const targetPeriods = periods?.filter((row) => sourcePeriod && Date.parse(row.starts_at) >= Date.parse(sourcePeriod.ends_at));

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
  }, [terms, page, applied, revision]);

  const choices = { ...makeChoices(data?.results ?? []), ...edits };
  const current = (data?.results ?? []).map((row) => choices[row.source_enrollment_id])
    .filter((choice): choice is TermPreparationChoice => !!choice);
  const setChoice = (row: TermPreparationRow, outcome: TermPreparationChoice["outcome"]) => {
    const chosen = row.target_program_options.length === 1 ? row.target_program_options[0] : undefined;
    setEdits((old) => ({ ...old, [row.source_enrollment_id]: {
      source_enrollment_id: row.source_enrollment_id, outcome,
      ...(outcome === "PROMOTE" && chosen && chosen !== row.program
        ? { target_program_code: chosen as "CS" | "CT" } : {}),
    } }));
  };

  async function save() {
    if (!terms || busy || !current.length) return;
    setBusy(true); setError("");
    try {
      const response = await authenticatedFetch("/term-preparation/", { method: "POST", body: JSON.stringify({
        ...terms,
        choices: current.map((choice) => ({ source_enrollment_id: choice.source_enrollment_id,
          outcome: choice.outcome, ...(choice.outcome === "PROMOTE" ? {target_section:choice.target_section?.trim() ?? ""} : {}), ...(choice.target_program_code ? { target_program_code: choice.target_program_code } : {}) })),
      } satisfies TermPreparationInput) });
      const receipt = await readJson<TermPreparationReceipt>(response);
      const placed = receipt.results.filter((row) => row.enrollment_id).length;
      setNotice(`${placed} placements created; ${receipt.results.length - placed} reviews saved as pending.`);
      setEdits({}); setData(undefined); setPage(1); setRevision((value) => value + 1);
    } catch (caught) { setError(problem(caught)); }
    finally { setBusy(false); }
  }

  const load = () => {
    if (!source || !target) return;
    setError(""); setNotice(""); setEdits({}); setFilters(blank); setApplied(blank); setPage(1);
    setTerms({ source_period_id: source, target_period_id: target }); setStep(2);
  };
  const targetPeriod = periods?.find((row) => row.id === target);

  return <div className="am-flow">
    <header className="am-page-head"><div><h1><LocaleText>Prepare Next Term</LocaleText></h1>
      <p><LocaleText>Staff choose whether each student moves to the next available semester.</LocaleText></p></div></header>
    <Steps labels={["Choose terms", "Review students", "Confirm"]} current={step} />
    {(error || periodsError) && <p role="alert" className="am-message am-error">{error || periodsError}</p>}
    {notice && <p role="status" className="am-message am-good">{notice}</p>}
    {step === 1 && <section className="am-panel"><h2><LocaleText>Choose terms</LocaleText></h2>
      <div className="am-form-grid"><label className="am-field"><LocaleText>Source term</LocaleText>
        <select value={source} onChange={(event) => { setSource(event.target.value); setTarget(""); }}>
          <option value="">Select source term</option>{periods?.map((row) => <option key={row.id} value={row.id}>{row.label}</option>)}
        </select></label>
        <label className="am-field"><LocaleText>Target term</LocaleText><select value={target} disabled={!source} onChange={(event) => setTarget(event.target.value)}>
          <option value="">Select later term</option>{targetPeriods?.map((row) => <option key={row.id} value={row.id}>{row.label}</option>)}
        </select></label><button className="am-button am-primary" disabled={!source || !target} onClick={load}><LocaleText>Review students</LocaleText></button></div>
    </section>}
    {step === 2 && <section className="am-panel"><h2><LocaleText>Review students</LocaleText></h2>
      <p>{sourcePeriod?.label} → {targetPeriod?.label}</p>
      <form className="am-form-grid" onSubmit={(event) => { event.preventDefault(); setApplied({ ...filters }); setPage(1); setData(undefined); }}>
        <label className="am-field"><LocaleText>Student or roll number</LocaleText><LocalizedInput value={filters.search} onChange={(event) => setFilters({ ...filters, search: event.target.value })} /></label>
        <label className="am-field"><LocaleText>Status</LocaleText><select value={filters.status} onChange={(event) => setFilters({ ...filters, status: event.target.value })}>
          <option value="">All students</option><option value="UNREVIEWED">Unreviewed</option><option value="PROMOTE">Promoted</option><option value="PENDING">Pending</option><option value="ENROLLED">Already enrolled</option>
        </select></label><button className="am-button am-primary"><LocaleText>Apply filters</LocaleText></button>
      </form>
      {!data && !error && <p role="status"><LocaleText>Loading students…</LocaleText></p>}
      {data && <><p className="am-meta">{data.count} students</p><div className="am-table-wrap"><table className="am-table" role="table" aria-label="Term placement decisions">
        <thead><tr><th scope="col"><LocaleText>Student</LocaleText></th><th scope="col"><LocaleText>Decision</LocaleText></th><th scope="col"><LocaleText>Target program</LocaleText></th></tr></thead><tbody>{data.results.map((row) => {
        const choice = choices[row.source_enrollment_id];
        return <tr key={row.source_enrollment_id}>
          <th scope="row">{row.student_name || row.username}<div className="am-meta">{row.username} · {row.program} {row.section} · Semester {row.semester} · Roll {row.roll_number}</div></th>
          <td>{row.target_enrollment_id ? <span className="am-badge am-good"><LocaleText>Enrolled</LocaleText></span> : <>
            <label><input type="checkbox" checked={choice?.outcome === "PROMOTE"} disabled={!row.target_program_options.length}
              onChange={(event) => setChoice(row, event.target.checked ? "PROMOTE" : "PENDING")} /> <LocaleText>Promote</LocaleText></label>
            {!row.target_program_options.length && <div className="am-meta"><LocaleText>No next semester is available in the module catalog.</LocaleText></div>}
            {choice?.outcome === "PENDING" && <div className="am-meta"><LocaleText>Pending</LocaleText></div>}
          </>}</td>
          <td>{row.target_enrollment_id ? "—" : row.target_program_options.length > 1 && choice?.outcome === "PROMOTE" ? <label className="am-field"><LocaleText>Program</LocaleText>
              <select value={choice.target_program_code ?? ""} onChange={(event) => setEdits((old) => ({ ...old, [row.source_enrollment_id]: { ...choice, target_program_code: event.target.value as "CS" | "CT" } }))}>
                <option value="">Select program</option>{row.target_program_options.map((program) => <option key={program} value={program}>{program}</option>)}
              </select></label> : choice?.outcome === "PROMOTE" ? row.target_program_options[0] : "—"}
            {!row.target_enrollment_id && choice?.outcome === "PROMOTE" && <>
              <label className="am-field"><LocaleText>Target section (optional)</LocaleText>
                <LocalizedInput maxLength={12} value={choice.target_section ?? ""} onChange={event => {
                  const target_section = event.target.value;
                  setEdits(old => ({...old,[row.source_enrollment_id]: {...choice,target_section}}));
                }} />
              </label>

            </>}</td>
        </tr>;
      })}</tbody></table></div>
        <Pager page={page} previous={data.previous} next={data.next} onChange={(next) => { setPage(next); setData(undefined); }} />
        <div className="am-actions"><button className="am-button" onClick={() => setStep(1)}><LocaleText>Back</LocaleText></button>
          <button className="am-button am-primary" disabled={busy || !current.length || current.some((choice) => choice.outcome === "PROMOTE" && !choice.target_program_code && choice.source_enrollment_id && (data.results.find((row) => row.source_enrollment_id === choice.source_enrollment_id)?.target_program_options.length ?? 0) > 1)} onClick={() => void save()}>
            {busy ? "Saving…" : "Save staff decisions"}</button></div>
      </>}
    </section>}
  </div>;
}
