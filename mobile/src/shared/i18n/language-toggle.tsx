import { Pressable, Text, View } from "react-native";

import { useI18n } from "./i18n-provider";

export function LanguageToggle() {
  const { locale, setLocale, t } = useI18n();
  const next = locale === "en" ? "my" : "en";
  return <Pressable accessibilityRole="button" accessibilityLabel={t("Switch language")}
    onPress={() => setLocale(next)} style={({ pressed }) => ({ minHeight: 40, minWidth: 54,
      borderWidth: 1, borderColor: "#9eb5c2", borderRadius: 10, paddingHorizontal: 10,
      alignItems: "center", justifyContent: "center", opacity: pressed ? .7 : 1 })}>
    <View><Text style={{ fontSize: 13, fontWeight: "700", color: "#08799C" }}>{next === "my" ? "မြန်မာ" : "EN"}</Text></View>
  </Pressable>;
}
