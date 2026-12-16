import { LocaleText, Text } from "@/shared/i18n/localized-text";
import { View } from "react-native";

import { useAppTheme } from "@/shared/theme/theme-provider";
import { spacing } from "@/shared/theme/tokens";

import { CatalogScreen } from "./catalog-screen";
import { SetupHierarchy } from "./setup-hierarchy";

export function CalendarPage() {
  const palette = useAppTheme().palette;
  return <View style={{ gap: spacing.lg }}>
    <View style={{ gap: spacing.xs }}>
      <Text accessibilityRole="header" style={{ color: palette.text, fontSize: 28, fontWeight: "800" }}><LocaleText>Calendar and sections</LocaleText></Text>
      <Text style={{ color: palette.muted }}><LocaleText>Create the academic year and terms, then open sections against a curriculum.</LocaleText></Text>
    </View>
    <SetupHierarchy active="/admin/calendar" />
    <CatalogScreen title="Calendar and sections" sections={["academic-years", "academic-periods", "sections"]} />
  </View>;
}
