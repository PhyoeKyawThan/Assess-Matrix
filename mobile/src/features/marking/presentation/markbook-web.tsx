import { LocaleText, LocalizedInput, LocalizedTextarea } from "@/shared/i18n/localized-text";
import { Link, useLocalSearchParams, useRouter } from "expo-router";
import { useEffect, useRef, useState, type FormEvent } from "react";

import { Pager, problem } from "@/features/academics/presentation/web-placement";
import { offeringForItem, useLecturerCatalog } from "@/features/assessments/data/lecturer-catalog";
import { ReviewWorkspace } from "@/features/results/presentation/review-workspace";
import type { Item, MarkInput, MarkbookRow, MarkRecord } from "@/shared/api/generated";

import { loadFeedback, markbook, saveFeedback, saveMarks, transition } from "../data/marking-api";

const statuses = {
  GRADED: "Graded", MISSING: "Missing", ABSENT: "Absent", EXCUSED: "Excused",
} satisfies Record<MarkInput["status"], string>;

function GradeEditor({ row, item, etag, updated, finished }: {
  row: MarkbookRow; item: Item; etag: string;
  updated: (record: MarkRecord, revision: string) => void;
  finished: (notice?: string) => void;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  const feedbackInput = useRef<HTMLTextAreaElement>(null);
  const [status, setStatus] = useState<MarkInput["status"]>(row.mark?.status ?? "GRADED");
  const [raw, setRaw] = useState(row.mark?.raw_mark ?? "");
  const [reason, setReason] = useState("");
  const [comment, setComment] = useState<string>();
  const [error, setError] = useState("");
  const [feedbackError, setFeedbackError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const markId = row.mark?.id;
  const focusFeedback = useRef(false);

  useEffect(() => heading.current?.focus(), []);
  useEffect(() => {
    if (!markId) return;
    let active = true;
    void loadFeedback(markId).then(({ data }) => { if (active) setComment(data.comment); })
      .catch((caught: unknown) => { if (active) setFeedbackError(problem(caught)); });
    return () => { active = false; };
  }, [markId]);

  useEffect(() => {
    if (comment !== undefined && focusFeedback.current) {
      feedbackInput.current?.focus();
      focusFeedback.current = false;
    }
  }, [comment]);

  async function saveGrade(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    setError("");
    setNotice("");
    if (status === "GRADED" && (!/^\d{1,8}(\.\d{1,4})?$/.test(raw.trim()) || Number(raw) > Number(item.raw_max_mark))) {
      setError(`Enter a mark from 0 to ${item.raw_max_mark} with up to four decimal places.`);
      return;
    }
    setBusy(true);
    try {
      const result = await saveMarks(item.id, etag, { marks: [{
        module_enrollment_id: row.module_enrollment_id, status,
        raw_mark: status === "GRADED" ? raw.trim() : null, reason: reason.trim() || undefined,
      }] });
      const saved = result.data.results[0];
      if (!saved) throw new Error("The server did not return the saved mark. Reload the roster.");
      focusFeedback.current = !markId;
      updated(saved, result.etag);
      setNotice("Mark saved.");
    } catch (caught) {
      setError(problem(caught));
    } finally {
      setBusy(false);
    }
  }

  async function saveComment(event: FormEvent) {
    event.preventDefault();
    if (busy || !markId || comment === undefined) return;
    setBusy(true);
    setFeedbackError("");
    try {
      await saveFeedback(markId, etag, { comment, reason: reason.trim() || undefined });
      finished("Feedback saved.");
    } catch (caught) {
      setFeedbackError(problem(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="am-panel" aria-labelledby="mark-editor-heading">
      <div className="am-page-head"><div>
        <h2 id="mark-editor-heading" ref={heading} tabIndex={-1}>{row.student_name}</h2>
        <p>{row.roll_number} · {item.title}</p>
      </div><button className="am-button" type="button" disabled={busy} onClick={() => finished()}><LocaleText>Back to roster</LocaleText></button></div>
      <div className="am-field">
        <label htmlFor="mark-edit-reason"><LocaleText>Correction reason</LocaleText></label>
        <LocalizedInput id="mark-edit-reason" value={reason} maxLength={500} disabled={busy}
          aria-describedby="mark-reason-help" onChange={(event) => setReason(event.target.value)} />
        <p className="am-meta" id="mark-reason-help"><LocaleText>Required when changing a released mark or released feedback.</LocaleText></p>
      </div>
      <form className="am-form-grid" onSubmit={(event) => void saveGrade(event)}>
        <div className="am-field"><label htmlFor="mark-edit-status"><LocaleText>Mark status</LocaleText></label>
          <select id="mark-edit-status" value={status} disabled={busy} onChange={(event) => {
            const value = event.target.value as MarkInput["status"];
            if (Object.hasOwn(statuses, value)) setStatus(value);
          }}>
            {Object.entries(statuses).map(([value, label]) => <option value={value} key={value}>{label}</option>)}
          </select></div>
        {status === "GRADED" && <div className="am-field"><label htmlFor="mark-edit-raw"><LocaleText>Raw mark</LocaleText></label>
          <LocalizedInput id="mark-edit-raw" inputMode="decimal" disabled={busy} value={raw} required
            onChange={(event) => setRaw(event.target.value)} aria-describedby="mark-edit-maximum" />
          <p className="am-meta" id="mark-edit-maximum">Maximum {item.raw_max_mark}</p>
        </div>}
        <div><button className="am-button am-primary" type="submit" disabled={busy || !etag}><LocaleText>Save mark</LocaleText></button></div>
      </form>
      {notice && <p className="am-message am-good" role="status">{notice}</p>}
      {error && <p className="am-message am-error" role="alert">{error}</p>}
      {!markId && <p className="am-meta"><LocaleText>Save a mark or status to add student feedback.</LocaleText></p>}
      {markId && comment === undefined && !feedbackError && <p role="status"><LocaleText>Loading feedback…</LocaleText></p>}
      {comment !== undefined && <form className="am-flow" onSubmit={(event) => void saveComment(event)}>
        <div className="am-field"><label htmlFor="mark-edit-feedback"><LocaleText>Student feedback</LocaleText></label>
          <LocalizedTextarea id="mark-edit-feedback" ref={feedbackInput} value={comment} disabled={busy} rows={4} maxLength={10000}
            onChange={(event) => setComment(event.target.value)} /></div>
        <div><button className="am-button am-primary" type="submit" disabled={busy || !etag}><LocaleText>Save feedback</LocaleText></button></div>
      </form>}
      {feedbackError && <p className="am-message am-error" role="alert">{feedbackError}</p>}
    </section>
  );
}

function Roster({ item, offering, back, reloadAssessment }: {
  item: Item; offering?: string; back: () => void; reloadAssessment: () => void;
}) {
  const [page, setPage] = useState(1);
  const [revision, setRevision] = useState(0);
  const [data, setData] = useState<Awaited<ReturnType<typeof markbook>>>();
  const [selected, setSelected] = useState<string>();
  const [state, setState] = useState(item.state);
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const selectedRow = data?.data.results.find((row) => row.module_enrollment_id === selected);
  const editable = ["OPEN", "CLOSED", "COMPLETED"].includes(state);
  const action = state === "CLOSED" ? "Complete assessment" : "Release marks and feedback";

  useEffect(() => {
    let active = true;
    void markbook(item.id, page).then((loaded) => { if (active) setData(loaded); })
      .catch((caught: unknown) => { if (active) setError(problem(caught)); });
    return () => { active = false; };
  }, [item.id, page, revision]);

  function reload(next = page) {
    setSelected(undefined);
    setData(undefined);
    setConfirm(false);
    setError("");
    setPage(next);
    setRevision((value) => value + 1);
  }

  async function advance() {
    if (!data?.etag || busy) return;
    setError("");
    setNotice("");
    setBusy(true);
    try {
      await transition(item.id, data.etag, state === "CLOSED" ? "complete" : "release-marks");
      setNotice(state === "CLOSED" ? "Assessment completed." : "Marks and feedback released.");
      setState("COMPLETED");
      reload();
    } catch (caught) {
      setError(problem(caught));
    } finally {
      setBusy(false);
    }
  }

  if (data && selectedRow) return <GradeEditor row={selectedRow} item={item} etag={data.etag} updated={(mark, etag) => {
    const delta = Number(mark.status === "GRADED") - Number(selectedRow.mark?.status === "GRADED");
    setData({ etag, data: { ...data.data, graded_count: data.data.graded_count + delta, results: data.data.results.map((row) =>
      row.module_enrollment_id === mark.module_enrollment_id ? { ...row, mark } : row) } });
  }} finished={(message) => {
    if (message) setNotice(message);
    reload();
  }} />;

  const rows = data?.data.results.filter((row) => `${row.roll_number} ${row.student_name}`.toLowerCase().includes(query.trim().toLowerCase()));

  return (
    <section className="am-panel" aria-labelledby="markbook-roster">
      <div className="am-page-head"><div>
        <h2 id="markbook-roster">{item.title}</h2>
        <p>{offering} · {state.charAt(0) + state.slice(1).toLowerCase()}</p>
      </div><button type="button" className="am-button" disabled={busy} onClick={back}><LocaleText>Back to assessments</LocaleText></button></div>
      {data && <p className="am-meta" role="status"><LocaleText>Graded</LocaleText> {data.data.graded_count} / {data.data.count} · <LocaleText>Outstanding</LocaleText> {data.data.count - data.data.graded_count}</p>}
      {notice && <p className="am-message am-good" role="status">{notice}</p>}
      {error && <p className="am-message am-error" role="alert">{error}</p>}
      {confirm && <p className="am-message">{state === "CLOSED"
        ? "Confirm that every student has a recorded mark or status."
        : "Students will be able to see the current marks and feedback for this whole assessment."}</p>}
      <div className="am-actions">
        {data && ["CLOSED", "COMPLETED"].includes(state) && (
          <button className="am-button am-primary" type="button" disabled={busy || !data.etag}
            onClick={() => confirm ? void advance() : setConfirm(true)}>{confirm ? `Confirm ${action.toLowerCase()}` : action}</button>
        )}
        {confirm && <button className="am-button" type="button" disabled={busy} onClick={() => setConfirm(false)}><LocaleText>Cancel</LocaleText></button>}
        <button className="am-button" type="button" disabled={busy} onClick={reloadAssessment}><LocaleText>Reload markbook</LocaleText></button>
      </div>
      {!editable && <p className="am-meta"><LocaleText>Marks can be entered once the assessment opens.</LocaleText></p>}
      {!data && !error && <p role="status"><LocaleText>Loading roster…</LocaleText></p>}
      {data && <div className="am-field"><label htmlFor="markbook-roster-search"><LocaleText>Find student on this page</LocaleText></label>
        <LocalizedInput id="markbook-roster-search" type="search" value={query} onChange={(event) => setQuery(event.target.value)} />
      </div>}
      {rows?.length ? <div className="am-table-wrap"><table role="table" className="am-table" aria-label="Student marks">
        <thead role="rowgroup"><tr role="row">
          <th scope="col" role="columnheader"><LocaleText>Student</LocaleText></th><th scope="col" role="columnheader"><LocaleText>Mark</LocaleText></th>
          <th scope="col" role="columnheader"><LocaleText>Release</LocaleText></th><th scope="col" role="columnheader"><LocaleText>Actions</LocaleText></th>
        </tr></thead>
        <tbody role="rowgroup">{rows.map((row) => <tr role="row" key={row.module_enrollment_id}>
          <th scope="row" role="rowheader">{row.student_name}<div className="am-meta">{row.roll_number}</div></th>
          <td role="cell" data-label="Mark">{row.mark
            ? row.mark.raw_mark === null ? statuses[row.mark.status] : `${row.mark.raw_mark} / ${item.raw_max_mark}`
            : "Unrecorded"}</td>
          <td role="cell" data-label="Release">{row.mark && <span className={`am-badge ${row.mark.awaiting_release ? "am-warn" : "am-good"}`}>
            {row.mark.awaiting_release ? "Awaiting release" : "Released"}</span>}</td>
          <td role="cell" data-label="Actions"><button type="button" className="am-button" disabled={busy || confirm || !editable || !data?.etag}
            aria-label={`Grade ${row.roll_number} · ${row.student_name}`} onClick={() => {
              setError(""); setNotice(""); setSelected(row.module_enrollment_id);
            }}>{row.mark ? "Edit grade" : "Grade"}</button></td>
        </tr>)}</tbody>
      </table></div> : data && <p>{data.data.count ? "No students match on this page." : "This offering has no roster entries."}</p>}
      {data && !busy && !confirm && <Pager page={page} previous={data.data.previous} next={data.data.next}
        onChange={(next) => { setQuery(""); reload(next); }} />}
    </section>
  );
}

export function MarkbookWeb() {
  const router = useRouter();
  const { item, offering: requested } = useLocalSearchParams<{ item?: string; offering?: string }>();
  const [mode, setMode] = useState<"marks" | "results">("marks");
  const [offering, setOffering] = useState(requested ?? "");
  const [search, setSearch] = useState("");
  const { catalog, error, reload } = useLecturerCatalog();
  const selected = catalog?.items.find((row) => row.id === item && row.state !== "DRAFT");
  const filtered = catalog?.items.filter((row) => row.state !== "DRAFT"
    && (!offering || offeringForItem(catalog, row) === offering)
    && row.title.toLowerCase().includes(search.trim().toLowerCase()));
  const offeringLabel = (row: Item) => catalog?.offerings.find(
    ({ id }) => id === offeringForItem(catalog, row),
  )?.label ?? "Module offering";

  return (
    <div className="am-flow">
      <header className="am-page-head"><div><h1><LocaleText>Markbook</LocaleText></h1>
        <p><LocaleText>Record marks, release feedback, and submit result sheets for verification.</LocaleText></p></div>
        <Link href="/lecturer/assessments" className="am-button"><LocaleText>Go to Assessments</LocaleText></Link>
      </header>
      <nav className="am-segments" aria-label="Markbook views">
        <button type="button" className={mode === "marks" ? "am-button am-primary" : "am-button"}
          aria-pressed={mode === "marks"} onClick={() => setMode("marks")}><LocaleText>Assessment marks</LocaleText></button>
        <button type="button" className={mode === "results" ? "am-button am-primary" : "am-button"}
          aria-pressed={mode === "results"} onClick={() => setMode("results")}><LocaleText>Result sheets</LocaleText></button>
      </nav>
      {mode === "results" ? <section className="am-panel"><ReviewWorkspace lecturer /></section> : <>
        {error && <section className="am-panel"><p role="alert" className="am-message am-error">{error}</p>
          <div><button className="am-button" type="button" onClick={reload}><LocaleText>Retry</LocaleText></button></div></section>}
        {!catalog && !error && <p role="status"><LocaleText>Loading assessments…</LocaleText></p>}
        {selected && <Roster key={selected.id} item={selected} offering={offeringLabel(selected)}
          back={() => router.setParams({ item: "" })} reloadAssessment={reload} />}
        {catalog && !selected && <dl className="am-student-metrics">
          <div><dt><LocaleText>Assigned offerings</LocaleText></dt><dd>{catalog.offerings.length}</dd></div>
          <div><dt><LocaleText>Open assessments</LocaleText></dt><dd>{catalog.items.filter((entry) => entry.state === "OPEN").length}</dd></div>
          <div><dt><LocaleText>Completed assessments</LocaleText></dt><dd>{catalog.items.filter((entry) => entry.state === "COMPLETED").length}</dd></div>
        </dl>}
        {catalog && !selected && <section className="am-panel">
          <h2><LocaleText>Choose an assessment</LocaleText></h2>
          {item && <p role="alert" className="am-message am-error"><LocaleText>This assessment is unavailable in Markbook.</LocaleText></p>}
          <div className="am-form-grid">
            <div className="am-field"><label htmlFor="markbook-search"><LocaleText>Assessment title</LocaleText></label>
              <LocalizedInput id="markbook-search" type="search" value={search} onChange={(event) => setSearch(event.target.value)} /></div>
            <div className="am-field"><label htmlFor="markbook-offering"><LocaleText>Module offering</LocaleText></label>
              <select id="markbook-offering" value={offering} onChange={(event) => setOffering(event.target.value)}>
                <option value=""><LocaleText>All assigned offerings</LocaleText></option>
                {catalog.offerings.map(({ id, label }) => <option value={id} key={id}>{label}</option>)}
              </select></div>
          </div>
          {filtered?.length ? <div className="am-table-wrap"><table role="table" className="am-table" aria-label="Gradeable assessments">
            <thead role="rowgroup"><tr role="row">
              <th scope="col" role="columnheader"><LocaleText>Assessment</LocaleText></th><th scope="col" role="columnheader"><LocaleText>Status</LocaleText></th>
              <th scope="col" role="columnheader"><LocaleText>Actions</LocaleText></th>
            </tr></thead>
            <tbody role="rowgroup">{filtered.map((row) => <tr key={row.id} role="row">
              <th scope="row" role="rowheader">{row.title}<div className="am-meta">{offeringLabel(row)}</div></th>
              <td role="cell" data-label="Status"><span className="am-badge">{row.state.charAt(0) + row.state.slice(1).toLowerCase()}</span></td>
              <td role="cell" data-label="Actions"><button className="am-button" type="button"
                aria-label={`Open roster for ${row.title}`} onClick={() => router.setParams({ item: row.id })}><LocaleText>Open roster</LocaleText></button></td>
            </tr>)}</tbody>
          </table></div> : <p><LocaleText>No published assessments match these filters.</LocaleText></p>}
        </section>}
      </>}
    </div>
  );
}
