import { Pager, Steps } from "@/features/academics/presentation/web-placement";
import { Icon } from "@/shared/components/icon";
import { useI18n } from "@/shared/i18n/i18n-provider";
import { LocaleText } from "@/shared/i18n/localized-text";
import type { AnnouncementsInput } from "@/shared/api/generated";
import { usePublication } from "../application/use-publication";

export function PublicationWorkspace() {
  const state = usePublication();
  const { t } = useI18n();
  const row = state.active;
  const status = (value: string) => t(value === "PUBLISHED" ? "Published" : "Draft");
  return <div className="am-flow">
    <header className="am-page-head"><div><h1><LocaleText>Result publication</LocaleText></h1><p><LocaleText>Prepare official assessment results from locked module sheets.</LocaleText></p></div></header>
    <Steps labels={["Choose cohort", "Select sheets", "Review publication", "Published"]}
      current={row ? row.status === "PUBLISHED" ? 4 : 3 : state.period && state.program !== undefined ? 2 : 1} />
    {state.error && <p role="alert" className="am-message am-error">{state.error}</p>}
    {row ? <section className="am-panel">
      <div className="am-page-head"><h2><LocaleText>Review publication</LocaleText></h2><button className="am-button" disabled={state.busy} onClick={state.close}><LocaleText>Back</LocaleText></button></div>
      <dl className="am-review-list"><div><dt><LocaleText>Academic term</LocaleText></dt><dd>{row.period_label}</dd></div><div><dt><LocaleText>Semester</LocaleText></dt><dd>{row.semester}</dd></div><div><dt><LocaleText>Program</LocaleText></dt><dd>{row.program_code ?? t("All programs")}</dd></div><div><dt><LocaleText>Enrolled students</LocaleText></dt><dd>{row.student_count}</dd></div><div><dt><LocaleText>Status</LocaleText></dt><dd>{status(row.status)}</dd></div></dl>
      <h3><LocaleText>Selected modules</LocaleText></h3><ul>{row.modules.map((module) => <li key={module.code}>{module.code} · {module.title} ({module.allocation})</li>)}</ul>
      {row.status === "DRAFT" ? <><p className="am-message"><LocaleText>Publishing makes the selected official results visible to their students.</LocaleText></p><button className="am-button am-primary" disabled={state.busy} onClick={() => void state.publish()}><Icon name="check" /><LocaleText>Confirm publication</LocaleText></button></> : <div className="am-actions"><button className="am-button am-primary" disabled={state.busy} onClick={() => void state.exportReport("xlsx")}><Icon name="download" /><LocaleText>Download Excel</LocaleText></button><button className="am-button" disabled={state.busy} onClick={() => void state.exportReport("pdf")}><Icon name="download" /><LocaleText>Download PDF</LocaleText></button></div>}
    </section> : <>
      <section className="am-panel"><h2><LocaleText>Prepare publication</LocaleText></h2>
        {state.termsError && <p role="alert" className="am-message am-error">{state.termsError}</p>}
        <div className="am-form-grid">
          <div className="am-field"><label htmlFor="publication-term"><LocaleText>Academic term</LocaleText></label><select id="publication-term" value={state.period} disabled={!state.periods || state.busy} onChange={(e) => state.choosePeriod(e.target.value)}><option value="">{t("Select term")}</option>{state.periods?.map((period) => <option value={period.id} key={period.id}>{period.label}</option>)}</select></div>
          <div className="am-field"><label htmlFor="publication-semester"><LocaleText>Semester</LocaleText></label><select id="publication-semester" value={state.semester} disabled={state.busy} onChange={(e) => state.chooseSemester(Number(e.target.value))}>{Array.from({ length: 10 }, (_, i) => <option key={i + 1}>{i + 1}</option>)}</select></div>
          <div className="am-field"><label htmlFor="publication-program"><LocaleText>Program</LocaleText></label><select id="publication-program" value={state.program === null ? "ALL" : state.program ?? ""} disabled={state.busy} onChange={(e) => state.chooseProgram(e.target.value === "ALL" ? null : (e.target.value || undefined) as AnnouncementsInput["program_code"] | undefined)}><option value="">{t("Select program")}</option><option value="ALL">{t("All programs")}</option>{state.programOptions.map((program) => <option key={program}>{program}</option>)}</select></div>
        </div>
        <h3><LocaleText>Locked result sheets</LocaleText></h3>
        {state.sheetError && <><p role="alert">{state.sheetError}</p><button onClick={state.retrySheets} className="am-button"><LocaleText>Retry</LocaleText></button></>}
        {state.period && !state.sheets && !state.sheetError && <p role="status"><LocaleText>Loading…</LocaleText></p>}
        {state.sheets?.length === 0 && <p><LocaleText>No locked result sheets for this term and semester.</LocaleText></p>}
        <div className="am-form-grid">{state.sheets?.map((sheet) => <label key={sheet.id} className="am-selection"><input type="checkbox" disabled={state.busy} checked={state.selected.includes(sheet.id)} onChange={() => state.toggle(sheet.id)} /> {sheet.offering_label}</label>)}</div>
        <button className="am-button am-primary" disabled={state.busy || !state.period || state.program === undefined || !state.selected.length} onClick={() => void state.prepare()}><LocaleText>Review publication</LocaleText></button>
      </section>
      <section className="am-panel"><h2><LocaleText>Publication history</LocaleText></h2>{!state.data && !state.error && <p role="status"><LocaleText>Loading…</LocaleText></p>}
        {state.error && <button className="am-button" onClick={state.retry}><LocaleText>Retry</LocaleText></button>}
        {state.data?.results.length === 0 && <p><LocaleText>No result publications yet.</LocaleText></p>}
        {!!state.data?.results.length && <div className="am-table-wrap"><table className="am-table" aria-label={t("Publication history")}><thead><tr>{["Academic term", "Semester", "Program", "Enrolled students", "Status", "Actions"].map((label) => <th key={label}>{t(label)}</th>)}</tr></thead><tbody>{state.data.results.map((item) => <tr key={item.id}><th scope="row">{item.period_label}</th><td data-label={t("Semester")}>{item.semester}</td><td data-label={t("Program")}>{item.program_code ?? t("All programs")}</td><td data-label={t("Enrolled students")}>{item.student_count}</td><td data-label={t("Status")}>{status(item.status)}</td><td data-label={t("Actions")}><button className="am-button" onClick={() => state.review(item)}><LocaleText>View publication</LocaleText></button></td></tr>)}</tbody></table></div>}
        {state.data && <Pager page={state.page} previous={state.data.previous} next={state.data.next} onChange={state.changePage} />}
      </section>
    </>}
  </div>;
}
