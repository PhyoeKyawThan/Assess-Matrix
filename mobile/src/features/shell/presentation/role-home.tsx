import { Link } from "expo-router";
import { useEffect, useState } from "react";
import { Pressable, View } from "react-native";

import { listCatalog } from "@/features/academics/data/catalog-api";
import { history } from "@/features/analytics/data/analytics-api";
import { inbox } from "@/features/notifications/data/inbox-api";
import { allStudentItems } from "@/features/submissions/data/submission-api";
import { listUsers } from "@/features/users/data/users-api";
import { CAMPUS_TIME_ZONE } from "@/shared/components/date-picker-value";
import { Icon, type IconName } from "@/shared/components/icon";
import { MetricCards, PageHeading, Panel, PercentageBar } from "@/shared/components/workspace";
import { Text } from "@/shared/i18n/localized-text";
import { useAppTheme } from "@/shared/theme/theme-provider";

import { useWorkspaceSummary } from "./use-workspace";

const date = new Intl.DateTimeFormat("en-GB", { timeZone: CAMPUS_TIME_ZONE, dateStyle: "medium", timeStyle: "short" });

async function adminOverview() {
  const [students, offerings, notices] = await Promise.all([
    listUsers({ search: "", role: "STUDENT", status: "true" }, 1),
    listCatalog("module-offerings", 1, 1), inbox(1),
  ]);
  return { students: students.count, offerings: offerings.count, notices: notices.results.slice(0, 4) };
}

async function studentOverview() {
  const [items, modules] = await Promise.all([allStudentItems(), history(1, 4)]);
  const upcoming = items.filter((item) => item.state === "OPEN" || item.state === "SCHEDULED")
    .sort((a, b) => Date.parse(a.effective_ends_at) - Date.parse(b.effective_ends_at));
  return { open: items.filter((item) => item.state === "OPEN").length, modules, upcoming: upcoming.slice(0, 4) };
}

function Shortcut({ href, icon, title, detail }: { href: string; icon: IconName; title: string; detail?: string }) {
  const { palette } = useAppTheme();
  return <Link href={href as never} asChild>
    <Pressable accessibilityRole="link" style={{
      flexDirection: "row", alignItems: "center", gap: 12, paddingVertical: 10, minHeight: 54,
      borderTopWidth: 1, borderColor: palette.border,
    }}>
      <View style={{ width: 39, height: 39, borderRadius: 12, backgroundColor: palette.brandTint, alignItems: "center", justifyContent: "center" }}>
        <Icon name={icon} color={palette.action} />
      </View>
      <View style={{ flex: 1, gap: 4 }}>
        <Text style={{ fontWeight: "700" }}>{title}</Text>
        {detail && <Text style={{ fontSize: 13, color: palette.muted }}>{detail}</Text>}
      </View>
      <Icon name="chevron" color={palette.muted} />
    </Pressable>
  </Link>;
}

export function RoleHome({ role }: { role: "ADMIN" | "STUDENT" }) {
  const { palette } = useAppTheme();
  const { summary, unavailable, refresh } = useWorkspaceSummary();
  const [admin, setAdmin] = useState<Awaited<ReturnType<typeof adminOverview>>>();
  const [student, setStudent] = useState<Awaited<ReturnType<typeof studentOverview>>>();
  const [revision, setRevision] = useState(0);
  const [error, setError] = useState(false);
  const isAdmin = role === "ADMIN";
  const ready = isAdmin ? admin : student;
  useEffect(() => {
    let current = true;
    const request = isAdmin ? adminOverview().then((data) => { if (current) setAdmin(data); })
      : studentOverview().then((data) => { if (current) setStudent(data); });
    void request.catch(() => { if (current) setError(true); });
    return () => { current = false; };
  }, [isAdmin, revision]);

  return <View style={{ gap: 20 }}>
    <PageHeading title={isAdmin ? "Academic operations" : "Your academic overview"}
      subtitle={isAdmin ? "Your overview of setup, teaching assignments, and academic records." : "Check upcoming work, released progress, and official results."}>
      <Link href={isAdmin ? "/admin/academic" : "/student"} asChild>
        <Pressable accessibilityRole="link" style={{ flexDirection: "row", alignItems: "center", gap: 8, paddingHorizontal: 16,
          minHeight: 44, borderRadius: 11, backgroundColor: palette.action }}>
          <Icon name={isAdmin ? "upload" : "tasks"} color={palette.onAction} />
          <Text style={{ color: palette.onAction, fontWeight: "700" }}>{isAdmin ? "Academic setup" : "View tasks"}</Text>
        </Pressable>
      </Link>
    </PageHeading>
    {(error || unavailable) && <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
      <Text accessibilityRole="alert" style={{ flex: 1, color: palette.error }}>Some overview data could not be loaded.</Text>
      <Pressable accessibilityRole="button" onPress={() => { setError(false); setRevision((n) => n + 1); refresh(); }}
        style={{ minHeight: 44, justifyContent: "center" }}><Text style={{ color: palette.action }}>Retry</Text></Pressable>
    </View>}
    {!ready && !error && <Text accessibilityLiveRegion="polite">Loading overview…</Text>}
    <MetricCards entries={[
      isAdmin ? { label: "Active students", value: admin?.students, icon: "students" }
        : { label: "Open assessments", value: student?.open, icon: "tasks" },
      isAdmin ? { label: "Module offerings", value: admin?.offerings, icon: "teaching" }
        : { label: "Module records", value: student?.modules.count, icon: "teaching" },
      { label: "Pending actions", value: summary?.pending_actions, icon: "clock" },
      { label: "Unread notifications", value: summary?.unread_notifications, icon: "inbox" },
    ]} />
    <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 18, alignItems: "flex-start" }}>
      <View style={{ flexGrow: 2, flexBasis: 410, flexShrink: 1, minWidth: 0 }}>
        {isAdmin ? <Panel title="Quick access">
          <Shortcut href="/admin/calendar" title="Academic calendar" detail="Manage academic years and terms." icon="calendar" />
          <Shortcut href="/admin/modules" title="Modules" detail="Manage the module catalog and semesters." icon="teaching" />
          <Shortcut href="/admin/yearly-lecturers" title="Module assignments" detail="Assign lecturers for the current term." icon="teaching" />
          <Shortcut href="/admin/enrollment" title="Enrollment" detail="Review current term placements." icon="enrollment" />
          <Shortcut href="/admin/verification" title="Verification" detail="Review result sheets that need attention." icon="verification" />
        </Panel> : <Panel title="Upcoming deadlines">
          {student?.upcoming.map((item) => <Shortcut key={item.id} icon="clock" title={item.title}
            detail={date.format(new Date(item.effective_ends_at)) + " MMT"} href={"/student/tasks?item=" + item.id} />)}
          {student?.upcoming.length === 0 && <Text style={{ color: palette.muted }}>No upcoming assessments.</Text>}
          <Shortcut href="/student/results" title="Official results" detail="Open published academic results." icon="results" />
        </Panel>}
      </View>
      <View style={{ flexGrow: 1, flexBasis: 280, flexShrink: 1, minWidth: 0 }}>
        {isAdmin ? <Panel title="Recent notifications">
          {admin?.notices.map((notice) => <View key={notice.id} style={{ gap: 4 }}>
            <Text style={{ fontWeight: notice.read ? "500" : "700" }}>{notice.title}</Text>
            <Text style={{ fontSize: 12, color: palette.muted }}>{date.format(new Date(notice.created_at))} MMT</Text>
          </View>)}
          {admin?.notices.length === 0 && <Text style={{ color: palette.muted }}>No notifications yet.</Text>}
          <Shortcut href="/admin/inbox" title="Inbox" icon="inbox" />
        </Panel> : <Panel title="Module progress">
          {student?.modules.results.map(({ module_offering_id, offering_label, period_label, progress }) =>
            <View key={module_offering_id} style={{ gap: 6 }}>
              <Text style={{ fontWeight: "700" }}>{offering_label}</Text>
              <Text style={{ color: palette.muted, fontSize: 12 }}>{period_label} · {progress.earned_progress === null ? "—" : Number(progress.earned_progress) + "%"}</Text>
              {progress.earned_progress !== null && <PercentageBar label={offering_label} value={progress.earned_progress} />}
            </View>)}
          {student?.modules.count === 0 && <Text>No module records yet.</Text>}
          <Shortcut href="/student" title="Progress" detail="Review released marks and feedback." icon="progress" />
        </Panel>}
      </View>
    </View>
  </View>;
}
