import { Link, useLocalSearchParams, useRouter } from "expo-router";
import { useCallback, useEffect, useRef, useState } from "react";

import { Pager, problem } from "@/features/academics/presentation/web-placement";
import type { FileRecord, StudentItem, SubmissionRecord } from "@/shared/api/generated";
import { usePage } from "@/shared/api/use-page";
import { CAMPUS_TIME_ZONE } from "@/shared/components/date-picker-value";

import { download } from "../data/download";
import { allStudentItems, attachments, submissions, versions } from "../data/submission-api";
import { useWorkDraft } from "./use-work-draft";

const statuses = { OPEN: "Open", SCHEDULED: "Upcoming", CLOSED: "Closed", COMPLETED: "Completed", DRAFT: "Draft" } as const;
const formatDate = (date: string) => new Date(date).toLocaleString(undefined, {
  timeZone: CAMPUS_TIME_ZONE, dateStyle: "medium", timeStyle: "short",
});
const pageSize = 20;

function TaskStatus({ item }: { item: StudentItem }) {
  return <span className={`am-badge ${item.state === "OPEN" ? "am-good" : ""}`}>{statuses[item.state]}</span>;
}

function FileDownloads({ files }: { files: FileRecord[] }) {
  const [error, setError] = useState("");
  return <>
    {!!files.length && <div className="am-actions">
      {files.map((file) => <button className="am-button" type="button" key={file.id}
        aria-label={`Download ${file.name}`} onClick={() => {
          setError("");
          void download(file).catch((caught: unknown) => setError(problem(caught)));
        }}>{file.name}</button>)}
    </div>}
    {error && <p role="alert" className="am-message am-error">{error}</p>}
  </>;
}

function Materials({ id }: { id: string }) {
  const load = useCallback((page: number) => attachments(id, page), [id]);
  const state = usePage(load);
  return <section className="am-panel" aria-labelledby="student-task-materials">
    <h2 id="student-task-materials">Materials</h2>
    {state.error && <p role="alert" className="am-message am-error">{state.error}</p>}
    {state.error && <div><button className="am-button" type="button" onClick={state.reload}>Retry materials</button></div>}
    {!state.data && !state.error && <p role="status">Loading materials…</p>}
    {state.data && <>
      {state.data.results.length ? <FileDownloads files={state.data.results} /> : <p>No materials have been attached.</p>}
      <Pager page={state.page} previous={state.data.previous} next={state.data.next} onChange={state.changePage} />
    </>}
  </section>;
}

function SubmissionHistory({ id }: { id: string }) {
  const load = useCallback((page: number) => versions(id, page), [id]);
  const state = usePage(load);
  return <section className="am-panel" aria-labelledby="student-task-history">
    <h2 id="student-task-history">Submission history</h2>
    {state.error && <p role="alert" className="am-message am-error">{state.error}</p>}
    {state.error && <div><button className="am-button" type="button" onClick={state.reload}>Retry history</button></div>}
    {!state.data && !state.error && <p role="status">Loading submission history…</p>}
    {state.data?.results.map((version) => <article className="am-student-version" key={version.id}>
      <h3>Version {version.sequence}</h3>
      <p className="am-meta">{formatDate(version.submitted_at)} · Myanmar time</p>
      {version.text && <p className="am-student-text">{version.text}</p>}
      {version.links.map((link, index) => <p className="am-student-text" key={`${link}-${index}`}>{link}</p>)}
      <FileDownloads files={version.files} />
    </article>)}
    {state.data && <Pager page={state.page} previous={state.data.previous}
      next={state.data.next} onChange={state.changePage} />}
  </section>;
}

function WorkForm({ item, current, onSubmitted }: {
  item: StudentItem; current?: SubmissionRecord; onSubmitted: () => void;
}) {
  const draft = useWorkDraft(item, current, onSubmitted);
  const hasWork = !!(draft.text.trim() || draft.link.trim() || draft.files.length);
  return (
    <form className="am-panel" aria-labelledby="student-submit-heading" onSubmit={(event) => {
      event.preventDefault();
      if (hasWork) void draft.send();
    }}>
      <h2 id="student-submit-heading">{current ? "Submit a new version" : "Submit coursework"}</h2>
      {current && <p className="am-meta">Your earlier submission stays in version history.</p>}
      {item.submission_types.includes("TEXT") && <div className="am-field">
        <label htmlFor="student-submission-text">Submission text</label>
        <textarea id="student-submission-text" rows={5} maxLength={10000} disabled={draft.busy}
          value={draft.text} onChange={(event) => draft.updateText(event.target.value)} />
      </div>}
      {item.submission_types.includes("LINK") && <div className="am-field">
        <label htmlFor="student-submission-link">Submission link</label>
        <input id="student-submission-link" type="url" disabled={draft.busy}
          value={draft.link} onChange={(event) => draft.updateLink(event.target.value)} />
      </div>}
      {item.submission_types.includes("FILE") && <>
        <div className="am-actions">
          <button className="am-button" type="button" disabled={draft.busy} onClick={() => void draft.pickFiles()}>Choose files</button>
          {!!draft.files.length && <button className="am-button" type="button"
            disabled={draft.busy} onClick={draft.clearFiles}>Remove selected files</button>}
          <span className="am-meta">Up to 3 PDF, JPEG, or PNG files, 10 MiB each.</span>
        </div>
        {!!draft.files.length && <ul className="am-student-file-list" aria-label="Selected files">
          {draft.files.map((file, index) => <li key={`${file.name}-${index}`}>{file.name}</li>)}
        </ul>}
      </>}
      {draft.status && <p role="status" className="am-message">{draft.status}</p>}
      <div><button className="am-button am-primary" type="submit" disabled={draft.busy || !hasWork}>
        {current ? "Submit new version" : "Submit work"}
      </button></div>
    </form>
  );
}

function TaskDetails({ item, back }: { item: StudentItem; back: () => void }) {
  const heading = useRef<HTMLHeadingElement>(null);
  const load = useCallback((page: number) => submissions(item.id, page), [item.id]);
  const state = usePage(load);
  const current = state.data?.results[0];
  const [receipt, setReceipt] = useState(false);
  useEffect(() => heading.current?.focus(), []);

  return <>
    <section className="am-panel" aria-labelledby="student-task-title">
      <div className="am-page-head"><div>
        <h2 id="student-task-title" ref={heading} tabIndex={-1}>{item.title}</h2>
        <p>Due {formatDate(item.effective_ends_at)} · Myanmar time</p>
      </div><button className="am-button" type="button" onClick={back}>Back to tasks</button></div>
      <div><TaskStatus item={item} /></div>
      {item.state === "SCHEDULED" && <p>Opens {formatDate(item.starts_at)} · Myanmar time</p>}
      {item.description && <p className="am-student-text">{item.description}</p>}
      {item.instructions && <div><h3>Instructions</h3><p className="am-student-text">{item.instructions}</p></div>}
      {receipt && <p role="status" className="am-message am-good">Submission received.</p>}
      {current && <p className="am-meta">Last submitted {formatDate(current.submitted_at)} · Myanmar time</p>}
      {state.error && <p className="am-message am-error" role="alert">{state.error}</p>}
      {state.error && <div><button className="am-button" type="button" onClick={state.reload}>Retry submission status</button></div>}
      {!state.data && !state.error && <p role="status">Loading submission status…</p>}
      {state.data && !current && <p>No coursework has been submitted.</p>}
    </section>
    {item.released_mark && <section className="am-panel" aria-labelledby="student-released-mark">
      <h2 id="student-released-mark">Released mark</h2>
      <p>{item.released_mark.raw_mark === null ? item.released_mark.status.toLowerCase()
        : `${item.released_mark.raw_mark} / ${item.raw_max_mark}`}</p>
      {item.released_mark.comment && <div><h3>Feedback</h3><p className="am-student-text">{item.released_mark.comment}</p></div>}
    </section>}
    <Materials id={item.id} />
    {state.data && item.state === "OPEN" && !!item.submission_types.length && <WorkForm item={item} current={current}
      onSubmitted={() => { setReceipt(true); state.reload(); }} />}
    {current && <SubmissionHistory key={current.submitted_at} id={current.id} />}
  </>;
}

export function StudentTasksWeb() {
  const router = useRouter();
  const { item } = useLocalSearchParams<{ item?: string }>();
  const heading = useRef<HTMLHeadingElement>(null);
  const restoreFocus = useRef(false);
  const [items, setItems] = useState<StudentItem[]>();
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [revision, setRevision] = useState(0);
  const [error, setError] = useState("");
  const selected = items?.find((row) => row.id === item);

  useEffect(() => {
    let active = true;
    void allStudentItems().then((rows) => { if (active) setItems(rows); })
      .catch((caught: unknown) => { if (active) setError(problem(caught)); });
    return () => { active = false; };
  }, [revision]);

  useEffect(() => {
    if (items && !selected && restoreFocus.current) {
      heading.current?.focus();
      restoreFocus.current = false;
    }
  }, [items, selected]);

  const rows = items?.filter((row) => row.title.toLowerCase().includes(search.trim().toLowerCase())
    && (status === "released" ? !!row.released_mark : !status || row.state === status)) ?? [];
  const pages = Math.max(1, Math.ceil(rows.length / pageSize));
  const current = Math.min(page, pages);

  function reload() {
    setItems(undefined);
    setError("");
    setRevision((value) => value + 1);
  }

  return <div className="am-flow">
    <header className="am-page-head"><div><h1>Tasks</h1><p>Check deadlines, submit coursework, and read released feedback.</p></div>
      <Link className="am-button" href="/student/progress">Go to Progress</Link></header>
    {error && <section className="am-panel">
      <p role="alert" className="am-message am-error">{error}</p>
      <div><button className="am-button" type="button" onClick={reload}>Retry tasks</button></div>
    </section>}
    {!items && !error && <p role="status">Loading tasks…</p>}
    {selected && <TaskDetails key={selected.id} item={selected} back={() => {
      restoreFocus.current = true;
      router.setParams({ item: "" });
      reload();
    }} />}
    {items && !selected && <section className="am-panel" aria-labelledby="student-tasks-heading">
      <h2 ref={heading} tabIndex={-1} id="student-tasks-heading">Assigned assessments</h2>
      {item && <p role="alert" className="am-message am-error">This task is unavailable.</p>}
      <div className="am-form-grid">
        <div className="am-field"><label htmlFor="student-task-search">Assessment title</label>
          <input id="student-task-search" type="search" value={search} onChange={(event) => {
            setSearch(event.target.value); setPage(1);
          }} /></div>
        <div className="am-field"><label htmlFor="student-task-status">Status</label>
          <select id="student-task-status" value={status} onChange={(event) => {
            setStatus(event.target.value); setPage(1);
          }}>
            <option value="">All tasks</option><option value="OPEN">Open</option><option value="SCHEDULED">Upcoming</option>
            <option value="CLOSED">Closed</option><option value="COMPLETED">Completed</option><option value="released">Marks released</option>
          </select></div>
      </div>
      <p role="status" className="am-meta">{rows.length} {rows.length === 1 ? "task" : "tasks"} · Deadlines in Myanmar time</p>
      {rows.length ? <div className="am-table-wrap"><table role="table" className="am-table" aria-label="Assigned assessments">
        <thead role="rowgroup"><tr role="row">
          <th scope="col" role="columnheader">Assessment</th><th scope="col" role="columnheader">Deadline</th>
          <th scope="col" role="columnheader">Status</th><th scope="col" role="columnheader">Actions</th>
        </tr></thead>
        <tbody role="rowgroup">{rows.slice((current - 1) * pageSize, current * pageSize).map((row) => <tr key={row.id} role="row">
          <th scope="row" role="rowheader">{row.title}</th>
          <td role="cell" data-label="Deadline">{formatDate(row.effective_ends_at)}</td>
          <td role="cell" data-label="Status"><div className="am-actions"><TaskStatus item={row} />
            {row.released_mark && <span className="am-badge am-good">Marks released</span>}</div></td>
          <td role="cell" data-label="Actions"><Link className="am-button" aria-label={`Open task ${row.title}`}
            href={{ pathname: "/student/tasks", params: { item: row.id } }}>Open task</Link></td>
        </tr>)}</tbody>
      </table></div> : <p>{items.length ? "No tasks match these filters." : "No assessments have been published for your modules."}</p>}
      <Pager page={current} previous={current > 1 ? "previous" : null} next={current < pages ? "next" : null} onChange={setPage} />
    </section>}
  </div>;
}
