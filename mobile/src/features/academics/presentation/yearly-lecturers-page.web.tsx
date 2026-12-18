import { LocaleText } from "@/shared/i18n/localized-text";
import { SetupHierarchy } from "./setup-hierarchy";
import { YearlyLecturers } from "./yearly-lecturers";

export function YearlyLecturersPage() {
  return <div className="am-flow">
    <header className="am-page-head"><div>
      <h1><LocaleText>Module assignments</LocaleText></h1>
      <p><LocaleText>Assign each module to a lecturer for one academic term.</LocaleText></p>
    </div></header>
    <SetupHierarchy active="/admin/yearly-lecturers" />
    <YearlyLecturers />
  </div>;
}
