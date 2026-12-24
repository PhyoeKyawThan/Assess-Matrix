import { Link } from "expo-router";
import { useState } from "react";

import { CatalogScreen } from "@/features/academics/presentation/catalog-screen";
import { Icon } from "@/shared/components/icon";
import { MetricCards } from "@/shared/components/workspace";
import { useI18n } from "@/shared/i18n/i18n-provider";
import { LocalizedInput } from "@/shared/i18n/localized-text";

import { useLecturerCatalog } from "../data/lecturer-catalog";

export function LecturerModulesWeb() {
  const { t } = useI18n();
  const { catalog, error, reload } = useLecturerCatalog();
  const [roster, setRoster] = useState(false);
  const [search, setSearch] = useState("");
  const modules = catalog?.offerings.filter((row) => row.label.toLowerCase().includes(search.trim().toLowerCase()));
  return <div className="am-flow">
    <header className="am-page-head"><div>
      <h1>{t("My modules")}</h1>
      <p>{t("Open an assigned module to manage assessments and result sheets.")}</p>
    </div>
      <Link href="/lecturer/assessments" className="am-button am-primary">{t("Assessments")}</Link>
    </header>
    <nav className="am-segments" aria-label={t("Teaching")}>
      <button type="button" className="am-button" aria-pressed={!roster} onClick={() => setRoster(false)}>{t("Module offerings")}</button>
      <button type="button" className="am-button" aria-pressed={roster} onClick={() => setRoster(true)}>{t("Module rosters")}</button>
    </nav>
    {roster ? <CatalogScreen embedded readOnly sections={["module-enrollments"]} /> : <>
      {error && <div className="am-panel"><p role="alert" className="am-message am-error">{error}</p>
        <button className="am-button" onClick={reload}>{t("Retry")}</button></div>}
      {!catalog && !error && <p role="status">{t("Loading records…")}</p>}
      {catalog && <MetricCards entries={[
        { label: "Assigned offerings", value: catalog.offerings.length, icon: "teaching" },
        { label: "Draft plans", value: catalog.plans.filter((plan) => plan.state === "DRAFT").length, icon: "assessments" },
        { label: "Open assessments", value: catalog.items.filter((item) => item.state === "OPEN").length, icon: "tasks" },
      ]} />}
      {modules && <section className="am-panel">
        <div className="am-page-head"><h2>{t("Module offerings")} · {modules.length}</h2>
          <div className="am-field"><LocalizedInput type="search" aria-label="Search modules" placeholder="Search modules"
            value={search} onChange={(event) => setSearch(event.target.value)} /></div>
        </div>
        {modules.length === 0 && <p className="am-meta">{t(search ? "No records match these filters." : "No module offerings are available.")}</p>}
        <div>{modules.map((module) => <article key={module.id} className="am-line">
          <span className="am-line-icon"><Icon name="teaching" size={21} /></span>
          <div className="am-line-copy"><strong>{module.module_code}</strong><p className="am-meta">{module.label}</p></div>
          <div className="am-actions">
            <Link className="am-button" href={{ pathname: "/lecturer/assessments", params: { offering: module.id } }}>{t("Assessments")}</Link>
            <Link className="am-button" href={{ pathname: "/lecturer/markbook", params: { offering: module.id } }}>{t("Markbook")}</Link>
          </div>
        </article>)}</div>
      </section>}
    </>}
  </div>;
}
