import { Link, Redirect, usePathname } from "expo-router";
import { useWindowDimensions, Image, Modal, Pressable, ScrollView, Text, View } from "react-native";
import { useState, type PropsWithChildren } from "react";
import {
  ArrowLeftRight, Bell, BookOpen, CalendarDays, ChartColumn, CircleUser, ClipboardCheck, ClipboardList,
  FileCheck, FileSpreadsheet, GraduationCap, History, LayoutDashboard, ListTodo, LogOut,
  Menu, MoreHorizontal, Upload, Users, type LucideIcon,
} from "lucide-react-native";

import { useCurrentAuth } from "./auth";
import type { Role } from "./types";
import { useAppTheme } from "@/shared/theme/theme-provider";

type NavItem = { label: string; short: string; href: string; icon: LucideIcon };
const roleLabel: Record<Role, string> = {
  administrator: "Administrator", student_affairs: "Student Affairs", lecturer: "Lecturer", student: "Student",
};
export const HOME: Record<Role, string> = {
  administrator: "/admin", student_affairs: "/student-affairs", lecturer: "/lecturer", student: "/student",
};
const item = (base: string, slug: string, label: string, short: string, icon: LucideIcon): NavItem =>
  ({ label, short, href: slug ? `${base}/${slug}` : base, icon });
const navigation: Record<Role, NavItem[]> = {
  administrator: [
    item("/admin", "", "Overview", "Home", LayoutDashboard),
    item("/admin", "students", "Students", "Students", GraduationCap),
    item("/admin", "lecturers", "Lecturers", "Lecturers", Users),
    item("/admin", "academic", "Academic setup", "Academic", CalendarDays),
    item("/admin", "modules", "Modules", "Modules", BookOpen),
    item("/admin", "placements", "Term placements", "Placement", ArrowLeftRight),
    item("/admin", "teaching", "Teaching", "Teaching", BookOpen),
    item("/admin", "imports", "Term imports", "Import", Upload),
    item("/admin", "assessments", "Assessment plans", "Assess", ClipboardList),
    item("/admin", "submissions", "Submissions", "Work", ListTodo),
    item("/admin", "results", "Official results", "Results", FileCheck),
    item("/admin", "analytics", "Performance", "Progress", ChartColumn),
    item("/admin", "inbox", "Notifications", "Inbox", Bell),
    item("/admin", "accounts", "Accounts", "Accounts", Users),
    item("/admin", "audit", "Audit trail", "Audit", History),
    item("/admin", "profile", "My account", "Account", CircleUser),
  ],
  student_affairs: [
    item("/student-affairs", "", "Overview", "Home", LayoutDashboard),
    item("/student-affairs", "placements", "Term placements", "Placement", ArrowLeftRight),
    item("/student-affairs", "results", "Result review", "Results", FileCheck),
    item("/student-affairs", "imports", "Term imports", "Import", Upload),
    item("/student-affairs", "academic", "Academic setup", "Academic", CalendarDays),
    item("/student-affairs", "teaching", "Teaching", "Teaching", BookOpen),
    item("/student-affairs", "assessments", "Assessments", "Assess", ClipboardList),
    item("/student-affairs", "submissions", "Submissions", "Work", ListTodo),
    item("/student-affairs", "analytics", "Performance", "Progress", ChartColumn),
    item("/student-affairs", "inbox", "Notifications", "Inbox", Bell),
    item("/student-affairs", "audit", "Audit trail", "Audit", History),
    item("/student-affairs", "profile", "My account", "Account", CircleUser),
  ],
  lecturer: [
    item("/lecturer", "", "Overview", "Home", LayoutDashboard),
    item("/lecturer", "assessments", "Assessments", "Assess", ClipboardList),
    item("/lecturer", "markbook", "Markbook", "Marks", FileSpreadsheet),
    item("/lecturer", "submissions", "Submissions", "Work", ListTodo),
    item("/lecturer", "teaching", "My teaching", "Teaching", BookOpen),
    item("/lecturer", "results", "Submit results", "Results", FileCheck),
    item("/lecturer", "analytics", "Class progress", "Progress", ChartColumn),
    item("/lecturer", "inbox", "Notifications", "Inbox", Bell),
    item("/lecturer", "profile", "My account", "Account", CircleUser),
  ],
  student: [
    item("/student", "", "My progress", "Home", LayoutDashboard),
    item("/student", "tasks", "Assessment tasks", "Tasks", ClipboardList),
    item("/student", "marks", "Marks and feedback", "Marks", ClipboardCheck),
    item("/student", "results", "Official results", "Results", FileCheck),
    item("/student", "inbox", "Notifications", "Inbox", Bell),
    item("/student", "history", "Academic history", "History", History),
    item("/student", "targets", "My targets", "Targets", ChartColumn),
    item("/student", "profile", "My account", "Account", CircleUser),
  ],
};

const NAVY = "#0C2B47";
const GOLD = "#EAB308";

function Waiting() {
  const { palette } = useAppTheme();
  return <View style={{ flex: 1, alignItems: "center", justifyContent: "center", backgroundColor: palette.background }}><Text style={{ color: palette.text }}>Loading your session…</Text></View>;
}

export function RoleLayout({ role, children }: PropsWithChildren<{ role: Role }>) {
  const auth = useCurrentAuth();
  if (auth.loading) return <Waiting />;
  if (!auth.user) return <Redirect href="/sign-in" />;
  if (auth.user.password_change_required) return <Redirect href={"/change-password" as never} />;
  if (auth.user.role !== role) return <Redirect href={HOME[auth.user.role] as never} />;
  return <WorkspaceShell role={role}>{children}</WorkspaceShell>;
}

function WorkspaceShell({ role, children }: PropsWithChildren<{ role: Role }>) {
  const auth = useCurrentAuth();
  const { palette } = useAppTheme();
  const { width } = useWindowDimensions();
  const pathname = usePathname();
  const [menuOpen, setMenuOpen] = useState(false);
  const desktop = width >= 1024;
  const tablet = width >= 700 && !desktop;
  const items = navigation[role];
  const active = items.find((entry) => entry.href === pathname) ?? items[0]!;
  function nav(compact: boolean) {
    return <View style={{ flex: 1, backgroundColor: NAVY, padding: compact ? 8 : 16, gap: 14 }}>
      <View style={{ flexDirection: "row", alignItems: "center", justifyContent: compact ? "center" : "flex-start", gap: 11, paddingBottom: 15, borderBottomWidth: 1, borderColor: "#ffffff26" }}>
        <View style={{ width: 42, height: 42, borderRadius: 11, backgroundColor: "white", overflow: "hidden", borderWidth: 2, borderColor: GOLD }}>
          <Image source={require("../../../assets/logo.png")} style={{ width: 42, height: 42 }} resizeMode="cover" />
        </View>
        {!compact && <View style={{ flex: 1 }}><Text style={{ color: "white", fontWeight: "800", fontSize: 15 }}>Assess Matrix</Text><Text style={{ color: "#c0d0e1", fontSize: 11 }}>Academic workspace</Text></View>}
      </View>
      {!compact && <View style={{ borderWidth: 1, borderColor: "#ffffff2b", backgroundColor: "#ffffff0d", padding: 12, borderRadius: 10 }}>
        <Text numberOfLines={1} style={{ color: "white", fontWeight: "700" }}>{auth.user?.display_name}</Text>
        <Text style={{ color: "#c0d0e1", fontSize: 12 }}>{roleLabel[role]}</Text>
      </View>}
      <ScrollView contentContainerStyle={{ gap: 4 }} showsVerticalScrollIndicator={false}>
        {items.map((entry) => {
          const selected = active.href === entry.href;
          const Icon = entry.icon;
          return <Link key={entry.href} href={entry.href as never} asChild>
            <Pressable onPress={() => setMenuOpen(false)} accessibilityRole="link" accessibilityLabel={entry.label} accessibilityState={{ selected }}
              style={{ minHeight: compact ? 57 : 44, paddingVertical: 8, borderRadius: 9, borderLeftWidth: 3, borderLeftColor: selected ? GOLD : "transparent", backgroundColor: selected ? "#17466e" : "transparent", paddingHorizontal: compact ? 2 : 10, flexDirection: compact ? "column" : "row", justifyContent: compact ? "center" : "flex-start", alignItems: "center", gap: compact ? 4 : 11 }}>
              <Icon size={19} strokeWidth={selected ? 2.4 : 1.8} color={selected ? GOLD : "#c0d0e1"} />
              <Text numberOfLines={1} style={{ color: "#f3f7fb", fontSize: compact ? 10 : 13, fontWeight: selected ? "700" : "500" }}>{compact ? entry.short : entry.label}</Text>
            </Pressable>
          </Link>;
        })}
      </ScrollView>
      <Pressable onPress={() => void auth.logout()} accessibilityRole="button" accessibilityLabel="Sign out" style={{ minHeight: 44, flexDirection: compact ? "column" : "row", gap: 8, alignItems: "center", justifyContent: compact ? "center" : "flex-start", paddingHorizontal: compact ? 0 : 10 }}>
        <LogOut size={19} color="white" /><Text style={{ color: "white", fontWeight: "600", fontSize: compact ? 10 : 13 }}>Sign out</Text>
      </Pressable>
    </View>;
  }
  return <View style={{ flex: 1, flexDirection: "row", backgroundColor: palette.background }}>
    {(desktop || tablet) && <View style={{ width: desktop ? 246 : 80 }}>{nav(tablet)}</View>}
    <Modal transparent visible={menuOpen} animationType="fade" onRequestClose={() => setMenuOpen(false)}>
      <View style={{ flex: 1, flexDirection: "row", backgroundColor: "#091c2d88" }}><View style={{ width: Math.min(285, width - 36), paddingTop: 20, backgroundColor: NAVY }}>{nav(false)}</View><Pressable accessibilityRole="button" accessibilityLabel="Close navigation" style={{ flex: 1 }} onPress={() => setMenuOpen(false)} /></View>
    </Modal>
    <View style={{ flex: 1, minWidth: 0 }}>
      <View style={{ minHeight: 66, backgroundColor: palette.surface, borderBottomWidth: 1, borderColor: palette.border, paddingHorizontal: desktop ? 28 : 12, flexDirection: "row", alignItems: "center", gap: 11 }}>
        {!desktop && <Pressable accessibilityRole="button" accessibilityLabel="Open navigation" onPress={() => setMenuOpen(true)} style={{ width: 44, height: 44, alignItems: "center", justifyContent: "center" }}><Menu size={24} color={palette.text} /></Pressable>}
        <View style={{ flex: 1, minWidth: 0 }}><Text style={{ fontSize: 12, color: palette.muted }}>{roleLabel[role]}</Text><Text numberOfLines={1} style={{ fontSize: 17, fontWeight: "700", color: palette.text }}>{active.label}</Text></View>
        <Link href={`${HOME[role]}/inbox` as never} asChild><Pressable accessibilityRole="link" accessibilityLabel="Notifications" style={{ minWidth: 44, minHeight: 44, justifyContent: "center", alignItems: "center" }}><Bell size={22} color={palette.text} /></Pressable></Link>
        {(desktop || tablet) && <View style={{ alignItems: "flex-end", maxWidth: 180 }}><Text numberOfLines={1} style={{ fontWeight: "700", color: palette.text }}>{auth.user?.display_name}</Text></View>}
      </View>
      <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ flexGrow: 1, alignItems: "center", padding: desktop ? 28 : 14, paddingBottom: desktop || tablet ? 36 : 94 }}>
        <View style={{ width: "100%", maxWidth: 1320, gap: 16 }}>{children}</View>
      </ScrollView>
      {!desktop && !tablet && <View style={{ position: "absolute", bottom: 0, left: 0, right: 0, flexDirection: "row", backgroundColor: palette.surface, borderTopWidth: 1, borderColor: palette.border, padding: 5 }}>
        {items.slice(0, 4).map((entry) => { const Icon = entry.icon; const selected = active.href === entry.href; return <Link key={entry.href} href={entry.href as never} asChild>
          <Pressable accessibilityRole="link" accessibilityLabel={entry.label} accessibilityState={{ selected }} style={{ flex: 1, alignItems: "center", justifyContent: "center", minHeight: 57, gap: 4, borderRadius: 9, backgroundColor: selected ? palette.brandTint : "transparent" }}>
            <Icon size={20} color={selected ? palette.action : palette.muted} strokeWidth={selected ? 2.5 : 1.8} />
            <Text numberOfLines={1} style={{ color: selected ? palette.action : palette.muted, fontSize: 11, fontWeight: "600" }}>{entry.short}</Text>
          </Pressable></Link>; })}
        <Pressable accessibilityRole="button" accessibilityLabel="More navigation" onPress={() => setMenuOpen(true)} style={{ flex: 1, minHeight: 57, alignItems: "center", justifyContent: "center", gap: 4 }}><MoreHorizontal size={22} color={palette.muted} /><Text style={{ color: palette.muted, fontSize: 11, fontWeight: "600" }}>More</Text></Pressable>
      </View>}
    </View>
  </View>;
}
