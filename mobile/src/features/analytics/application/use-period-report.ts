import { useEffect, useState } from "react";

import { useAcademicTerms } from "@/features/academics/application/use-academic-terms";
import type { PeriodAnalyticsPage } from "@/shared/api/generated";

import { periodAnalytics } from "../data/analytics-api";

export function usePeriodReport() {
  const { periods, error: termsError } = useAcademicTerms();
  const [term, setTerm] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [report, setReport] = useState<PeriodAnalyticsPage>();
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    if (!term) return;
    let active = true;
    void periodAnalytics(term, page, search).then((data) => {
      if (active) setReport(data);
    }).catch((caught: unknown) => {
      if (active) setError(caught instanceof Error ? caught.message : "The request failed.");
    });
    return () => { active = false; };
  }, [term, page, search, revision]);

  function reset() { setReport(undefined); setError(""); }
  return {
    periods, termsError, term, search, page, report, error,
    chooseTerm(value: string) { if (value === term) return; reset(); setTerm(value); setPage(1); },
    applySearch(value: string) { reset(); setSearch(value.trim()); setPage(1); setRevision((n) => n + 1); },
    changePage(value: number) { reset(); setPage(value); },
    retry() { reset(); setRevision((n) => n + 1); },
  };
}

export const resultStatusLabel = (status: string | null) => status ? status[0] + status.slice(1).toLowerCase() : "No result sheet";

export const percent = (value: string | null) => value === null ? "Unavailable" : `${value}%`;
