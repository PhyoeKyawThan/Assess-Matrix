import { useState } from "react";

import { StudentHistoryScreen } from "@/features/student-history/presentation/student-history";
import { EnrollmentWorkspace } from "@/features/academics/presentation/enrollment-web";
import { Icon } from "@/shared/components/icon";
import { LocaleText } from "@/shared/i18n/localized-text";
import { useI18n } from "@/shared/i18n/i18n-provider";

import { UsersScreen } from "./users-screen";

export function StudentsWorkspaceScreen() {
  const { t } = useI18n();
  const [view, setView] = useState<"profiles" | "enrollment" | "history">("profiles");
  return <div className="am-flow">
    <nav className="am-segments" aria-label={t("Student workspace")}>
      <button className="am-button" type="button" aria-pressed={view === "profiles"} onClick={() => setView("profiles")}>
        <Icon name="users" size={17} /><LocaleText>Student profiles</LocaleText>
      </button>
      <button className="am-button" type="button" aria-pressed={view === "enrollment"} onClick={() => setView("enrollment")}>
        <Icon name="enrollment" size={17} /><LocaleText>Enrollment</LocaleText>
      </button>
      <button className="am-button" type="button" aria-pressed={view === "history"} onClick={() => setView("history")}>
        <Icon name="history" size={17} /><LocaleText>Student history</LocaleText>
      </button>
    </nav>
    {view === "profiles" ? <UsersScreen fixedRole="STUDENT" />
      : view === "enrollment" ? <EnrollmentWorkspace /> : <StudentHistoryScreen />}
  </div>;
}
