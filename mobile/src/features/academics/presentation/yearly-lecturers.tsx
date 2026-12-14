import { useEffect, useState, type FormEvent } from "react";

import { authenticatedFetch } from "@/features/auth/data/authenticated-fetch";
import { listUsers } from "@/features/users/data/users-api";
import { readJson } from "@/shared/api/client";
import type { AcademicYearsRecord, AdminUser, YearLecturerModule, YearLecturerPage,
  YearLecturerReceipt } from "@/shared/api/generated";

import { listChoices, saveCatalog } from "../data/catalog-api";

const message = (error: unknown) => error instanceof Error ? error.message : "The request failed.";
const count = (amount: number) => `${amount} offering${amount === 1 ? "" : "s"}`;

function NewYear({ onCreated, onCancel }: {
  onCreated: (year: AcademicYearsRecord) => void; onCancel: () => void;
}) {
  const [name, setName] = useState("");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      onCreated(await saveCatalog<AcademicYearsRecord>("academic-years", {
        name: name.trim(), starts_on: start, ends_on: end,
      }));
    } catch (caught) {
      setError(message(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={(event) => void submit(event)} className="year-lecturer-card">
      <h3>New academic year</h3>
      <div className="year-lecturer-controls">
        <div><label htmlFor="yearly-name">Academic year name</label>
          <input id="yearly-name" maxLength={150} required value={name} onChange={(e) => setName(e.target.value)} /></div>
        <div><label htmlFor="yearly-start">Start date</label>
          <input id="yearly-start" type="date" required value={start} onChange={(e) => setStart(e.target.value)} /></div>
        <div><label htmlFor="yearly-end">End date</label>
          <input id="yearly-end" type="date" required min={start} value={end} onChange={(e) => setEnd(e.target.value)} /></div>
        <button type="submit" disabled={busy || !name.trim()}>Create academic year</button>
        <button type="button" onClick={onCancel} disabled={busy}>Cancel</button>
      </div>
      {error && <p role="alert">{error}</p>}
    </form>
  );
}

function LecturerEditor({ year, module, onSaved, onCancel }: {
  year: string; module: YearLecturerModule; onSaved: (receipt: YearLecturerReceipt) => void; onCancel: () => void;
}) {
  const [input, setInput] = useState("");
  const [query, setQuery] = useState("");
  const [lecturers, setLecturers] = useState<AdminUser[]>([]);
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(true);
  const [selection, setSelection] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    void listUsers({ search: query, role: "LECTURER", status: "true" }, 1).then((result) => {
      if (active) {
        setLecturers(result.results);
        setHasMore(!!result.next);
      }
    }).catch((caught: unknown) => { if (active) setError(message(caught)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [query]);

  async function save() {
    if (!selection || saving) return;
    setSaving(true);
    setError("");
    try {
      const response = await authenticatedFetch(`/academic-years/${year}/module-lecturers/`, {
        method: "POST", body: JSON.stringify({ module_id: module.module_id, lecturer_id: selection }),
      });
      onSaved(await readJson<YearLecturerReceipt>(response, "lecturer_id"));
    } catch (caught) {
      setError(message(caught));
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="year-lecturer-card" aria-label="Lecturer assignment editor">
      <h3>{module.code} · {module.title}</h3>
      <form className="year-lecturer-controls" onSubmit={(event) => {
        event.preventDefault();
        if (input.trim() === query) return;
        setLoading(true);
        setSelection("");
        setError("");
        setQuery(input.trim());
      }}>
        <div><label htmlFor="yearly-lecturer-search">Lecturer username or email</label>
          <input id="yearly-lecturer-search" value={input} maxLength={254} onChange={(e) => setInput(e.target.value)} /></div>
        <button type="submit" disabled={loading || saving}>Find lecturers</button>
      </form>
      {loading ? <p role="status">Loading lecturers…</p> : lecturers.length > 0 ? (
        <div className="year-lecturer-controls">
          <div><label htmlFor="yearly-lecturer">Active lecturer</label>
            <select id="yearly-lecturer" value={selection} disabled={saving} onChange={(e) => setSelection(e.target.value)}>
              <option value="">Select lecturer</option>
              {lecturers.map((lecturer) => <option key={lecturer.id} value={lecturer.id}>{lecturer.username}</option>)}
            </select></div>
          <button type="button" disabled={!selection || saving} onClick={() => void save()}>Save assignment</button>
        </div>
      ) : <p>No active lecturers match.</p>}
      {hasMore && !loading && <p>Search by username or email to narrow the list.</p>}
      {error && <p role="alert">{error}</p>}
      <button type="button" onClick={onCancel} disabled={saving}>Close assignment editor</button>
    </section>
  );
}

export function YearlyLecturers() {
  const [years, setYears] = useState<AcademicYearsRecord[]>();
  const [year, setYear] = useState("");
  const [creating, setCreating] = useState(false);
  const [input, setInput] = useState("");
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);
  const [modules, setModules] = useState<YearLecturerPage>();
  const [editing, setEditing] = useState<YearLecturerModule>();
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    let active = true;
    void listChoices<AcademicYearsRecord>("academic-years")
      .then((rows) => { if (active) setYears(rows); })
      .catch((caught: unknown) => { if (active) setError(message(caught)); });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (!year) return;
    let active = true;
    const params = new URLSearchParams({ search: query, page: String(page) });
    void authenticatedFetch(`/academic-years/${year}/module-lecturers/?${params}`)
      .then(readJson<YearLecturerPage>)
      .then((rows) => { if (active) setModules(rows); })
      .catch((caught: unknown) => { if (active) setError(message(caught)); });
    return () => { active = false; };
  }, [year, query, page]);

  function selectYear(id: string) {
    setYear(id);
    setPage(1);
    setModules(undefined);
    setNotice("");
    setError("");
  }

  return (
    <div className="year-lecturer">
      <style>{styles}</style>
      <h2>Yearly lecturer assignments</h2>
      <div className="year-lecturer-controls">
        <div><label htmlFor="yearly-select">Academic year</label>
          <select id="yearly-select" value={year} disabled={!years || !!editing || creating}
            onChange={(e) => selectYear(e.target.value)}>
            <option value="">Select academic year</option>
            {years?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select></div>
        <button type="button" onClick={() => setCreating(true)} disabled={!!editing || creating}>New academic year</button>
      </div>
      {creating && <NewYear onCancel={() => setCreating(false)} onCreated={(item) => {
        setYears((rows) => [item, ...(rows ?? []).filter((row) => row.id !== item.id)]);
        setCreating(false);
        selectYear(item.id);
        setNotice(`Created ${item.name}.`);
      }} />}
      {year && <>
        <p>Set one default lecturer for each module in this academic year. Teaching still supports offering-specific assignments.</p>
        <form className="year-lecturer-controls" onSubmit={(event) => {
          event.preventDefault();
          if (input.trim() === query && page === 1) return;
          setPage(1);
          setModules(undefined);
          setError("");
          setQuery(input.trim());
        }}>
          <div><label htmlFor="yearly-module-search">Module code or title</label>
            <input id="yearly-module-search" value={input} maxLength={150} onChange={(e) => setInput(e.target.value)} /></div>
          <button type="submit" disabled={!!editing}>Search modules</button>
        </form>
        {notice && <p role="status">{notice}</p>}
        {editing && <LecturerEditor year={year} module={editing} onCancel={() => setEditing(undefined)}
          onSaved={(receipt) => {
            setModules((current) => current && ({
              ...current, results: current.results.map((row) => row.module_id === receipt.module_id
                ? { ...row, lecturer_id: receipt.lecturer_id, lecturer_label: receipt.lecturer_label } : row),
            }));
            setEditing(undefined);
            setNotice(`Assigned ${receipt.lecturer_label}. ${count(receipt.updated_offerings)} updated. ${count(receipt.preserved_offerings)} kept their existing staffing.`);
          }} />}
        {!modules && !error && <p role="status">Loading modules…</p>}
        {modules && !modules.results.length && <p>No modules match.</p>}
        {!!modules?.results.length && <div className="year-lecturer-table"><table aria-label="Yearly module lecturers">
          <thead><tr><th scope="col">Module</th><th scope="col">Default lecturer</th><th scope="col">Assignment</th></tr></thead>
          <tbody>{modules.results.map((module) => <tr key={module.module_id}>
            <th scope="row">{module.code} · {module.title}</th>
            <td>{module.lecturer_label ?? "Unassigned"}</td>
            <td><button type="button" disabled={!!editing || creating} onClick={() => { setNotice(""); setEditing(module); }}
              aria-label={`Assign lecturer for ${module.code}`}>{module.lecturer_id ? "Change" : "Assign"}</button></td>
          </tr>)}</tbody>
        </table></div>}
        {(modules?.previous || modules?.next) && <nav className="year-lecturer-controls" aria-label="Module pages">
          <button type="button" disabled={!modules.previous || !!editing} onClick={() => {
            setModules(undefined); setPage(page - 1);
          }}>Previous</button>
          <span>Page {page}</span>
          <button type="button" disabled={!modules.next || !!editing} onClick={() => {
            setModules(undefined); setPage(page + 1);
          }}>Next</button>
        </nav>}
      </>}
      {error && <p role="alert">{error}</p>}
    </div>
  );
}

const styles = `
.year-lecturer { color: #102d40; }
.year-lecturer h2 { margin-top: 0; font-size: 26px; }
.year-lecturer h3 { margin-block: 0 8px; font-size: 18px; }
.year-lecturer-controls { display: flex; flex-wrap: wrap; align-items: end; gap: 12px; margin-block: 12px; }
.year-lecturer-controls > div { max-width: 100%; }
.year-lecturer label { display: block; margin-bottom: 4px; }
.year-lecturer input, .year-lecturer select, .year-lecturer button { box-sizing: border-box; min-height: 44px; max-width: 100%; border: 1px solid #8196a3; border-radius: 6px; background: #fff; color: inherit; font: inherit; padding-inline: 10px; }
.year-lecturer button:disabled { opacity: .6; }
.year-lecturer-table { overflow: auto; }
.year-lecturer table { width: 100%; border-collapse: collapse; min-width: 410px; }
.year-lecturer :is(th, td) { padding: 10px 8px; border-top: 1px solid #8196a3; text-align: left; }
.year-lecturer-card { border: 1px solid #8196a3; border-radius: 8px; padding: 12px; margin-block: 12px; }
@media (prefers-color-scheme: dark) {
  .year-lecturer { color: #f2f8fa; }
  .year-lecturer input, .year-lecturer select, .year-lecturer button { background: #132733; }
}
`;
