import { Link } from "expo-router";
import { useEffect, useRef, useState } from "react";

import { listChoices } from "@/features/academics/data/catalog-api";
import { Pager, problem, useAcademicTerms } from "@/features/academics/presentation/web-placement";
import type { SectionAnalytics, SectionsRecord } from "@/shared/api/generated";

import { sectionAnalytics } from "../data/analytics-api";

const perPage = 20;
const percent = (value: string | null) => value === null ? "Unavailable" : `${value}%`;

function SectionReport({ section, term, back }: { section: SectionsRecord; term?: string; back: () => void }) {
  const heading = useRef<HTMLHeadingElement>(null);
  const [report, setReport] = useState<SectionAnalytics>();
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  const [search, setSearch] = useState("");

  useEffect(() => heading.current?.focus(), []);
  useEffect(() => {
    let active = true;
    void sectionAnalytics(section.id).then((data) => { if (active) setReport(data); })
      .catch((caught: unknown) => { if (active) setError(problem(caught)); });
    return () => { active = false; };
  }, [section.id, revision]);

  const withMarks = report?.offerings.filter((row) => row.graded_count > 0).length;
  const matches = report?.offerings.filter((row) =>
    row.offering_label.toLowerCase().includes(search.trim().toLowerCase())) ?? [];

  return (
    <section className="am-panel" aria-labelledby="reports-section">
      <div className="am-page-head"><div>
        <h2 id="reports-section" ref={heading} tabIndex={-1}>{section.name}</h2>
        {term && <p>{term}</p>}
      </div><button className="am-button" type="button" onClick={back}>Back to sections</button></div>
      {error && <>
        <p role="alert" className="am-message am-error">{error}</p>
        <div><button className="am-button" type="button" onClick={() => {
          setError(""); setRevision((value) => value + 1);
        }}>Retry</button></div>
      </>}
      {!report && !error && <p role="status">Loading section report…</p>}
      {report && <>
        <dl className="am-review-list">
          <div><dt>Module offerings</dt><dd>{report.offerings.length}</dd></div>
          <div><dt>Offerings with comparable released marks</dt><dd>{withMarks}</dd></div>
        </dl>
        {!!report.offerings.length && <>
          <p className="am-meta">Mean and median use only students with comparable released marks.</p>
          <div className="am-field"><label htmlFor="report-module-search">Find a module</label>
            <input id="report-module-search" type="search" value={search}
              onChange={(event) => setSearch(event.target.value)} /></div>
        </>}
        {matches.length ? <div className="am-table-wrap"><table role="table" className="am-table" aria-label="Module analytics">
          <thead role="rowgroup"><tr role="row">
            <th scope="col" role="columnheader">Module offering</th>
            <th scope="col" role="columnheader">Students with comparable marks</th>
            <th scope="col" role="columnheader">Comparable items</th>
            <th scope="col" role="columnheader">Mean</th>
            <th scope="col" role="columnheader">Median</th>
          </tr></thead>
          <tbody role="rowgroup">{matches.map((row) => <tr role="row" key={row.scope_id}>
            <th role="rowheader" scope="row">{row.offering_label}</th>
            <td role="cell" data-label="Students with comparable marks">{row.graded_count} / {row.student_count}</td>
            <td role="cell" data-label="Comparable items">{row.comparable_item_count}</td>
            <td role="cell" data-label="Mean">{percent(row.mean)}</td>
            <td role="cell" data-label="Median">{percent(row.median)}</td>
          </tr>)}</tbody>
        </table></div> : <p>{report.offerings.length ? "No modules match this search." : "This section has no module offerings."}</p>}
      </>}
    </section>
  );
}

export function ReportsWeb() {
  const { periods, error: termsError } = useAcademicTerms();
  const [sections, setSections] = useState<SectionsRecord[]>();
  const [selected, setSelected] = useState<SectionsRecord>();
  const [search, setSearch] = useState("");
  const [period, setPeriod] = useState("");
  const [page, setPage] = useState(1);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  const directoryHeading = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    let active = true;
    void listChoices<SectionsRecord>("sections").then((rows) => { if (active) setSections(rows); })
      .catch((caught: unknown) => { if (active) setError(problem(caught)); });
    return () => { active = false; };
  }, [revision]);

  const termLabels = new Map(periods?.map((row) => [row.id, row.label]));
  const rows = sections?.filter((row) => (!period || row.academic_period_id === period)
    && `${row.name} ${termLabels.get(row.academic_period_id) ?? ""}`.toLowerCase().includes(search.trim().toLowerCase())) ?? [];
  const pages = Math.max(1, Math.ceil(rows.length / perPage));
  const current = Math.min(page, pages);

  return (
    <div className="am-flow">
      <header className="am-page-head"><div>
        <h1>Reports</h1><p>Review section analytics based on released assessment marks.</p>
      </div><Link href="/student-affairs/verification" className="am-button">Go to Verification</Link></header>
      {selected ? <SectionReport key={selected.id} section={selected} term={termLabels.get(selected.academic_period_id)}
        back={() => { setSelected(undefined); requestAnimationFrame(() => directoryHeading.current?.focus()); }} />
        : <section className="am-panel" aria-labelledby="reports-directory">
          <h2 id="reports-directory" ref={directoryHeading} tabIndex={-1}>Section reports</h2>
          <div className="am-form-grid">
            <div className="am-field"><label htmlFor="report-section-search">Section or academic year</label>
              <input id="report-section-search" type="search" value={search} onChange={(event) => {
                setSearch(event.target.value); setPage(1);
              }} /></div>
            <div className="am-field"><label htmlFor="report-term">Academic term</label>
              <select id="report-term" value={period} disabled={!periods} onChange={(event) => {
                setPeriod(event.target.value); setPage(1);
              }}>
                <option value="">All academic terms</option>
                {periods?.map((row) => <option key={row.id} value={row.id}>{row.label}</option>)}
              </select></div>
          </div>
          {termsError && <p className="am-message am-error" role="alert">{termsError}</p>}
          {error && <>
            <p className="am-message am-error" role="alert">{error}</p>
            <div><button className="am-button" type="button" onClick={() => {
              setError(""); setRevision((value) => value + 1);
            }}>Retry</button></div>
          </>}
          {!sections && !error && <p role="status">Loading sections…</p>}
          {sections && <>
            <p className="am-meta" role="status">{rows.length} {rows.length === 1 ? "section" : "sections"}</p>
            {rows.length ? <div className="am-table-wrap"><table role="table" className="am-table" aria-label="Section report directory">
              <thead role="rowgroup"><tr role="row">
                <th scope="col" role="columnheader">Section</th><th scope="col" role="columnheader">Academic term</th>
                <th scope="col" role="columnheader">Actions</th>
              </tr></thead>
              <tbody role="rowgroup">{rows.slice((current - 1) * perPage, current * perPage).map((row) => <tr key={row.id} role="row">
                <th scope="row" role="rowheader">{row.name}</th>
                <td role="cell" data-label="Academic term">{termLabels.get(row.academic_period_id) ?? "Unavailable"}</td>
                <td role="cell" data-label="Actions"><button className="am-button" type="button"
                  aria-label={`View report for ${row.name}`} onClick={() => setSelected(row)}>View report</button></td>
              </tr>)}</tbody>
            </table></div> : <p>{sections.length ? "No sections match these filters." : "No sections are available."}</p>}
            <Pager page={current} previous={current > 1 ? "previous" : null}
              next={current < pages ? "next" : null} onChange={setPage} />
          </>}
        </section>}
    </div>
  );
}
