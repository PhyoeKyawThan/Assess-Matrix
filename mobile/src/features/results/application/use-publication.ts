import { useEffect, useState } from "react";

import { useAcademicTerms } from "@/features/academics/application/use-academic-terms";
import type { AnnouncementsInput, AnnouncementsPage, AnnouncementsRecord, OfficialResultPage, ResultSheetSummary } from "@/shared/api/generated";

import { announcements, lockedSheets, officialResults, prepareAnnouncement, publishAnnouncement, type ExportFormat } from "../data/publication-api";
import { downloadReport } from "../data/report-download";

const problem = (error: unknown) => error instanceof Error ? error.message : "The request failed.";
export function usePublication() {
  const { periods, error: termsError } = useAcademicTerms();
  const [period, setPeriod] = useState("");
  const [semester, setSemester] = useState(1);
  const [program, setProgram] = useState<AnnouncementsInput["program_code"]>();
  const [sheets, setSheets] = useState<ResultSheetSummary[]>();
  const [selected, setSelected] = useState<string[]>([]);
  const [active, setActive] = useState<AnnouncementsRecord>();
  const [data, setData] = useState<AnnouncementsPage>();
  const [page, setPage] = useState(1);
  const [revision, setRevision] = useState(0);
  const [sheetRevision, setSheetRevision] = useState(0);
  const [error, setError] = useState("");
  const [sheetError, setSheetError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let current = true;
    void announcements(page).then((rows) => { if (current) setData(rows); })
      .catch((caught: unknown) => { if (current) setError(problem(caught)); });
    return () => { current = false; };
  }, [page, revision]);
  useEffect(() => {
    if (!period) return;
    let current = true;
    void lockedSheets(period, semester).then((rows) => { if (current) setSheets(rows); })
      .catch((caught: unknown) => { if (current) setSheetError(problem(caught)); });
    return () => { current = false; };
  }, [period, semester, sheetRevision]);
  function resetSheets() { setSelected([]); setSheets(undefined); setSheetError(""); setError(""); }
  function reload() { setPage(1); setRevision((value) => value + 1); }
  async function run(action: () => Promise<void>) {
    if (busy) return;
    setBusy(true); setError("");
    try { await action(); } catch (caught) { setError(problem(caught)); } finally { setBusy(false); }
  }
  return {
    periods, termsError, period, semester, program, sheets: sheets?.filter(row=> !program || row.program_code===program || row.program_code==="LEGACY"), selected, active, data, page, error, sheetError, busy,
    programOptions: semester <= 2 ? ["CST"] as const : ["CS", "CT"] as const,
    choosePeriod(value: string) { if (value !== period) { resetSheets(); setPeriod(value); } },
    chooseSemester(value: number) { if (value !== semester) { resetSheets(); setSemester(value); setProgram(undefined); } },
    chooseProgram(value: AnnouncementsInput["program_code"] | undefined) { if (program!==value) setSelected([]); setProgram(value); },
    toggle(id: string) { setSelected((ids) => ids.includes(id) ? ids.filter((entry) => entry !== id) : ids.length < 100 ? [...ids, id] : ids); },
    retrySheets() { resetSheets(); setSheetRevision((n) => n + 1); },
    review(row: AnnouncementsRecord) { setError(""); setActive(row); },
    close() { setError(""); setActive(undefined); },
    changePage(value: number) { setData(undefined); setError(""); setPage(value); },
    retry() { setError(""); setRevision((value) => value + 1); },
    prepare() { if (program === undefined) return; return run(async () => { setActive(await prepareAnnouncement({ academic_period_id: period, semester, program_code: program, result_sheet_ids: selected })); reload(); }); },
    publish() { if (!active) return; return run(async () => { setActive(await publishAnnouncement(active.id)); reload(); }); },
    exportReport(format: ExportFormat) { if (!active) return; return run(() => downloadReport(active.id, format)); },
  };
}

export function useOfficialResults() {
  const [data, setData] = useState<OfficialResultPage>();
  const [page, setPage] = useState(1);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    let current = true;
    void officialResults(page).then((rows) => { if (current) setData(rows); })
      .catch((caught: unknown) => { if (current) setError(problem(caught)); });
    return () => { current = false; };
  }, [page, revision]);
  return { data, page, error, changePage(value: number) { setData(undefined); setError(""); setPage(value); }, retry() { setError(""); setRevision((value) => value + 1); } };
}
