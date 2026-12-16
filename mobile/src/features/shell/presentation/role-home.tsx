import { Text } from "@/shared/i18n/localized-text";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { StyleSheet, View } from "react-native";

import type { Role } from "@/features/auth/domain/types";
import { OverviewCounts } from "@/features/notifications/presentation/inbox";
import { color, darkColor, spacing, type Palette } from "@/shared/theme/tokens";

const titles: Record<Role, string> = {
  ADMIN: "Administration overview",
  LECTURER: "Assigned modules",
  STUDENT_AFFAIRS: "Student Affairs workspace",
  STUDENT: "Student overview",
};

export function RoleHome({ role }: { role: Role }) {
  const { colorScheme } = useAppTheme();
  const styles = colorScheme === "dark" ? darkStyles : lightStyles;
  return (
    <View>
      <Text accessibilityRole="header" style={styles.title}>{titles[role]}</Text>
      <View style={styles.panel}>
        <OverviewCounts />
      </View>
    </View>
  );
}

const createStyles = (color: Palette) => StyleSheet.create({
  title: { color: color.text, fontSize: 28, fontWeight: "700", marginBottom: spacing.xl, marginTop: spacing.sm },
  panel: { backgroundColor: color.surface, borderColor: color.border, borderRadius: 12, borderWidth: 1, padding: spacing.xl },
});
const lightStyles = createStyles(color);
const darkStyles = createStyles(darkColor);
