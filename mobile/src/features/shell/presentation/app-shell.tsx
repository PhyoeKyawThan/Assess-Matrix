import { useState, type PropsWithChildren } from "react";
import { Platform, Pressable, ScrollView, StyleSheet, Text, useColorScheme, View } from "react-native";
import { Link, usePathname } from "expo-router";

import { useAuth } from "@/features/auth/application/auth-context";
import type { Role } from "@/features/auth/domain/types";
import { color, darkColor, spacing, touchTarget, type Palette } from "@/shared/theme/tokens";
import { useResponsive } from "@/shared/theme/use-responsive";

import { NAV_BY_ROLE } from "../domain/navigation";

const ROLE_LABEL: Record<Role, string> = {
  ADMIN: "Administrator",
  LECTURER: "Lecturer",
  STUDENT_AFFAIRS: "Student Affairs",
  STUDENT: "Student",
};

const INBOX_ROUTE: Record<Role, "/admin/inbox" | "/lecturer/inbox" | "/student-affairs/inbox" | "/student/inbox"> = {
  ADMIN: "/admin/inbox",
  LECTURER: "/lecturer/inbox",
  STUDENT_AFFAIRS: "/student-affairs/inbox",
  STUDENT: "/student/inbox",
};

export function AppShell({
  role,
  children,
}: PropsWithChildren<{ role: Role }>) {
  const { isDesktop, isMobile } = useResponsive();
  const pathname = usePathname();
  const auth = useAuth();
  const styles = useColorScheme() === "dark" ? darkStyles : lightStyles;
  const [logoutError, setLogoutError] = useState(false);
  const items = NAV_BY_ROLE[role].filter((item) => !item.webOnly || Platform.OS === "web");
  const headerItem = isMobile ? items.find((item) => item.mobileHeader) : undefined;

  const navigation = (
    <View style={isMobile ? styles.navigation : [styles.sidebar, !isDesktop && styles.rail]}>
      {isDesktop ? (
        <View style={styles.brand}>
          <View style={styles.brandMark} />
          <View>
            <Text style={styles.brandTitle}>Assess-Matrix</Text>
            <Text style={styles.brandMeta}>{ROLE_LABEL[role]}</Text>
          </View>
        </View>
      ) : null}
      <View style={isMobile ? styles.mobileNavItems : styles.desktopNavItems}>
        {items.filter((item) => !isMobile || !item.mobileHeader).map((item) => {
          const selected =
            pathname === item.href ||
            (item.href.split("/").length > 2 && pathname.startsWith(item.href));
          return (
            <Link href={item.href as never} asChild key={item.href}>
              <Pressable
                accessibilityRole="link"
                accessibilityState={{ selected }}
                style={StyleSheet.flatten([
                  styles.navItem,
                  isMobile && styles.mobileNavItem,
                  selected && styles.navItemSelected,
                ])}
              >
                <Text style={[styles.navText, selected && styles.navTextSelected]}>
                  {item.label}
                </Text>
              </Pressable>
            </Link>
          );
        })}
      </View>
    </View>
  );

  return (
    <View style={[styles.root, isMobile && { flexDirection: "column" }]}>
      {!isMobile ? navigation : null}
      <View style={{ flex: 1, minWidth: 0 }}>
        <View style={styles.header}>
          <Text style={styles.brandTitle}>{ROLE_LABEL[role]}</Text>
          <View style={{ flexDirection: "row", alignItems: "center", gap: spacing.sm }}>
          {headerItem && <Link href={headerItem.href as never} asChild>
            <Pressable accessibilityRole="link" accessibilityState={{ selected: pathname === headerItem.href }}
              style={styles.signOut}>
              <Text style={styles.signOutText}>{headerItem.label}</Text>
            </Pressable>
          </Link>}
          <Link href={INBOX_ROUTE[role] as never} asChild>
            <Pressable accessibilityRole="link" style={styles.signOut}>
              <Text style={styles.signOutText}>Inbox</Text>
            </Pressable>
          </Link>
          <Pressable
            accessibilityRole="button"
            onPress={() => { void auth.logout().catch(() => setLogoutError(true)); }}
            style={styles.signOut}
          >
            <Text style={styles.signOutText}>Sign out</Text>
          </Pressable>
          </View>
        </View>
        {logoutError && (
          <Text accessibilityRole="alert" style={styles.error}>Could not sign out. Try again.</Text>
        )}
        <ScrollView contentContainerStyle={styles.content}>{children}</ScrollView>
      </View>
      {isMobile ? navigation : null}
    </View>
  );
}

const createStyles = (color: Palette) => StyleSheet.create({
  root: { backgroundColor: color.background, flex: 1, flexDirection: "row" },
  content: { flexGrow: 1, maxWidth: 1200, padding: spacing.xl, width: "100%" },
  navigation: {
    backgroundColor: color.surface,
    borderColor: color.border,
    borderTopWidth: 1,
  },
  sidebar: {
    backgroundColor: color.surface,
    borderColor: color.border,
    borderRightWidth: 1,
    borderTopWidth: 0,
    minWidth: 240,
    position: "relative",
    width: 240,
  },
  rail: { minWidth: 104, width: 104 },
  header: {
    alignItems: "center",
    backgroundColor: color.surface,
    flexDirection: "row",
    justifyContent: "space-between",
    paddingHorizontal: spacing.lg,
  },
  brand: { alignItems: "center", flexDirection: "row", gap: spacing.md, padding: spacing.xl },
  brandMark: { backgroundColor: color.brand, borderRadius: 10, height: 40, width: 40 },
  brandTitle: { color: color.text, fontSize: 18, fontWeight: "700" },
  brandMeta: { color: color.muted, fontSize: 12 },
  desktopNavItems: { gap: spacing.xs, paddingHorizontal: spacing.md },
  mobileNavItems: { flexDirection: "row", flexWrap: "wrap", justifyContent: "space-around" },
  mobileNavItem: { flexGrow: 1, maxWidth: "100%", paddingHorizontal: spacing.xs },
  navItem: {
    alignItems: "center",
    borderRadius: 8,
    justifyContent: "center",
    minHeight: touchTarget,
    paddingHorizontal: spacing.sm,
  },
  navItemSelected: { backgroundColor: color.brandTint },
  navText: { color: color.muted, fontSize: 13, fontWeight: "600" },
  navTextSelected: { color: color.onBrand },
  signOut: { minHeight: touchTarget, justifyContent: "center" },
  signOutText: { color: color.action, fontWeight: "700" },
  error: { color: color.error, padding: spacing.lg },
});
const lightStyles = createStyles(color);
const darkStyles = createStyles(darkColor);
