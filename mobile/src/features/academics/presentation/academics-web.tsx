import { useState } from "react";
import { useColorScheme } from "react-native";

import { color, darkColor } from "@/shared/theme/tokens";

import { CatalogScreen } from "./catalog-screen";
import { CurriculumEditor } from "./curriculum-editor";
import { YearlyLecturers } from "./yearly-lecturers";

const calendarRecords = [
  { id: "academic-years", label: "Academic years" },
  { id: "academic-periods", label: "Terms" },
  { id: "sections", label: "Sections" },
] as const;

const views = [
  { id: "curriculum", label: "Curriculum" },
  { id: "calendar", label: "Calendar and sections" },
  { id: "lecturers", label: "Yearly lecturer assignments" },
] as const;

export function AcademicsWeb() {
  const [view, setView] = useState<(typeof views)[number]["id"]>("curriculum");
  const [record, setRecord] = useState<(typeof calendarRecords)[number]["id"]>("academic-years");
  const palette = useColorScheme() === "dark" ? darkColor : color;

  return (
    <div className="am-flow">
      <header className="am-page-head"><div>
        <h1>Academics</h1>
        <p>Manage the curriculum, academic calendar, and module staffing.</p>
      </div></header>
      <nav className="am-actions" aria-label="Academic setup">
        {views.map(({ id, label }) => <button key={id} type="button" aria-pressed={view === id}
          className={view === id ? "am-button am-primary" : "am-button"} onClick={() => setView(id)}>{label}</button>)}
      </nav>
      {view === "curriculum" && <section className="am-panel" aria-labelledby="academics-curriculum">
        <h2 id="academics-curriculum">Curriculum editor</h2>
        <CurriculumEditor palette={palette} embedded />
      </section>}
      {view === "calendar" && <section className="am-panel" aria-labelledby="academics-calendar">
        <h2 id="academics-calendar">Academic calendar and sections</h2>
        <div className="am-field"><label htmlFor="academic-calendar-kind">Record type</label>
          <select id="academic-calendar-kind" value={record}
            onChange={(event) => {
              const selected = calendarRecords.find(({ id }) => id === event.target.value);
              if (selected) setRecord(selected.id);
            }}>
            {calendarRecords.map(({ id, label }) => <option key={id} value={id}>{label}</option>)}
          </select></div>
        <CatalogScreen key={record} sections={[record]} embedded />
      </section>}
      {view === "lecturers" && <YearlyLecturers />}
    </div>
  );
}
