import { Link } from "expo-router";
import { useState } from "react";

import { Pager } from "@/features/academics/presentation/web-placement";
import { LocaleText, LocalizedInput } from "@/shared/i18n/localized-text";
import { useI18n } from "@/shared/i18n/i18n-provider";

import { percent, resultStatusLabel, usePeriodReport } from "../application/use-period-report";

export function ReportsWeb() {
  const { t } = useI18n();
  const { periods, termsError, term, page, report, error, chooseTerm, applySearch, changePage, retry } = usePeriodReport();
  const [draft, setDraft] = useState("");
  return <div className="am-flow">
    <header className="am-page-head"><div>
      <h1><LocaleText>Reports</LocaleText></h1>
      <p><LocaleText>Review enrollment, verification and released assessment marks for an academic term.</LocaleText></p>
    </div><Link href="/student-affairs/verification" className="am-button"><LocaleText>Go to Verification</LocaleText></Link></header>
    <section className="am-panel" aria-labelledby="reports-directory">
      <h2 id="reports-directory"><LocaleText>Academic term report</LocaleText></h2>
      <form className="am-form-grid" onSubmit={(event) => { event.preventDefault(); applySearch(draft); }}>
        <div className="am-field"><label htmlFor="report-term"><LocaleText>Academic term</LocaleText></label>
          <select id="report-term" value={term} disabled={!periods} onChange={(event) => chooseTerm(event.target.value)}>
            <option value=""><LocaleText>Select term</LocaleText></option>
            {periods?.map((row) => <option key={row.id} value={row.id}>{row.label}</option>)}
          </select></div>
        <div className="am-field"><label htmlFor="report-search"><LocaleText>Module code or title</LocaleText></label>
          <LocalizedInput id="report-search" type="search" disabled={!term} value={draft} maxLength={150} onChange={(event) => setDraft(event.target.value)} /></div>
        <div className="am-actions"><button className="am-button am-primary" disabled={!term}><LocaleText>Apply filters</LocaleText></button>
          <button className="am-button" type="button" disabled={!term} onClick={() => { setDraft(""); applySearch(""); }}><LocaleText>Clear</LocaleText></button></div>
      </form>
      {termsError && <p className="am-message am-error" role="alert">{termsError}</p>}
      {error && <><p className="am-message am-error" role="alert">{error}</p><button className="am-button" onClick={retry}><LocaleText>Retry</LocaleText></button></>}
      {periods?.length === 0 && <p><LocaleText>No academic terms are available.</LocaleText></p>}
      {term && !report && !error && <p role="status"><LocaleText>Loading report…</LocaleText></p>}
      {report && <>
        <h3>{report.period_label}</h3>
        <dl className="am-student-metrics">
          <div><dt><LocaleText>Enrolled students</LocaleText></dt><dd>{report.enrolled_student_count}</dd></div>
          <div><dt><LocaleText>Module offerings</LocaleText></dt><dd>{report.offering_count}</dd></div>
          <div><dt><LocaleText>Assigned offerings</LocaleText></dt><dd>{report.assigned_offering_count} / {report.offering_count}</dd></div>
          <div><dt><LocaleText>Locked result sheets</LocaleText></dt><dd>{report.locked_offering_count} / {report.offering_count}</dd></div>
        </dl>
        <p className="am-meta"><LocaleText>Mean and median use students with released graded marks for every published item in the module.</LocaleText></p>
        <p role="status" className="am-meta">{report.count} <LocaleText>module offerings</LocaleText></p>
        {report.results.length ? <div className="am-table-wrap"><table role="table" className="am-table" aria-label={t("Academic term report")}>
          <thead><tr>{["Module", "Lecturer", "Result status", "Comparable students", "Comparable items", "Mean", "Median"].map((label) => <th key={label} scope="col">{t(label)}</th>)}</tr></thead>
          <tbody>{report.results.map(({ analytics, lecturer_assigned, result_status }) => <tr key={analytics.scope_id}>
            <th scope="row">{analytics.offering_label}</th>
            <td data-label={t("Lecturer")}>{t(lecturer_assigned ? "Assigned" : "Unassigned")}</td>
            <td data-label={t("Result status")}>{t(resultStatusLabel(result_status))}</td>
            <td data-label={t("Comparable students")}>{analytics.graded_count} / {analytics.student_count}</td>
            <td data-label={t("Comparable items")}>{analytics.comparable_item_count}</td>
            <td data-label={t("Mean")}>{t(percent(analytics.mean))}
              {analytics.mean !== null && <progress className="am-meter" aria-label={t("Mean")} max={100} value={Number(analytics.mean)} />}</td><td data-label={t("Median")}>{t(percent(analytics.median))}</td>
          </tr>)}</tbody>
        </table></div> : <p><LocaleText>No module offerings are available for these filters.</LocaleText></p>}
        <Pager page={page} previous={report.previous} next={report.next} onChange={changePage} />
      </>}
    </section>
  </div>;
}
