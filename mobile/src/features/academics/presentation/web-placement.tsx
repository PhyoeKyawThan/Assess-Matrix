import { LocaleText } from "@/shared/i18n/localized-text";
import { useEffect, useState } from "react";

import { Icon } from "@/shared/components/icon";

import type { AcademicPeriodsRecord, AcademicYearsRecord } from "@/shared/api/generated";

import { listChoices } from "../data/catalog-api";

export const problem = (error: unknown) => error instanceof Error ? error.message : "The request failed.";

export function useAcademicTerms() {
  const [periods, setPeriods] = useState<(AcademicPeriodsRecord & { label: string })[]>();
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    void Promise.all([listChoices<AcademicPeriodsRecord>("academic-periods"),
      listChoices<AcademicYearsRecord>("academic-years")]).then(([rows, years]) => {
      if (!active) return;
      const labels = new Map(years.map((year) => [year.id, year.name]));
      setPeriods(rows.map((row) => ({
        ...row, label: `${labels.get(row.academic_year_id) ?? row.starts_at.slice(0, 10)} · Term ${row.term}`,
      })));
    }).catch((caught: unknown) => { if (active) setError(problem(caught)); });
    return () => { active = false; };
  }, []);
  return { periods, error };
}

export function Steps({ labels, current }: { labels: readonly string[]; current: number }) {
  return (
    <ol className="am-steps" aria-label="Workflow steps">
      {labels.map((label, index) => (
        <li key={label} aria-current={current === index + 1 ? "step" : undefined}>
          <span className="am-step-number" aria-hidden="true">{index + 1}</span>{label}
        </li>
      ))}
    </ol>
  );
}

export function Pager({ page, previous, next, onChange }: {
  page: number; previous: string | null; next: string | null; onChange: (page: number) => void;
}) {
  if (!previous && !next) return null;
  return (
    <nav className="am-pager" aria-label="Result pages">
      <button className="am-button" type="button" disabled={!previous} onClick={() => onChange(page - 1)}><Icon name="back" size={16} />{" "}<LocaleText>Previous</LocaleText></button>
      <span>Page {page}</span>
      <button className="am-button" type="button" disabled={!next} onClick={() => onChange(page + 1)}><LocaleText>Next</LocaleText>{" "}<Icon name="next" size={16} /></button>
    </nav>
  );
}
