import { Pressable, View } from "react-native";
import { useState } from "react";

import { StudentHistoryScreen } from "@/features/student-history/presentation/student-history";
import { CatalogScreen } from "@/features/academics/presentation/catalog-screen";
import { Icon } from "@/shared/components/icon";
import { Text } from "@/shared/i18n/localized-text";
import { useI18n } from "@/shared/i18n/i18n-provider";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { spacing } from "@/shared/theme/tokens";

import { UsersScreen } from "./users-screen";

export function StudentsWorkspaceScreen() {
  const { palette } = useAppTheme();
  const { t } = useI18n();
  const [view, setView] = useState<"profiles" | "enrollment" | "history">("profiles");
  return <View style={{ flex: 1, gap: spacing.md, backgroundColor: palette.background }}>
    <View style={{ flexDirection: "row", gap: spacing.sm }}>
      <Pressable accessibilityRole="tab" accessibilityState={{ selected: view === "profiles" }}
        onPress={() => setView("profiles")} style={{ minHeight: 42, flexDirection: "row", alignItems: "center", gap: spacing.xs,
          paddingHorizontal: spacing.md, borderWidth: 1, borderColor: palette.border, borderRadius: 10,
          backgroundColor: view === "profiles" ? palette.brand : palette.surface }}>
        <Icon name="users" color={view === "profiles" ? palette.onBrand : palette.action} />
        <Text style={{ color: view === "profiles" ? palette.onBrand : palette.text, fontWeight: "700" }}>{t("Student profiles")}</Text>
      </Pressable>
      <Pressable accessibilityRole="tab" accessibilityState={{ selected: view === "enrollment" }}
        onPress={() => setView("enrollment")} style={{ minHeight: 42, flexDirection: "row", alignItems: "center", gap: spacing.xs,
          paddingHorizontal: spacing.md, borderWidth: 1, borderColor: palette.border, borderRadius: 10,
          backgroundColor: view === "enrollment" ? palette.brand : palette.surface }}>
        <Icon name="enrollment" color={view === "enrollment" ? palette.onBrand : palette.action} />
        <Text style={{ color: view === "enrollment" ? palette.onBrand : palette.text, fontWeight: "700" }}>{t("Enrollment")}</Text>
      </Pressable>
      <Pressable accessibilityRole="tab" accessibilityState={{ selected: view === "history" }}
        onPress={() => setView("history")} style={{ minHeight: 42, flexDirection: "row", alignItems: "center", gap: spacing.xs,
          paddingHorizontal: spacing.md, borderWidth: 1, borderColor: palette.border, borderRadius: 10,
          backgroundColor: view === "history" ? palette.brand : palette.surface }}>
        <Icon name="history" color={view === "history" ? palette.onBrand : palette.action} />
        <Text style={{ color: view === "history" ? palette.onBrand : palette.text, fontWeight: "700" }}>{t("Student history")}</Text>
      </Pressable>
    </View>
    {view === "profiles" ? <UsersScreen fixedRole="STUDENT" />
      : view === "enrollment" ? <CatalogScreen title="Enrollment" sections={["semester-enrollments"]} />
        : <StudentHistoryScreen />}
  </View>;
}
