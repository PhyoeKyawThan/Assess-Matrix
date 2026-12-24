import { Link, Redirect, usePathname } from "expo-router";
import { useWindowDimensions, Image, Modal, Pressable, ScrollView, Text, View } from "react-native";
import { useState, type PropsWithChildren } from "react";

import { useCurrentAuth } from "./auth";
import type { Role } from "./types";
import { useAppTheme } from "@/shared/theme/theme-provider";

type NavItem = { label: string; href: string; icon: string };
const roleLabel: Record<Role, string> = {
  administrator: "Administrator", student_affairs: "Student Affairs", lecturer: "Lecturer", student: "Student",
};
export const HOME: Record<Role, string> = {
  administrator: "/admin", student_affairs: "/student-affairs", lecturer: "/lecturer", student: "/student",
};
const navigation: Record<Role, NavItem[]> = {
  administrator: [
    { label: "Overview", href: "/admin", icon: "⌂" }, { label: "Accounts", href: "/admin/accounts", icon: "♙" },
    { label: "Academic setup", href: "/admin/academic", icon: "▦" }, { label: "Modules", href: "/admin/modules", icon: "◫" },
    { label: "Term placements", href: "/admin/placements", icon: "⇄" },
    { label: "Teaching", href: "/admin/teaching", icon: "▤" }, { label: "Term import", href: "/admin/imports", icon: "⇧" },
    { label: "Audit trail", href: "/admin/audit", icon: "◷" }, { label: "My account", href: "/admin/profile", icon: "◎" },
  ],
  student_affairs: [
    { label: "Overview", href: "/student-affairs", icon: "⌂" }, { label: "Academic setup", href: "/student-affairs/academic", icon: "▦" },
    { label: "Term placements", href: "/student-affairs/placements", icon: "⇄" }, { label: "Teaching", href: "/student-affairs/teaching", icon: "▤" },
    { label: "Term import", href: "/student-affairs/imports", icon: "⇧" }, { label: "Audit trail", href: "/student-affairs/audit", icon: "◷" },
    { label: "My account", href: "/student-affairs/profile", icon: "◎" },
  ],
  lecturer: [
    { label: "Overview", href: "/lecturer", icon: "⌂" }, { label: "My teaching", href: "/lecturer/teaching", icon: "▤" },
    { label: "My account", href: "/lecturer/profile", icon: "◎" },
  ],
  student: [
    { label: "My account", href: "/student", icon: "◎" },
  ],
};

function Waiting() {
  const { palette } = useAppTheme();
  return <View style={{ flex: 1, alignItems: "center", justifyContent: "center", backgroundColor: palette.background }}><Text>Loading your session…</Text></View>;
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
  const desktop = width >= 980;
  const items = navigation[role];
  const active = items.find((item) => item.href === pathname) ?? items[0]!;
  const nav = <View style={{ flex: 1, backgroundColor: palette.brand, padding: 16, gap: 18 }}>
    <View style={{ flexDirection: "row", alignItems: "center", gap: 11, paddingHorizontal: 5, paddingBottom: 16, borderBottomWidth: 1, borderColor: "#ffffff26" }}>
      <View style={{ width: 42, height: 42, borderRadius: 11, backgroundColor: "white", overflow: "hidden", borderWidth: 2, borderColor: "#eab308" }}>
        <Image source={require("../../../assets/logo.png")} style={{ width: 42, height: 42 }} resizeMode="cover" />
      </View>
      <View style={{ flex: 1 }}><Text style={{ color: "white", fontWeight: "800", fontSize: 15 }}>Assess-Matrix</Text><Text style={{ color: "#a8bfd4", fontSize: 11 }}>Academic workspace</Text></View>
    </View>
    <View style={{ borderWidth: 1, borderColor: "#ffffff2b", backgroundColor: "#ffffff0d", padding: 12, borderRadius: 10 }}>
      <Text numberOfLines={1} style={{ color: "white", fontWeight: "700" }}>{auth.user?.display_name}</Text>
      <Text style={{ color: "#a8bfd4", fontSize: 12 }}>{roleLabel[role]}</Text>
    </View>
    <ScrollView contentContainerStyle={{ gap: 4 }}>
      {items.map((item) => {
        const selected = active.href === item.href;
        return <Link key={item.href} href={item.href as never} asChild>
          <Pressable onPress={() => setMenuOpen(false)} accessibilityRole="link" accessibilityState={{ selected }}
            style={{ minHeight: 44, borderRadius: 9, borderLeftWidth: 3, borderLeftColor: selected ? "#eab308" : "transparent", backgroundColor: selected ? "#17466e" : "transparent", paddingHorizontal: 10, flexDirection: "row", alignItems: "center", gap: 11 }}>
            <Text style={{ width: 20, color: selected ? "#eab308" : "#a9c0d6", fontSize: 16, textAlign: "center" }}>{item.icon}</Text>
            <Text style={{ color: "#f3f7fb", fontSize: 13, fontWeight: selected ? "700" : "500" }}>{item.label}</Text>
          </Pressable>
        </Link>;
      })}
    </ScrollView>
    <Pressable onPress={() => void auth.logout()} accessibilityRole="button" style={{ minHeight: 44, justifyContent: "center", paddingHorizontal: 10 }}>
      <Text style={{ color: "white", fontWeight: "600" }}>↪  Sign out</Text>
    </Pressable>
  </View>;

  return <View style={{ flex: 1, flexDirection: "row", backgroundColor: palette.background }}>
    {desktop ? <View style={{ width: 250 }}>{nav}</View> : <Modal transparent visible={menuOpen} animationType="fade" onRequestClose={() => setMenuOpen(false)}>
      <View style={{ flex: 1, flexDirection: "row", backgroundColor: "#091c2d88" }}><View style={{ width: 260, paddingTop: 24 }}>{nav}</View><Pressable style={{ flex: 1 }} onPress={() => setMenuOpen(false)} /></View>
    </Modal>}
    <View style={{ flex: 1, minWidth: 0 }}>
      <View style={{ minHeight: 66, backgroundColor: palette.surface, borderBottomWidth: 1, borderColor: palette.border, paddingHorizontal: desktop ? 28 : 12, flexDirection: "row", alignItems: "center", gap: 11 }}>
        {!desktop && <Pressable accessibilityRole="button" accessibilityLabel="Open navigation" onPress={() => setMenuOpen(true)} style={{ width: 42, height: 42, justifyContent: "center" }}><Text style={{ fontSize: 24, color: palette.text }}>☰</Text></Pressable>}
        <View style={{ flex: 1 }}><Text style={{ fontSize: 12, color: palette.muted }}>{roleLabel[role]}</Text><Text numberOfLines={1} style={{ fontSize: 16, fontWeight: "700", color: palette.text }}>{active.label}</Text></View>
        <View style={{ alignItems: "flex-end", maxWidth: desktop ? 240 : 120 }}><Text numberOfLines={1} style={{ fontWeight: "700", color: palette.text }}>{auth.user?.display_name}</Text><Text numberOfLines={1} style={{ color: palette.muted, fontSize: 11 }}>{auth.user?.email}</Text></View>
      </View>
      <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ flexGrow: 1, padding: desktop ? 28 : 16, paddingBottom: desktop ? 36 : 92, gap: 16 }}>
        {children}
      </ScrollView>
      {!desktop && items.length > 1 && <View style={{ position: "absolute", bottom: 0, left: 0, right: 0, flexDirection: "row", backgroundColor: palette.surface, borderTopWidth: 1, borderColor: palette.border, padding: 5 }}>
        {items.slice(0, 5).map((item) => <Link key={item.href} href={item.href as never} asChild><Pressable style={{ flex: 1, alignItems: "center", justifyContent: "center", minHeight: 54, gap: 2, borderRadius: 9, backgroundColor: active.href === item.href ? palette.brandTint : "transparent" }}><Text style={{ color: active.href === item.href ? palette.action : palette.muted }}>{item.icon}</Text><Text numberOfLines={1} style={{ color: active.href === item.href ? palette.action : palette.muted, fontSize: 10, fontWeight: "600" }}>{item.label}</Text></Pressable></Link>)}
      </View>}
    </View>
  </View>;
}
