import { useEffect, useState } from "react";

import type { AcademicPeriodsRecord, AcademicYearsRecord } from "@/shared/api/generated";

import { listChoices } from "../data/catalog-api";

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
    }).catch((caught: unknown) => { if (active) setError(caught instanceof Error ? caught.message : "The request failed."); });
    return () => { active = false; };
  }, []);
  return { periods, error };
}
