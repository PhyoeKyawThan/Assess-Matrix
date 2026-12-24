import { Platform, Pressable } from "react-native";

import { useAppTheme } from "./theme-provider";
import { Icon } from "@/shared/components/icon";
import { useI18n } from "@/shared/i18n/i18n-provider";

export function ThemeToggle() {
  const { colorScheme, palette, setMode } = useAppTheme();
  const { t } = useI18n();
  const next = colorScheme === "dark" ? "light" : "dark";
  const label = t("Switch to {mode} mode", { mode: t(next === "dark" ? "Dark" : "Light") });
  const icon = next === "dark" ? "moon" : "sun";
  const activate = () => setMode(next);
  if (Platform.OS === "web") {
    return <button type="button" className="am-theme-toggle" aria-label={label} title={label} onClick={activate}
      style={{ width: 44, height: 44, display: "inline-flex", alignItems: "center", justifyContent: "center",
        font: "inherit", fontSize: 23, color: palette.text, border: `1px solid ${palette.border}`,
        borderRadius: 11, background: palette.surface, cursor: "pointer" }}><Icon name={icon} size={20} color={palette.text} /></button>;
  }
  return <Pressable accessibilityRole="button" accessibilityLabel={label} onPress={activate}
    style={{ width: 44, height: 44, alignItems: "center", justifyContent: "center", borderWidth: 1,
      borderColor: palette.border, borderRadius: 11 }}>
    <Icon name={icon} size={20} color={palette.text} />
  </Pressable>;
}
