import { LocaleText, Text } from "@/shared/i18n/localized-text";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { View } from "react-native";

import { Icon } from "@/shared/components/icon";
import { spacing } from "@/shared/theme/tokens";

export function RoleSection({ title }: { title: string }) {
  const palette = useAppTheme().palette;
  return (
    <View style={{ gap: spacing.lg }}>
      <View style={{ gap: spacing.xs }}>
        <Text style={{ color: palette.text, fontSize: 30, fontWeight: "800" }}>{title}</Text>
        <Text style={{ color: palette.muted, fontSize: 15 }}><LocaleText>Workspace</LocaleText></Text>
      </View>
      <View style={{ alignItems: "flex-start", gap: spacing.md, padding: spacing.xl, borderWidth: 1,
        borderColor: palette.border, borderRadius: 18, backgroundColor: palette.surface }}>
        <View style={{ width: 44, height: 44, alignItems: "center", justifyContent: "center", borderRadius: 14,
          backgroundColor: palette.brandTint }}><Icon name="overview" size={20} color={palette.action} /></View>
        <Text style={{ color: palette.text, fontSize: 18, fontWeight: "700" }}>{title}</Text>
        <Text style={{ color: palette.muted, lineHeight: 21 }}><LocaleText>This workspace page is not available in this build yet.</LocaleText></Text>
      </View>
    </View>
  );
}
