import { StyleSheet, Text, useColorScheme, View } from "react-native";

import type { Role } from "@/features/auth/domain/types";
import { color, darkColor, spacing, type Palette } from "@/shared/theme/tokens";

const COPY: Record<Role, { title: string; detail: string }> = {
  ADMIN: { title: "Administration overview", detail: "Academic setup and user administration will appear here." },
  LECTURER: { title: "Assigned modules", detail: "Assessment planning and marking tools will appear here." },
  STUDENT_AFFAIRS: { title: "Student Affairs workspace", detail: "Enrollment and verification queues will appear here." },
  STUDENT: { title: "Student overview", detail: "Released progress and upcoming activities will appear here." },
};

export function RoleHome({ role }: { role: Role }) {
  const styles = useColorScheme() === "dark" ? darkStyles : lightStyles;
  const copy = COPY[role];
  return (
    <View>
      <Text style={styles.kicker}>University information system</Text>
      <Text style={styles.title}>{copy.title}</Text>
      <View style={styles.panel}>
        <Text style={styles.panelTitle}>Foundation ready</Text>
        <Text style={styles.detail}>{copy.detail}</Text>
      </View>
    </View>
  );
}

const createStyles = (color: Palette) => StyleSheet.create({
  kicker: { color: color.action, fontSize: 13, fontWeight: "700" },
  title: { color: color.text, fontSize: 28, fontWeight: "700", marginBottom: spacing.xl, marginTop: spacing.sm },
  panel: { backgroundColor: color.surface, borderColor: color.border, borderRadius: 12, borderWidth: 1, padding: spacing.xl },
  panelTitle: { color: color.text, fontSize: 18, fontWeight: "700" },
  detail: { color: color.muted, fontSize: 15, marginTop: spacing.sm },
});
const lightStyles = createStyles(color);
const darkStyles = createStyles(darkColor);
