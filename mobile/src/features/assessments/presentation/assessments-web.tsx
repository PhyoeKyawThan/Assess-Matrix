import { LocaleText, LocalizedInput } from "@/shared/i18n/localized-text";
import { Link } from "expo-router";
import { useState } from "react";
import { useAppTheme } from "@/shared/theme/theme-provider";

import type { CatalogRow } from "@/features/academics/data/catalog-api";
import { CatalogEditor } from "@/features/academics/presentation/catalog-screen";
import { Pager } from "@/features/academics/presentation/web-placement";
import { LecturerItemWorkspace } from "@/features/submissions/presentation/submission-workspace";
import { CAMPUS_TIME_ZONE } from "@/shared/components/date-picker-value";

import { offeringForItem, useLecturerCatalog, type LecturerCatalog } from "../data/lecturer-catalog";

const tabs = [
  { id: "assessment-plans", label: "Plans", singular: "plan" },
  { id: "assessment-categories", label: "Categories", singular: "category" },
  { id: "assessment-items", label: "Items", singular: "assessment" },
  { id: "assessment-extensions", label: "Extensions", singular: "extension" },
] as const;

type Resource = (typeof tabs)[number]["id"];
type DirectoryRow = { record: CatalogRow; title: string; detail: string; offering?: string; state?: string };

const campusDate = new Intl.DateTimeFormat("en-GB", {
  timeZone: CAMPUS_TIME_ZONE, dateStyle: "medium", timeStyle: "short",
});
const displayState = (state: string) => state.charAt(0) + state.slice(1).toLowerCase();
const pageSize = 20;

function directory(catalog: LecturerCatalog, resource: Resource): DirectoryRow[] {
  const label = (id?: string) => catalog.offerings.find((offering) => offering.id === id)?.label ?? "Module offering";
  const planFor = (id: string) => catalog.plans.find((plan) => plan.id === id);
  if (resource === "assessment-plans") return catalog.plans.map((plan) => ({
    record: plan, title: label(plan.module_offering_id), detail: `Revision ${plan.revision} · ${plan.allocated_mark} allocated marks`,
    offering: plan.module_offering_id, state: plan.state,
  }));
  if (resource === "assessment-categories") return catalog.categories.map((category) => {
    const plan = planFor(category.assessment_plan_id);
    return { record: category, title: category.title,
      detail: `${label(plan?.module_offering_id)} · ${category.allocated_mark} allocated marks`,
      offering: plan?.module_offering_id, state: plan?.state };
  });
  if (resource === "assessment-items") return catalog.items.map((item) => {
    const offering = offeringForItem(catalog, item);
    return { record: item, title: item.title, detail: `${label(offering)} · Due ${campusDate.format(new Date(item.ends_at))} MMT`,
      offering, state: item.state };
  });
  return catalog.extensions.map((extension) => {
    const item = catalog.items.find((candidate) => candidate.id === extension.assessment_item_id);
    const offering = item && offeringForItem(catalog, item);
    return { record: extension, title: item?.title ?? "Assessment extension",
      detail: `Until ${campusDate.format(new Date(extension.ends_at))} MMT · ${extension.reason}`, offering };
  });
}

export function AssessmentsWeb() {
  const palette = useAppTheme().palette;
  const { catalog, error, reload } = useLecturerCatalog(true);
  const [resource, setResource] = useState<Resource>("assessment-plans");
  const [active, setActive] = useState<DirectoryRow | null>();
  const [search, setSearch] = useState("");
  const [offering, setOffering] = useState("");
  const [state, setState] = useState("");
  const [page, setPage] = useState(1);
  const [notice, setNotice] = useState("");
  const tab = tabs.find((candidate) => candidate.id === resource)!;
  const rows = catalog ? directory(catalog, resource) : [];
  const states = Array.from(new Set(rows.flatMap((row) => row.state ? [row.state] : [])));
  const filtered = rows.filter((row) => (!offering || offering === row.offering) && (!state || row.state === state)
    && `${row.title} ${row.detail}`.toLowerCase().includes(search.trim().toLowerCase()));
  const lastPage = Math.max(1, Math.ceil(filtered.length / pageSize));
  const currentPage = Math.min(page, lastPage);
  const visible = filtered.slice((currentPage - 1) * pageSize, currentPage * pageSize);
  const planForCategory = (id: string | undefined) => {
    const category = catalog?.categories.find((row) => row.id === id);
    return catalog?.plans.find((row) => row.id === category?.assessment_plan_id);
  };
  const draftCategoryId = resource === "assessment-items" && active?.state === "DRAFT" &&
    typeof active.record.category_id === "string" && planForCategory(active.record.category_id)?.state === "DRAFT"
    ? active.record.category_id : undefined;

  function changeResource(next: Resource) {
    setResource(next);
    setActive(undefined);
    setSearch("");
    setState("");
    setPage(1);
    setNotice("");
  }

  function open(row: DirectoryRow | null) {
    setActive(row);
    setNotice("");
  }

  return (
    <div className="am-flow">
      <header className="am-page-head"><div>
        <h1><LocaleText>Assessments</LocaleText></h1>
        <p><LocaleText>Build plans, schedule coursework, and review submissions.</LocaleText></p>
      </div><Link href="/lecturer/markbook" className="am-button"><LocaleText>Go to Markbook</LocaleText></Link></header>
      <nav className="am-actions" aria-label="Assessment setup">
        {tabs.map((entry) => <button key={entry.id} type="button" aria-pressed={entry.id === resource}
          className={entry.id === resource ? "am-button am-primary" : "am-button"}
          onClick={() => changeResource(entry.id)}>{entry.label}</button>)}
      </nav>
      {error && <section className="am-panel">
        <p role="alert" className="am-message am-error">{error}</p>
        <div><button type="button" className="am-button" onClick={reload}><LocaleText>Retry</LocaleText></button></div>
      </section>}
      {!catalog && !error && <p role="status"><LocaleText>Loading assessments…</LocaleText></p>}
      {catalog && active === undefined && <section className="am-panel">
        <div className="am-page-head"><h2>{tab.label}</h2>
          <button className="am-button am-primary" type="button" onClick={() => open(null)}>New {tab.singular}</button>
        </div>
        {notice && <p className="am-message am-good" role="status">{notice}</p>}
        <div className="am-form-grid">
          <div className="am-field"><label htmlFor="assessment-search">Search {tab.label.toLowerCase()}</label>
            <LocalizedInput id="assessment-search" type="search" value={search} onChange={(event) => {
              setSearch(event.target.value); setPage(1);
            }} /></div>
          <div className="am-field"><label htmlFor="assessment-offering-filter"><LocaleText>Module offering</LocaleText></label>
            <select id="assessment-offering-filter" value={offering} onChange={(event) => {
              setOffering(event.target.value); setPage(1);
            }}>
              <option value=""><LocaleText>All assigned offerings</LocaleText></option>
              {catalog.offerings.map((row) => <option key={row.id} value={row.id}>{row.label}</option>)}
            </select></div>
          {states.length > 0 && <div className="am-field"><label htmlFor="assessment-state"><LocaleText>Status</LocaleText></label>
            <select id="assessment-state" value={state} onChange={(event) => {
              setState(event.target.value); setPage(1);
            }}>
              <option value=""><LocaleText>All statuses</LocaleText></option>
              {states.map((value) => <option key={value} value={value}>{displayState(value)}</option>)}
            </select></div>}
        </div>
        <p role="status" className="am-meta">{filtered.length} {filtered.length === 1 ? "record" : "records"}</p>
        {visible.length ? <div className="am-table-wrap"><table role="table" aria-label={tab.label} className="am-table">
          <thead role="rowgroup"><tr role="row">
            <th scope="col" role="columnheader"><LocaleText>Name</LocaleText></th>
            {states.length > 0 && <th scope="col" role="columnheader"><LocaleText>Status</LocaleText></th>}
            <th scope="col" role="columnheader"><LocaleText>Actions</LocaleText></th>
          </tr></thead>
          <tbody role="rowgroup">{visible.map((row) => <tr role="row" key={row.record.id}>
            <th scope="row" role="rowheader">{row.title}<div className="am-meta">{row.detail}</div></th>
            {states.length > 0 && <td role="cell" data-label="Status">
              {row.state && <span className="am-badge">{displayState(row.state)}</span>}
            </td>}
            <td role="cell" data-label="Actions"><div className="am-actions">
              <button type="button" className="am-button" aria-label={`Open ${row.title}`}
                onClick={() => open(row)}><LocaleText>Open</LocaleText></button>
              {resource === "assessment-items" && row.state !== "DRAFT" &&
                <Link href={{ pathname: "/lecturer/markbook", params: { item: row.record.id } }}
                  className="am-button" aria-label={`Open markbook for ${row.title}`}><LocaleText>Markbook</LocaleText></Link>}
            </div></td>
          </tr>)}</tbody>
        </table></div> : <p>{rows.length ? "No records match these filters." : `No ${tab.label.toLowerCase()} yet.`}</p>}
        <Pager page={currentPage} previous={currentPage > 1 ? "previous" : null}
          next={currentPage < lastPage ? "next" : null} onChange={setPage} />
      </section>}
      {catalog && active !== undefined && <>
        <section className="am-panel">
          {active && <div className="am-page-head">
            <p className="am-meta">{active.state ? `${displayState(active.state)} · ` : ""}{active.detail}</p>
            {resource === "assessment-items" && active.state !== "DRAFT" &&
              <Link href={{ pathname: "/lecturer/markbook", params: { item: active.record.id } }}
                className="am-button"><LocaleText>Open this markbook</LocaleText></Link>}
          </div>}
          <CatalogEditor key={active?.record.id ?? resource} resource={resource} item={active?.record ?? null}
            palette={palette} close={() => setActive(undefined)} saved={() => {
              setNotice(active ? "Changes saved." : "Record created.");
              setState("");
              setActive(undefined);
              reload();
            }}
            web={{
              heading: active?.title ?? `New ${tab.singular}`,
              publishBlocked: !!draftCategoryId,
              readOnly: active?.state !== undefined && active.state !== "DRAFT" ||
                (resource === "assessment-items" && !!active && !draftCategoryId),
              options: {
                "module-offerings": catalog.offerings.map(({ id, label }) => ({ id, label })),
                "assessment-plans": catalog.plans.filter((plan) => plan.state === "DRAFT").map((plan) => ({
                  id: plan.id, label: `${catalog.offerings.find((row) => row.id === plan.module_offering_id)?.label ?? "Module offering"} · Revision ${plan.revision}`,
                })),
                "assessment-categories": catalog.categories.filter((category) => planForCategory(category.id)?.state === "DRAFT")
                  .map((category) => ({
                    id: category.id, label: `${category.title} · ${catalog.offerings.find((row) => row.id === planForCategory(category.id)?.module_offering_id)?.label ?? "Module offering"}`,
                  })),
                "assessment-items": catalog.items.filter((item) => item.state === "OPEN" || item.state === "SCHEDULED")
                  .map(({ id, title }) => ({ id, label: title })),
              },
            }} />
        </section>
        {active && resource === "assessment-items" && <section className="am-panel" aria-label="Materials and submissions">
          <LecturerItemWorkspace key={active.record.id} itemId={active.record.id} draftCategoryId={draftCategoryId} />
        </section>}
      </>}
    </div>
  );
}
