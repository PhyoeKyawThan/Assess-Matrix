import { Icon } from "@/shared/components/icon";
import { useI18n } from "@/shared/i18n/i18n-provider";

import { marksFromUnits, type DraftPlan } from "../data/plan-allocations";

export function DraftPlanWeb({ plans, plan, select, add, open, edit, create }: {
  plans: DraftPlan[]; plan?: DraftPlan; select: (id: string) => void;
  add: (groupId?: string) => void; open: (id: string) => void; edit: () => void; create: () => void;
}) {
  const { t } = useI18n();
  if (!plan) return <section className="am-panel">
    <div className="am-page-head"><div><h2>{t("Start a draft plan")}</h2>
      <p>{t("Choose a module and set the marks available for its assessments.")}</p></div>
      <button type="button" className="am-button am-primary" onClick={create}><Icon name="add" />{t("Create plan")}</button>
    </div>
  </section>;
  const items = plan.groups.flatMap((group) => group.items);
  const over = plan.reserved > plan.total;
  return <div className="am-split">
    <section className="am-panel">
      <div className="am-page-head"><h2>{t("Draft plan")}</h2>
        <button type="button" className="am-button" onClick={edit}><Icon name="edit" />{t("Review plan")}</button>
      </div>
      <div className="am-field"><label htmlFor="draft-plan">{t("Module and revision")}</label>
        <select id="draft-plan" value={plan.id} onChange={(event) => select(event.target.value)}>
          {plans.map((entry) => <option key={entry.id} value={entry.id}>{entry.label}</option>)}
        </select>
      </div>
      <div className="am-page-head"><h2>{t("Assessment items")} · {items.length}</h2>
        <button type="button" className="am-button am-primary" disabled={Number(plan.available) <= 0}
          onClick={() => add()}><Icon name="add" />{t("Add item")}</button>
      </div>
      {!plan.groups.length && <p className="am-meta">{t("Give each item a name, such as Assignment 1 or Tutorial 2, and allocate its marks.")}</p>}
      <div>{plan.groups.map((group) => group.items.length ? group.items.map((item) =>
        <div key={item.id} className="am-line">
          <span className="am-line-icon"><Icon name="assessments" /></span>
          <div className="am-line-copy"><strong>{item.title}</strong><p className="am-meta">{Number(item.allocated_mark)} {t("marks")}</p></div>
          <button type="button" className="am-button" onClick={() => open(item.id)} aria-label={t("Edit") + " " + item.title}>
            <Icon name="edit" />{t("Edit")}
          </button>
        </div>) : <div key={group.id} className="am-line">
          <div className="am-line-copy"><strong>{group.title}</strong>
            <p className="am-meta">{Number(group.allocated_mark)} {t("marks reserved without an item")}</p></div>
          <button type="button" className="am-button" onClick={() => add(group.id)}>{t("Finish item")}</button>
        </div>)}</div>
    </section>
    <aside className="am-panel">
      <h2>{t("Mark allocation")}</h2>
      <div><strong style={{ fontSize: 30 }}>{plan.available}</strong> {t("marks available")}</div>
      <progress className="am-meter" aria-label={t("Mark allocation")} max={plan.total} value={plan.reserved} />
      <div className="am-page-head"><span>{t("Allocated marks")}</span><strong>{marksFromUnits(plan.reserved)}</strong></div>
      <div className="am-page-head"><span>{t("Plan total")}</span><strong>{marksFromUnits(plan.total)}</strong></div>
      {over && <p role="alert" className="am-message am-error">{t("Allocations exceed the plan total.")}</p>}
      <p className="am-meta">{t("Allocate all marks before publishing the plan. Each item can then be published separately.")}</p>
    </aside>
  </div>;
}
