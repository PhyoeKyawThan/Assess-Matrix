import { Pressable, Text, View } from "react-native";

import { useI18n } from "./i18n-provider";
import { useAppTheme } from "@/shared/theme/theme-provider";

export function LanguageToggle() {
  const { locale, setLocale, t } = useI18n();
  const { palette } = useAppTheme();
  const next = locale === "en" ? "my" : "en";
  return <Pressable accessibilityRole="button" accessibilityLabel={t("Switch language")}
    onPress={() => setLocale(next)} style={({ pressed }) => ({ minHeight: 40, minWidth: 54,
      borderWidth: 1, borderColor: palette.border, borderRadius: 11, paddingHorizontal: 10,
      alignItems: "center", justifyContent: "center", opacity: pressed ? .7 : 1 })}>
    <View><Text style={{ fontSize: 13, fontWeight: "700", color: palette.action }}>{next === "my" ? "မြန်မာ" : "EN"}</Text></View>
  </Pressable>;
}
