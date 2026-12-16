import { LocaleText } from "@/shared/i18n/localized-text";
import { SetupHierarchy } from "./setup-hierarchy";
import { YearlyLecturers } from "./yearly-lecturers";

export function YearlyLecturersPage() {
  return <div className="am-flow">
    <header className="am-page-head"><div>
      <h1><LocaleText>Yearly lecturer assignments</LocaleText></h1>
      <p><LocaleText>Set each module’s default lecturer after the curriculum and calendar are in place.</LocaleText></p>
    </div></header>
    <SetupHierarchy active="/admin/yearly-lecturers" />
    <YearlyLecturers />
  </div>;
}
