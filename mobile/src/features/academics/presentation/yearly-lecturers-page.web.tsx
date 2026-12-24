import { LocaleText } from "@/shared/i18n/localized-text";
import { SetupHierarchy } from "./setup-hierarchy";
import { YearlyLecturers } from "./yearly-lecturers";

export function YearlyLecturersPage({ embedded = false }: { embedded?: boolean } = {}) {
  if (embedded) return <div className="am-flow"><YearlyLecturers /></div>;
  return <div className="am-flow">
    <header className="am-page-head"><div>
      <h1><LocaleText>Module assignments</LocaleText></h1>
      <p><LocaleText>Assign a teaching team to each module, program and section for this term.</LocaleText></p>
    </div></header>
    <SetupHierarchy active="/admin/yearly-lecturers" />
    <YearlyLecturers />
  </div>;
}
