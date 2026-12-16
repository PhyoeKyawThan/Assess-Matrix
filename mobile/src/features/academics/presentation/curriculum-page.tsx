import { LocaleText, Text } from "@/shared/i18n/localized-text";
import { Platform, View } from "react-native";

import { useAppTheme } from "@/shared/theme/theme-provider";
import { spacing } from "@/shared/theme/tokens";

import { CurriculumEditor } from "./curriculum-editor";
import { SetupHierarchy } from "./setup-hierarchy";

export function CurriculumPage() {
  const palette = useAppTheme().palette;
  return <View style={{ gap: spacing.lg }}>
    <View style={{ gap: spacing.xs }}>
      <Text accessibilityRole="header" style={{ color: palette.text, fontSize: 28, fontWeight: "800" }}><LocaleText>Curriculum</LocaleText></Text>
      <Text style={{ color: palette.muted }}><LocaleText>Set up programs and assign modules directly to each semester.</LocaleText></Text>
    </View>
    <SetupHierarchy active="/admin/curriculum" />
    <CurriculumEditor palette={palette} embedded={Platform.OS === "web"} />
  </View>;
}
