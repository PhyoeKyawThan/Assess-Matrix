import { useState } from "react";

import { StudentHistoryScreen } from "@/features/student-history/presentation/student-history";
import { EnrollmentWorkspace } from "@/features/academics/presentation/enrollment-web";
import { Icon } from "@/shared/components/icon";
import { LocaleText } from "@/shared/i18n/localized-text";
import { useI18n } from "@/shared/i18n/i18n-provider";
import { useAppTheme } from "@/shared/theme/theme-provider";

import { UsersScreen } from "./users-screen";

export function StudentsWorkspaceScreen() {
  const { palette } = useAppTheme();
  const { t } = useI18n();
  const [view, setView] = useState<"profiles" | "enrollment" | "history">("profiles");
  return <div className="student-workspace" style={{ "--sw-text": palette.text, "--sw-border": palette.border } as React.CSSProperties}>
    <style>{`
      .student-workspace { display: grid; gap: 14px; color: var(--sw-text); }
      .student-workspace-tabs { display: flex; flex-wrap: wrap; gap: 8px; border-bottom: 1px solid var(--sw-border); padding-bottom: 10px; }
      .student-workspace-tabs button { min-height: 42px; display: inline-flex; gap: 8px; align-items: center; padding: 8px 13px; border: 1px solid var(--sw-border); border-radius: 10px; background: transparent; color: inherit; font: inherit; font-weight: 650; cursor: pointer; }
      .student-workspace-tabs button[aria-pressed="true"] { background: #3DC8F2; border-color: #3DC8F2; color: #073148; }
      .student-workspace-tabs button:focus-visible { outline: 2px solid #08799c; outline-offset: 2px; }
    `}</style>
    <nav className="student-workspace-tabs" aria-label={t("Student workspace")}>
      <button type="button" aria-pressed={view === "profiles"} onClick={() => setView("profiles")}>
        <Icon name="users" size={17} /><LocaleText>Student profiles</LocaleText>
      </button>
      <button type="button" aria-pressed={view === "enrollment"} onClick={() => setView("enrollment")}>
        <Icon name="enrollment" size={17} /><LocaleText>Enrollment</LocaleText>
      </button>
      <button type="button" aria-pressed={view === "history"} onClick={() => setView("history")}>
        <Icon name="history" size={17} /><LocaleText>Student history</LocaleText>
      </button>
    </nav>
    {view === "profiles" ? <UsersScreen fixedRole="STUDENT" />
      : view === "enrollment" ? <EnrollmentWorkspace /> : <StudentHistoryScreen />}
  </div>;
}
