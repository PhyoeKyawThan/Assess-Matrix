import { ReviewFilters, type Filters } from "./review-filters";
import { LocaleText, LocalizedInput, LocalizedTextarea } from "@/shared/i18n/localized-text";
import { Link } from "expo-router";
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";

import { Pager, Steps, problem } from "@/features/academics/presentation/web-placement";
import type { ResultSheet, ResultSheetSummary } from "@/shared/api/generated";

import { changeSheet, offeringSheet, reviewQueue } from "../data/results-api";

const statuses: Partial<Record<ResultSheetSummary["status"], string>> = {
  SUBMITTED: "Awaiting verification", VERIFIED: "Verified", RETURNED: "Returned", LOCKED: "Locked",
};
const actions = {
  return: { label: "Return for correction", confirm: "Confirm return",
    help: "The lecturer can edit the marks and resubmit a new revision." },
  verify: { label: "Verify evidence", confirm: "Confirm verification",
    help: "Confirm the submitted totals for this revision. The sheet will be ready to lock." },
  lock: { label: "Lock evidence", confirm: "Confirm lock",
    help: "Locking makes this result evidence immutable and prevents further mark edits." },
} as const;
const pageSize = 20;
type Action = keyof typeof actions;

function Status({ value }: { value: ResultSheetSummary["status"] }) {
  const color = value === "LOCKED" || value === "VERIFIED" ? "am-good" : value === "RETURNED" ? "am-warn" : "";
  return <span className={`am-badge ${color}`}>{statuses[value] ?? "Draft"}</span>;
}

function EvidenceTable({ sheet }: { sheet: ResultSheet }) {
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);
  const filtered = sheet.records.filter((row) =>
    `${row.student_name} ${row.roll_number}`.toLowerCase().includes(query.trim().toLowerCase()));
  const pages = Math.max(1, Math.ceil(filtered.length / pageSize));

  return (
    <>
      <div className="am-field"><label htmlFor="verification-student"><LocaleText>Student name or roll number</LocaleText></label>
        <LocalizedInput id="verification-student" type="search" value={query} onChange={(event) => {
          setQuery(event.target.value);
          setPage(1);
        }} />
      </div>
      <p className="am-meta" role="status">{filtered.length} of {sheet.records.length} student records</p>
      {filtered.length ? <div className="am-table-wrap">
        <table role="table" aria-label="Student result evidence" className="am-table">
          <thead role="rowgroup"><tr role="row">
            <th scope="col" role="columnheader"><LocaleText>Student</LocaleText></th>
            <th scope="col" role="columnheader"><LocaleText>Total / allocation</LocaleText></th>
            <th scope="col" role="columnheader"><LocaleText>Exact total</LocaleText></th>
          </tr></thead>
          <tbody role="rowgroup">{filtered.slice((page - 1) * pageSize, page * pageSize).map((row) =>
            <tr key={row.module_enrollment_id} role="row">
              <th scope="row" role="rowheader">{row.student_name}<div className="am-meta">{row.roll_number}</div></th>
              <td role="cell" data-label="Total / allocation">{row.total} / {row.allocation}</td>
              <td role="cell" data-label="Exact total">{row.exact_total}{row.evidence?.map((e,i)=><div key={i} className="am-meta">{e.title || i+1} · {e.raw_mark} / {e.raw_max_mark} · {e.allocation} → {e.exact_contribution}</div>)}</td>
            </tr>)}</tbody>
        </table>
      </div> : <p>{sheet.records.length ? "No student records match this search." : "This revision has no student records."}</p>}
      <Pager page={page} previous={page > 1 ? "previous" : null} next={page < pages ? "next" : null} onChange={setPage} />
    </>
  );
}

function SheetReview({ initial, back, changed }: {
  initial: ResultSheetSummary; back: () => void; changed: (sheet: ResultSheet) => void;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  const confirmHeading = useRef<HTMLHeadingElement>(null);
  const [sheet, setSheet] = useState<ResultSheet>();
  const [pending, setPending] = useState<Action>();
  const [reason, setReason] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [load, setLoad] = useState(0);

  useEffect(() => heading.current?.focus(), []);
  useEffect(() => { if (pending) confirmHeading.current?.focus(); }, [pending]);
  useEffect(() => {
    let active = true;
    void offeringSheet(initial.module_offering_id, false).then((row) => {
      if (active) {
        setSheet(row);
        changed(row);
      }
    }).catch((caught: unknown) => { if (active) setError(problem(caught)); });
    return () => { active = false; };
  }, [initial.module_offering_id, load, changed]);

  function reload() {
    setSheet(undefined);
    setPending(undefined);
    setError("");
    setNotice("");
    setReason("");
    setLoad((value) => value + 1);
  }

  async function confirm(event: FormEvent) {
    event.preventDefault();
    if (!sheet || !pending || busy || (pending === "return" && !reason.trim())) return;
    setBusy(true);
    setError("");
    try {
      const next = await changeSheet(sheet, pending, pending === "return" ? reason.trim() : undefined);
      setSheet(next);
      changed(next);
      setNotice({ return: "Result sheet returned to the lecturer.", verify: "Result evidence verified.",
        lock: "Result evidence locked." }[pending]);
      setPending(undefined);
      setReason("");
      heading.current?.focus();
    } catch (caught) {
      setError(problem(caught));
    } finally {
      setBusy(false);
    }
  }

  const available: Action[] = sheet?.status === "SUBMITTED" ? ["verify", "return"] : sheet?.status === "VERIFIED" ? ["lock"] : [];

  return (
    <>
      <section className="am-panel" aria-labelledby="verification-sheet">
        <div className="am-page-head"><div>
          <h2 id="verification-sheet" ref={heading} tabIndex={-1}>{sheet?.offering_label ?? initial.offering_label}</h2>
          {sheet && <p>Revision {sheet.revision}</p>}
        </div><button type="button" className="am-button" disabled={busy} onClick={back}><LocaleText>Back to queue</LocaleText></button></div>
        {notice && <p className="am-message am-good" role="status">{notice}</p>}
        {error && <p className="am-message am-error" role="alert">{error}</p>}
        {!sheet && !error && <p role="status"><LocaleText>Loading the result sheet…</LocaleText></p>}
        {sheet && <>
          <div><Status value={sheet.status} /></div>
          {sheet.return_reason && <p className="am-message"><strong><LocaleText>Return reason</LocaleText></strong> {sheet.return_reason}</p>}
          {sheet.status === "LOCKED" ? <p><LocaleText>The locked snapshot is read-only.</LocaleText></p> :
            <Steps labels={["Review totals", pending ? actions[pending].confirm : "Confirm decision"]} current={pending ? 2 : 1} />}
          <p>{sheet.lecturers?.join(", ")} · {sheet.ready_by?.length} / {sheet.lecturers?.length} <LocaleText>Ready</LocaleText></p>
          <details><summary><LocaleText>Approval history</LocaleText></summary>{sheet.history?.map((entry,i)=><p key={i}>{entry}</p>)}</details>
          {pending ? <form className="am-flow" onSubmit={(event) => void confirm(event)}>
            <h3 ref={confirmHeading} tabIndex={-1}>{actions[pending].label}</h3>
            <p>{actions[pending].help} This decision applies to revision {sheet.revision} and every student record on the sheet.</p>
            {pending === "return" && <div className="am-field"><label htmlFor="verification-return-reason"><LocaleText>Return reason</LocaleText></label>
              <LocalizedTextarea id="verification-return-reason" rows={3} maxLength={500} required disabled={busy}
                value={reason} onChange={(event) => setReason(event.target.value)} /></div>}
            <div className="am-actions">
              <button type="submit" className="am-button am-primary" disabled={busy || (pending === "return" && !reason.trim())}>
                {actions[pending].confirm}
              </button>
              <button type="button" className="am-button" disabled={busy} onClick={() => {
                setPending(undefined); setError(""); heading.current?.focus();
              }}><LocaleText>Cancel</LocaleText></button>
              {error && <button type="button" className="am-button" disabled={busy} onClick={reload}><LocaleText>Reload result sheet</LocaleText></button>}
            </div>
          </form> : <div className="am-actions">
            {available.map((action) => <button key={action} type="button"
              className={action === "return" ? "am-button" : "am-button am-primary"} onClick={() => {
                setNotice(""); setError(""); setReason(""); setPending(action);
              }}>{actions[action].label}</button>)}
            <button type="button" className="am-button" onClick={reload}><LocaleText>Reload result sheet</LocaleText></button>
          </div>}
        </>}
        {!sheet && error && <div><button type="button" className="am-button" onClick={reload}><LocaleText>Retry</LocaleText></button></div>}
      </section>
      {sheet && !pending && <section className="am-panel" aria-labelledby="verification-totals">
        <h2 id="verification-totals"><LocaleText>Student totals</LocaleText></h2>
        <p className="am-meta"><LocaleText>Totals are shown before official rounding.</LocaleText></p>
        <EvidenceTable key={sheet.revision} sheet={sheet} />
      </section>}
    </>
  );
}

export function VerificationWeb({ admin = false }: { admin?: boolean } = {}) {
  const [queue, setQueue] = useState<ResultSheetSummary[]>();
  const [selected, setSelected] = useState<ResultSheetSummary>();
  const [filters, setFilters] = useState<Filters>({});
  const [page, setPage] = useState(1);
  const [load, setLoad] = useState(0);
  const [error, setError] = useState("");
  const queueHeading = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    let active = true;
    async function readQueue() {
      const sheets = new Map<string, ResultSheetSummary>();
      for (let number = 1; active; number++) {
        const result = await reviewQueue(number, 100, filters);
        for (const sheet of result.results) sheets.set(sheet.id, sheet);
        if (!result.next) return Array.from(sheets.values());
      }
      return undefined;
    }
    void readQueue().then((rows) => { if (active) setQueue(rows); })
      .catch((caught: unknown) => { if (active) setError(problem(caught)); });
    return () => { active = false; };
  }, [load, filters]);

  const updateQueue = useCallback(({ id, status, revision, return_reason }: ResultSheet) => {
    setQueue((rows) => rows?.map((row) => row.id === id ? { ...row, status, revision, return_reason } : row));
  }, []);
  const filtered = queue?.filter(row => !filters.status || row.status === filters.status) ?? [];
  const lastPage = Math.max(1, Math.ceil(filtered.length / pageSize));
  const currentPage = Math.min(page, lastPage);

  function reload() {
    setQueue(undefined);
    setError("");
    setLoad((count) => count + 1);
  }

  return (
    <div className="am-flow">
      <header className="am-page-head"><div>
        <h1><LocaleText>Verification</LocaleText></h1><p><LocaleText>Review submitted result sheets, request corrections, and lock verified evidence.</LocaleText></p>
      </div>{!admin && <Link href="/student-affairs/reports" className="am-button"><LocaleText>Go to Reports</LocaleText></Link>}</header>
      {!selected && queue && <dl className="am-student-metrics">
        <div><dt><LocaleText>Submitted</LocaleText></dt><dd>{queue.filter((row) => row.status === "SUBMITTED").length}</dd></div>
        <div><dt><LocaleText>Returned</LocaleText></dt><dd>{queue.filter((row) => row.status === "RETURNED").length}</dd></div>
        <div><dt><LocaleText>Locked</LocaleText></dt><dd>{queue.filter((row) => row.status === "LOCKED").length}</dd></div>
      </dl>}
      {selected ? <SheetReview key={selected.id} initial={selected} changed={updateQueue} back={() => {
        setSelected(undefined);
        requestAnimationFrame(() => queueHeading.current?.focus());
      }} /> : <section className="am-panel" aria-labelledby="verification-queue">
        <div className="am-page-head">
          <h2 id="verification-queue" ref={queueHeading} tabIndex={-1}><LocaleText>Result sheets</LocaleText></h2>
          <button type="button" className="am-button" onClick={reload}><LocaleText>Reload queue</LocaleText></button>
        </div>
        <ReviewFilters initial={filters} apply={values => { setFilters(values); setPage(1); reload(); }} />
        {error && <p className="am-message am-error" role="alert">{error}</p>}
        {!queue && !error && <p role="status"><LocaleText>Loading result sheets…</LocaleText></p>}
        {queue && <>
          <p className="am-meta" role="status">{filtered.length} {filtered.length === 1 ? "sheet" : "sheets"}</p>
          {filtered.length ? <div className="am-table-wrap"><table role="table" className="am-table" aria-label="Result sheet queue">
            <thead role="rowgroup"><tr role="row">
              <th scope="col" role="columnheader"><LocaleText>Module offering</LocaleText></th><th scope="col" role="columnheader"><LocaleText>Status</LocaleText></th>
              <th scope="col" role="columnheader"><LocaleText>Revision</LocaleText></th><th scope="col" role="columnheader"><LocaleText>Actions</LocaleText></th>
            </tr></thead>
            <tbody role="rowgroup">{filtered.slice((currentPage - 1) * pageSize, currentPage * pageSize).map((row) =>
              <tr key={row.id} role="row">
                <th scope="row" role="rowheader">{row.offering_label}</th>
                <td role="cell" data-label="Status"><Status value={row.status} /></td>
                <td role="cell" data-label="Revision">{row.revision}</td>
                <td role="cell" data-label="Actions"><button type="button" className="am-button"
                  aria-label={`Open result sheet for ${row.offering_label}`} onClick={() => setSelected(row)}>
                    {row.status === "SUBMITTED" ? "Review" : "View"}
                </button></td>
              </tr>)}</tbody>
          </table></div> : <p>{queue.length ? "No result sheets match these filters." : "No result sheets have been submitted."}</p>}
          <Pager page={currentPage} previous={currentPage > 1 ? "previous" : null}
            next={currentPage < lastPage ? "next" : null} onChange={setPage} />
        </>}
      </section>}
    </div>
  );
}
