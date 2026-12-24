import { Link } from "expo-router";
import { useEffect, useRef, useState, type ComponentRef, type PropsWithChildren } from "react";
import { Modal, Pressable, ScrollView, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

import type { Role } from "@/features/auth/domain/types";
import { Icon } from "@/shared/components/icon";
import { useI18n } from "@/shared/i18n/i18n-provider";
import { LanguageToggle } from "@/shared/i18n/language-toggle";
import { Text } from "@/shared/i18n/localized-text";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { ThemeToggle } from "@/shared/theme/theme-toggle";
import { useResponsive } from "@/shared/theme/use-responsive";

import { compactLabel } from "../domain/navigation";
import { useWorkspace, WorkspaceContext } from "./use-workspace";

export function AppShell({ role, children }: PropsWithChildren<{ role: Role }>) {
  const { isDesktop } = useResponsive();
  const { t } = useI18n();
  const { palette } = useAppTheme();
  const [open, setOpen] = useState(false);
  const workspace = useWorkspace(role);
  const { name, nav, active, unread, roleLabel, pathname } = workspace;
  const scroll = useRef<ComponentRef<typeof ScrollView>>(null);
  useEffect(() => { scroll.current?.scrollTo({ y: 0, animated: false }); }, [pathname]);

  const navigation = <View style={{ width: 258, backgroundColor: "#174b44", padding: 14, gap: 12 }}>
    <View style={{ flexDirection: "row", alignItems: "center", gap: 10, paddingVertical: 8 }}>
      <View style={{ backgroundColor: "#d8ef91", width: 40, height: 40, borderRadius: 14, alignItems: "center", justifyContent: "center" }}>
        <Text style={{ color: "#1c2c2a", fontWeight: "800", fontSize: 18 }}>A</Text>
      </View>
      <View style={{ flex: 1 }}>
        <Text style={{ color: "white", fontWeight: "700" }}>Assess-Matrix</Text>
        <Text style={{ color: "#c2d8d0", fontSize: 11 }}>Academic workspace</Text>
      </View>
      {!isDesktop && <Pressable accessibilityLabel={t("Close menu")} accessibilityRole="button" hitSlop={12} onPress={() => setOpen(false)}>
        <Icon name="close" size={24} color="white" />
      </Pressable>}
    </View>
    <View style={{ backgroundColor: "#22564d", borderRadius: 11, padding: 12, borderWidth: 1, borderColor: "#46756b" }}>
      <Text style={{ color: "white", fontWeight: "700" }} numberOfLines={1}>{name}</Text>
      <Text style={{ color: "#c2d8d0", fontSize: 12 }}>{roleLabel}</Text>
    </View>
    <ScrollView style={{ flex: 1 }} contentContainerStyle={{ gap: 4 }}>
      {nav.map((item) => {
        const selected = pathname === item.href;
        return <Link href={item.href as never} asChild key={item.href}>
          <Pressable accessibilityRole="link" accessibilityState={{ selected }} onPress={() => setOpen(false)}
            style={{ minHeight: 44, borderRadius: 11, flexDirection: "row", gap: 10, alignItems: "center",
              paddingHorizontal: 10, backgroundColor: selected ? "#2a665c" : "transparent",
              borderLeftWidth: 3, borderLeftColor: selected ? "#d8ef91" : "transparent" }}>
            <Icon name={item.icon} color={selected ? "#d8ef91" : "#b2d4c8"} />
            <Text style={{ flex: 1, fontSize: 13, color: "white", fontWeight: "600" }}>{item.label}</Text>
          </Pressable>
        </Link>;
      })}
    </ScrollView>
    <Pressable accessibilityRole="button" onPress={() => { setOpen(false); workspace.logout(); }}
      style={{ flexDirection: "row", gap: 10, alignItems: "center", minHeight: 44, paddingHorizontal: 12 }}>
      <Icon name="signOut" color="white" /><Text style={{ color: "white" }}>Sign out</Text>
    </Pressable>
  </View>;

  return <WorkspaceContext.Provider value={workspace.counts}>
    <SafeAreaView style={{ flex: 1, flexDirection: "row", backgroundColor: palette.surface }}>
      {isDesktop ? navigation : <Modal transparent visible={open} onRequestClose={() => setOpen(false)} animationType="fade">
        <SafeAreaView style={{ flex: 1, flexDirection: "row", backgroundColor: "#10231f80" }}>
          {navigation}
          <Pressable style={{ flex: 1 }} accessibilityLabel={t("Close menu")} onPress={() => setOpen(false)} />
        </SafeAreaView>
      </Modal>}
      <View style={{ flex: 1, minWidth: 0 }}>
        <View style={{ flexDirection: "row", alignItems: "center", gap: 6, minHeight: 62, paddingHorizontal: 10,
          borderBottomColor: palette.border, borderBottomWidth: 1 }}>
          {!isDesktop && <Pressable onPress={() => setOpen(true)} accessibilityRole="button" accessibilityLabel={t("Menu")}
            style={{ width: 44, minHeight: 44, alignItems: "center", justifyContent: "center" }}>
            <Icon name="menu" size={22} color={palette.text} />
          </Pressable>}
          <Text style={{ flex: 1, fontWeight: "700" }} numberOfLines={2}>{active.label}</Text>
          <ThemeToggle /><LanguageToggle />
          <Link href={workspace.inbox.href as never} asChild>
            <Pressable accessibilityRole="link" accessibilityLabel={t("Inbox") + (unread ? " (" + unread + ")" : "")}
              style={{ width: 44, height: 44, alignItems: "center", justifyContent: "center", borderRadius: 11, borderWidth: 1, borderColor: palette.border }}>
              <Icon name="inbox" color={palette.action} size={20} />
              {unread > 0 && <View style={{ position: "absolute", right: 6, top: 6, borderRadius: 4, width: 7, height: 7, backgroundColor: palette.error }} />}
            </Pressable>
          </Link>
        </View>
        <ScrollView ref={scroll} keyboardShouldPersistTaps="handled" style={{ backgroundColor: palette.background }}
          contentContainerStyle={{ flexGrow: 1, padding: isDesktop ? 30 : 16, gap: 10 }}>
          <Text style={{ color: palette.action, letterSpacing: 1, textTransform: "uppercase", fontWeight: "700", fontSize: 11 }}>{roleLabel}</Text>
          {workspace.logoutError && <Text accessibilityRole="alert" style={{ color: palette.error }}>Could not sign out. Try again.</Text>}
          {children}
        </ScrollView>
        {!isDesktop && <View style={{ flexDirection: "row", padding: 6, borderTopColor: palette.border, borderTopWidth: 1 }}>
          {nav.slice(0, 5).map((item) => {
            const selected = pathname === item.href;
            const color = selected ? palette.action : palette.muted;
            return <Link key={item.href} href={item.href as never} asChild>
              <Pressable accessibilityRole="link" accessibilityState={{ selected }} accessibilityLabel={t(item.label)}
                style={{ flex: 1, alignItems: "center", justifyContent: "center", gap: 3, padding: 5, minHeight: 54,
                  backgroundColor: selected ? palette.brandTint : "transparent", borderRadius: 11 }}>
                <Icon name={item.icon} color={color} size={20} />
                <Text numberOfLines={1} style={{ fontSize: 11, color, fontWeight: "600" }}>{compactLabel(item)}</Text>
              </Pressable>
            </Link>;
          })}
        </View>}
      </View>
    </SafeAreaView>
  </WorkspaceContext.Provider>;
}
