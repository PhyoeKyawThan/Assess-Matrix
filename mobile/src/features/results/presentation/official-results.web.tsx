import { Pager } from "@/features/academics/presentation/web-placement";
import { LocaleText } from "@/shared/i18n/localized-text";
import { useI18n } from "@/shared/i18n/i18n-provider";

import { useOfficialResults } from "../application/use-publication";

export function OfficialResults() {
  const { t } = useI18n();
  const { data, page, error, changePage, retry } = useOfficialResults();
  return <div className="am-flow"><header className="am-page-head"><div><h1><LocaleText>Official results</LocaleText></h1><p><LocaleText>View your published assessment results.</LocaleText></p></div></header>
    <section className="am-panel">
      {data && <div className="am-page-head"><h2>{t("Published results")}</h2><span className="am-badge">{data.count}</span></div>}
      {error && <><p role="alert" className="am-message am-error">{error}</p><button className="am-button" onClick={retry}><LocaleText>Retry</LocaleText></button></>}
      {!data && !error && <p role="status"><LocaleText>Loading…</LocaleText></p>}
      {data?.results.length === 0 && <p><LocaleText>No official results have been published yet.</LocaleText></p>}
      {!!data?.results.length && <div className="am-table-wrap"><table className="am-table" aria-label={t("Official results")}><thead><tr>{["Module", "Academic term", "Semester", "Total", "Exact total"].map((label) => <th key={label}>{t(label)}</th>)}</tr></thead><tbody>{data.results.map((row) => <tr key={`${row.announcement_id}-${row.module_offering_id}`}><th scope="row">{row.module_code} · {row.module_title} · {row.program_code} {row.section}</th><td data-label={t("Academic term")}>{row.period_label}</td><td data-label={t("Semester")}>{row.semester}</td><td data-label={t("Total")} style={{ overflowWrap: "anywhere" }}>{row.total} / {row.allocation}</td><td data-label={t("Exact total")}>{row.exact_total}</td></tr>)}</tbody></table></div>}
      {data && <Pager page={page} previous={data.previous} next={data.next} onChange={changePage} />}
    </section>
  </div>;
}
