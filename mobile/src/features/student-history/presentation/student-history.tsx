import { LocaleText, LocalizedInput } from "@/shared/i18n/localized-text";
import { useEffect, useState, type FormEvent } from "react";

import { authenticatedFetch } from "@/features/auth/data/authenticated-fetch";
import { readJson } from "@/shared/api/client";
import { Icon } from "@/shared/components/icon";
import { useI18n } from "@/shared/i18n/i18n-provider";
import type { EnrollmentStudentOption, EnrollmentStudentOptionPage, StudentHistoryPage } from "@/shared/api/generated";
import { useAppTheme } from "@/shared/theme/theme-provider";

async function get<T>(path: string): Promise<T> {
  return readJson<T>(await authenticatedFetch(path));
}

function studentLabel(student: EnrollmentStudentOption) {
  return student.name ? `${student.name} (${student.username})` : student.username;
}

function PageButtons({ page, previous, next, change }: {
  page: number; previous: string | null; next: string | null; change: (offset: number) => void;
}) {
  const { t } = useI18n();
  return previous || next ? (
    <nav className="am-pager" aria-label={t("Result pages")}>
      <button className="am-button" type="button" aria-label={t("Previous page")} disabled={!previous} onClick={() => change(-1)}><LocaleText>Previous</LocaleText></button>
      <span className="am-pager-status" role="status" aria-live="polite"><LocaleText>Page</LocaleText> {page}</span>
      <button className="am-button" type="button" aria-label={t("Next page")} disabled={!next} onClick={() => change(1)}><LocaleText>Next</LocaleText></button>
    </nav>
  ) : null;
}

function StudentPlacements({ student }: { student: EnrollmentStudentOption }) {
  const [page, setPage] = useState(1);
  const [data, setData] = useState<StudentHistoryPage>();
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    void get<StudentHistoryPage>(`/students/${student.id}/academic-history/?page=${page}`)
      .then((result) => { if (active) setData(result); })
      .catch((caught: unknown) => { if (active) setError(caught instanceof Error ? caught.message : "Could not load history."); });
    return () => { active = false; };
  }, [page, student.id]);

  return (
    <section>
      <h2>{studentLabel(student)}</h2>
      {error ? <p role="alert">{error}</p> : !data ? <p role="status"><LocaleText>Loading history…</LocaleText></p> : <>
        {!data.results.length && <p><LocaleText>No semester placements recorded.</LocaleText></p>}
        {data.results.map((semester) => (
          <section key={semester.id} className="history-semester">
            <h3>{semester.academic_year} · Term {semester.term} · {semester.program} {semester.section} Semester {semester.semester}</h3>
            <p>Roll number {semester.roll_number}</p>
            {!semester.modules.length ? <p><LocaleText>No module enrollments recorded.</LocaleText></p> : (
              <div className="history-table am-table-wrap">
                <table className="am-table" aria-label={`${semester.program} {semester.section} Semester ${semester.semester} modules`}>
                  <thead><tr><th scope="col"><LocaleText>Module</LocaleText></th><th scope="col"><LocaleText>Released marks</LocaleText></th><th scope="col"><LocaleText>Module result</LocaleText></th></tr></thead>
                  <tbody>{semester.modules.map((module) => (
                    <tr key={module.code}>
                      <th scope="row">{module.code}<br />{module.title}</th>
                      <td data-label="Released marks">{module.marks.length ? <ul>{module.marks.map((mark, index) => (
                        <li key={index}>
                          {mark.title} · {mark.raw_mark === null ? mark.status : `${mark.raw_mark} / ${mark.maximum_mark}`}
                          {mark.feedback && <div>{mark.feedback}</div>}
                        </li>
                      ))}</ul> : "No marks released"}</td>
                      <td data-label="Module result">{module.total !== null ? `${module.total} / ${module.allocation} · Locked` :
                        module.result_status?.toLowerCase().replace(/^./, (letter) => letter.toUpperCase()) ?? "Pending"}</td>
                    </tr>
                  ))}</tbody>
                </table>
              </div>
            )}
          </section>
        ))}
        <PageButtons page={page} previous={data.previous} next={data.next} change={(offset) => {
          setData(undefined);
          setPage((current) => current + offset);
        }} />
      </>}
    </section>
  );
}

export function StudentHistoryScreen() {
  const { colorScheme } = useAppTheme();
  const [input, setInput] = useState("");
  const [query, setQuery] = useState<{ search: string; page: number }>();
  const [matches, setMatches] = useState<EnrollmentStudentOptionPage>();
  const [selected, setSelected] = useState<EnrollmentStudentOption>();
  const [error, setError] = useState("");

  useEffect(() => {
    if (!query) return;
    let active = true;
    const params = new URLSearchParams({ search: query.search, page: String(query.page) });
    void get<EnrollmentStudentOptionPage>(`/students/history-options/?${params.toString()}`)
      .then((result) => { if (active) setMatches(result); })
      .catch((caught: unknown) => { if (active) setError(caught instanceof Error ? caught.message : "Could not search students."); });
    return () => { active = false; };
  }, [query]);

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = input.trim();
    if (!text) return;
    setMatches(undefined);
    setSelected(undefined);
    setError("");
    setQuery({ search: text, page: 1 });
  }

  return (
    <div className="student-history" data-theme={colorScheme}>
      <style>{styles}</style>
      <header className="am-page-head"><div><h1><LocaleText>Student history</LocaleText></h1>
        <p><LocaleText>Find a student and review their recorded academic history.</LocaleText></p></div></header>
      <form className="am-panel" onSubmit={search}>
        <label htmlFor="history-search"><LocaleText>Student username or full name</LocaleText></label>
        <div className="history-actions">
          <LocalizedInput id="history-search" type="search" value={input} onChange={(event) => setInput(event.target.value)} maxLength={301} required />
          <button type="submit" disabled={!input.trim()}><Icon name="search" size={17} />{" "}<LocaleText>Search</LocaleText></button>
        </div>
      </form>
      {error && <p role="alert">{error}</p>}
      {query && !error && !matches && <p role="status"><LocaleText>Searching…</LocaleText></p>}
      {matches && (matches.count ? <>
        <ul className="history-students">
          {matches.results.map((student) => (
            <li key={student.id}><button type="button" aria-pressed={selected?.id === student.id}
              onClick={() => setSelected(student)}>{studentLabel(student)}</button></li>
          ))}
        </ul>
        <PageButtons page={query?.page ?? 1} previous={matches.previous} next={matches.next} change={(offset) => {
          if (!query) return;
          setMatches(undefined);
          setSelected(undefined);
          setError("");
          setQuery({ ...query, page: query.page + offset });
        }} />
      </> : <p role="status"><LocaleText>No students found.</LocaleText></p>)}
      {selected && <StudentPlacements key={selected.id} student={selected} />}
    </div>
  );
}

const styles = `
.student-history { color: var(--am-ink, #1c2c2a); display: grid; gap: 16px; }
.student-history h1 { font-size: clamp(26px,3vw,34px); margin: 0; letter-spacing: -.035em; }
.student-history h2 { margin: 24px 0 14px; }
.student-history h3 { margin: 0; font-size: 18px; }
.student-history p { margin-block: 8px; }
.history-actions { display: flex; flex-wrap: wrap; gap: 8px; margin-block: 6px; }
.student-history input, .student-history button { color: inherit; background: var(--am-panel, #fffefa); border: 1px solid var(--am-border, #e3e4dc); border-radius: 11px; min-height: 44px; padding: 9px 12px; font: inherit; box-sizing: border-box; }
.student-history button { display: inline-flex; align-items: center; justify-content: center; gap: 7px; cursor: pointer; font-weight: 650; }
.student-history input { flex: 1 1 220px; min-width: 0; }
.student-history input[type="search"] { padding-left: 38px; background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='20' height='20' viewBox='0 0 24 24' fill='none' stroke='%236c7772' stroke-width='2' stroke-linecap='round'%3E%3Ccircle cx='11' cy='11' r='8'/%3E%3Cpath d='m21 21-4.3-4.3'/%3E%3C/svg%3E"); background-repeat: no-repeat; background-position: 11px center; }
.student-history button[aria-pressed=true] { background: var(--am-subtle, #d9eee8); border-color: var(--am-focus, #176b62); }
.student-history .history-actions button[type=submit] { background: var(--am-action); color: var(--am-action-ink); }
.student-history button:disabled { opacity: .6; }
.history-students { display: flex; flex-wrap: wrap; gap: 8px; padding: 0; list-style: none; }
.history-semester { margin-block: 12px; padding: clamp(14px,2vw,22px); border: 1px solid var(--am-border, #e3e4dc); border-radius: 16px; background: var(--am-panel, #fffefa); }
.history-table { overflow-x: auto; }
.history-table table { width: 100%; min-width: 0; border-collapse: collapse; }
.history-table th, .history-table td { padding: 10px 8px; text-align: left; vertical-align: top; border-top: 1px solid var(--am-border, #e3e4dc); }
.history-table ul { padding-inline-start: 16px; margin: 0; }
.history-table li + li { margin-top: 6px; }
.student-history[data-theme="dark"] { color: #f2f3ed; }
.student-history[data-theme="dark"] input, .student-history[data-theme="dark"] button { background: #1a2724; }
.student-history[data-theme="dark"] button[aria-pressed=true] { background: #24453e; }
`;
