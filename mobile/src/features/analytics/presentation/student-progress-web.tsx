import { LocaleText, LocalizedInput } from "@/shared/i18n/localized-text";
import { Link } from "expo-router";
import { useEffect, useRef, useState } from "react";

import { Pager, problem } from "@/features/academics/presentation/web-placement";
import { allStudentItems } from "@/features/submissions/data/submission-api";
import type { HistoryEntry, Progress, StudentItem } from "@/shared/api/generated";

import { allHistory, progress, setTarget } from "../data/analytics-api";

const percent = (value: string | null) => value === null ? "Unavailable" : `${value}%`;
const pageSize = 20;

function ReleasedResults({ trend }: { trend: Progress["trend"] }) {
  const [items, setItems] = useState<StudentItem[]>();
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  const hasResults = trend.length > 0;

  useEffect(() => {
    if (!hasResults) return;
    let active = true;
    void allStudentItems().then((rows) => { if (active) setItems(rows); })
      .catch((caught: unknown) => { if (active) setError(problem(caught)); });
    return () => { active = false; };
  }, [hasResults, revision]);

  const byId = new Map(items?.map((row) => [row.id, row]));
  return <section className="am-panel" aria-labelledby="released-contributions">
    <h2 id="released-contributions"><LocaleText>Released contributions</LocaleText></h2>
    {!hasResults && <p><LocaleText>No graded marks have been released for this module.</LocaleText></p>}
    {hasResults && <>
      {error && <p className="am-message am-error" role="alert">Feedback could not be loaded. {error}</p>}
      {error && <div><button className="am-button" type="button" onClick={() => {
        setError(""); setRevision((value) => value + 1);
      }}><LocaleText>Retry feedback</LocaleText></button></div>}
      {!items && !error && <p role="status"><LocaleText>Loading released feedback…</LocaleText></p>}
      <div className="am-table-wrap"><table role="table" className="am-table" aria-label="Released assessment results">
        <thead role="rowgroup"><tr role="row">
          <th scope="col" role="columnheader"><LocaleText>Assessment</LocaleText></th><th scope="col" role="columnheader"><LocaleText>Raw mark</LocaleText></th>
          <th scope="col" role="columnheader"><LocaleText>Contribution</LocaleText></th><th scope="col" role="columnheader"><LocaleText>Feedback</LocaleText></th>
        </tr></thead>
        <tbody role="rowgroup">{trend.map((entry) => {
          const task = byId.get(entry.item_id);
          const mark = task?.released_mark;
          return <tr key={entry.item_id} role="row">
            <th scope="row" role="rowheader">{task ? <Link className="am-student-link"
              href={{ pathname: "/student/tasks", params: { item: task.id } }}>{entry.title}</Link> : entry.title}</th>
            <td role="cell" data-label="Raw mark">{mark?.raw_mark != null && task
              ? `${mark.raw_mark} / ${task.raw_max_mark}` : "—"}</td>
            <td role="cell" data-label="Contribution">{entry.contribution} / {entry.allocated_mark}</td>
            <td role="cell" data-label="Feedback" className="am-student-text">{mark?.comment || (items ? "—" : "")}</td>
          </tr>;
        })}</tbody>
      </table></div>
    </>}
  </section>;
}

function ModuleProgress({ entry, back }: { entry: HistoryEntry; back: () => void }) {
  const heading = useRef<HTMLHeadingElement>(null);
  const [data, setData] = useState(entry.progress);
  const [target, setValue] = useState(entry.progress.target_percentage ?? "");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => heading.current?.focus(), []);

  async function saveTarget() {
    if (!target.trim() || busy) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const saved = await setTarget(data.module_offering_id, target.trim());
      setValue(saved.target_percentage);
      setNotice("Target saved.");
      setData(await progress(data.module_offering_id));
    } catch (caught) {
      setError(problem(caught));
    } finally {
      setBusy(false);
    }
  }

  return <>
    <section className="am-panel" aria-labelledby="student-module-heading">
      <div className="am-page-head"><div>
        <h2 id="student-module-heading" ref={heading} tabIndex={-1}>{entry.offering_label}</h2>
        <p>{entry.period_label}</p>
      </div><button type="button" className="am-button" onClick={back}><LocaleText>Back to modules</LocaleText></button></div>
      <dl className="am-student-metrics">
        <div><dt><LocaleText>Current achievement</LocaleText></dt><dd>{percent(data.current_achievement)}
          <span className="am-meta"><LocaleText>Share of graded allocation earned</LocaleText></span></dd></div>
        <div><dt><LocaleText>Earned progress</LocaleText></dt><dd>{percent(data.earned_progress)}
          <span className="am-meta"><LocaleText>Share of planned allocation earned</LocaleText></span></dd></div>
        <div><dt><LocaleText>Completed assessments</LocaleText></dt><dd>{data.completed_items} / {data.planned_items}</dd></div>
        <div><dt><LocaleText>Online submissions</LocaleText></dt><dd>{data.submitted_items} / {data.online_items}</dd></div>
      </dl>
      {data.earned_progress !== null && <progress className="am-meter" aria-label="Earned progress" max={100} value={Number(data.earned_progress)} />}
    </section>
    <ReleasedResults trend={data.trend} />
    <section className="am-panel" aria-labelledby="student-target-heading">
      <h2 id="student-target-heading"><LocaleText>Personal target</LocaleText></h2>
      <p className="am-meta">Target minus current achievement {data.target_gap === null
        ? "is unavailable." : `is ${data.target_gap} percentage points.`}</p>
      <form className="am-form-grid" onSubmit={(event) => { event.preventDefault(); void saveTarget(); }}>
        <div className="am-field"><label htmlFor="student-target-value"><LocaleText>Target percentage</LocaleText></label>
          <LocalizedInput id="student-target-value" type="number" min="0" max="100" step="0.01" required
            value={target} onChange={(event) => setValue(event.target.value)} disabled={busy} /></div>
        <div><button type="submit" className="am-button am-primary" disabled={busy || !target.trim()}><LocaleText>Save target</LocaleText></button></div>
      </form>
      {notice && <p role="status" className="am-message am-good">{notice}</p>}
      {error && <p role="alert" className="am-message am-error">{error}</p>}
    </section>
  </>;
}

export function StudentProgressWeb() {
  const heading = useRef<HTMLHeadingElement>(null);
  const [history, setHistory] = useState<HistoryEntry[]>();
  const [selected, setSelected] = useState<HistoryEntry>();
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  const [term, setTerm] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);

  useEffect(() => {
    let active = true;
    void allHistory().then((rows) => { if (active) setHistory(rows); })
      .catch((caught: unknown) => { if (active) setError(problem(caught)); });
    return () => { active = false; };
  }, [revision]);

  const terms = new Map(history?.map((row) => [row.academic_period_id, row.period_label]));
  const matches = history?.filter((row) => (!term || row.academic_period_id === term)
    && row.offering_label.toLowerCase().includes(search.trim().toLowerCase())) ?? [];
  const pages = Math.max(1, Math.ceil(matches.length / pageSize));
  const current = Math.min(page, pages);

  return <div className="am-flow">
    <header className="am-page-head"><div><h1><LocaleText>Progress</LocaleText></h1><p><LocaleText>See module results, released feedback, and personal targets.</LocaleText></p></div>
      <Link className="am-button" href="/student/tasks"><LocaleText>Go to Tasks</LocaleText></Link></header>
    {selected ? <ModuleProgress key={selected.module_offering_id} entry={selected} back={() => {
      setSelected(undefined); setRevision((value) => value + 1); requestAnimationFrame(() => heading.current?.focus());
    }} /> : <section className="am-panel" aria-labelledby="student-history-heading">
      <h2 ref={heading} tabIndex={-1} id="student-history-heading"><LocaleText>Module history</LocaleText></h2>
      <div className="am-form-grid">
        <div className="am-field"><label htmlFor="student-history-search"><LocaleText>Module or section</LocaleText></label>
          <LocalizedInput id="student-history-search" type="search" value={search} onChange={(event) => {
            setSearch(event.target.value); setPage(1);
          }} /></div>
        <div className="am-field"><label htmlFor="student-history-term"><LocaleText>Academic term</LocaleText></label>
          <select id="student-history-term" value={term} onChange={(event) => {
            setTerm(event.target.value); setPage(1);
          }}>
            <option value=""><LocaleText>All terms</LocaleText></option>
            {Array.from(terms, ([id, label]) => <option value={id} key={id}>{label}</option>)}
          </select></div>
      </div>
      {error && <p role="alert" className="am-message am-error">{error}</p>}
      {error && <div><button className="am-button" type="button" onClick={() => {
        setError(""); setHistory(undefined); setRevision((value) => value + 1);
      }}><LocaleText>Retry progress</LocaleText></button></div>}
      {!history && !error && <p role="status"><LocaleText>Loading module history…</LocaleText></p>}
      {history && <>
        <p role="status" className="am-meta">{matches.length} {matches.length === 1 ? "module" : "modules"}</p>
        {matches.length ? <div className="am-table-wrap"><table role="table" className="am-table" aria-label="Module history">
          <thead role="rowgroup"><tr role="row">
            <th scope="col" role="columnheader"><LocaleText>Module offering</LocaleText></th><th scope="col" role="columnheader"><LocaleText>Term</LocaleText></th>
            <th scope="col" role="columnheader"><LocaleText>Current achievement</LocaleText></th><th scope="col" role="columnheader"><LocaleText>Actions</LocaleText></th>
          </tr></thead>
          <tbody role="rowgroup">{matches.slice((current - 1) * pageSize, current * pageSize).map((entry) =>
            <tr key={entry.module_offering_id} role="row">
              <th scope="row" role="rowheader">{entry.offering_label}</th>
              <td role="cell" data-label="Term">{entry.period_label}</td>
              <td role="cell" data-label="Current achievement">{percent(entry.progress.current_achievement)}
                {entry.progress.current_achievement !== null && <progress className="am-meter" aria-label={entry.offering_label}
                  value={Number(entry.progress.current_achievement)} max={100} />}</td>
              <td role="cell" data-label="Actions"><button className="am-button" type="button"
                aria-label={`View progress for ${entry.offering_label}`} onClick={() => setSelected(entry)}><LocaleText>View progress</LocaleText></button></td>
            </tr>)}</tbody>
        </table></div> : <p>{history.length ? "No modules match these filters." : "No module enrollments yet."}</p>}
        <Pager page={current} previous={current > 1 ? "previous" : null} next={current < pages ? "next" : null} onChange={setPage} />
      </>}
    </section>}
  </div>;
}
