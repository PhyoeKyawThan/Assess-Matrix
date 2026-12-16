import { LocaleText, Text } from "@/shared/i18n/localized-text";
import { View } from "react-native";

import { useAppTheme } from "@/shared/theme/theme-provider";
import { spacing } from "@/shared/theme/tokens";

export default function YearlyLecturersMobileRoute() {
  const palette = useAppTheme().palette;
  return <View style={{ gap: spacing.sm }}>
    <Text accessibilityRole="header" style={{ color: palette.text, fontSize: 28, fontWeight: "700" }}><LocaleText>Yearly lecturer assignments</LocaleText></Text>
    <Text style={{ color: palette.muted }}><LocaleText>This assignment workflow is currently available on desktop web.</LocaleText></Text>
  </View>;
}
