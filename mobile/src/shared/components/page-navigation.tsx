import type { ReactNode } from "react";
import { Pressable, View } from "react-native";

import { Icon } from "@/shared/components/icon";
import { LocaleText, Text } from "@/shared/i18n/localized-text";
import { useI18n } from "@/shared/i18n/i18n-provider";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { spacing } from "@/shared/theme/tokens";

export function PageNavigation({ page, previous, next, onChange, disabled = false, caption }: {
  page: number;
  previous: boolean;
  next: boolean;
  onChange: (page: number) => void;
  disabled?: boolean;
  caption?: ReactNode;
}) {
  const { palette } = useAppTheme();
  const { t } = useI18n();
  const button = (direction: "previous" | "next") => {
    const available = direction === "previous" ? previous : next;
    const label = t(direction === "previous" ? "Previous page" : "Next page");
    return <Pressable key={direction} accessibilityRole="button" accessibilityLabel={label}
      accessibilityState={{ disabled: !available || disabled }} disabled={!available || disabled}
      onPress={() => onChange(page + (direction === "previous" ? -1 : 1))}
      style={({ pressed }) => ({ flex: 1, minWidth: 0, minHeight: 44, flexDirection: "row", alignItems: "center",
        justifyContent: "center", gap: spacing.xs, paddingHorizontal: spacing.xs, borderWidth: 1,
        borderColor: palette.border, borderRadius: 10, backgroundColor: palette.surface,
        opacity: !available || disabled ? 0.48 : pressed ? 0.72 : 1 })}>
      {direction === "previous" && <Icon name="back" size={16} color={palette.action} />}
      <Text numberOfLines={1} style={{ color: palette.text, fontSize: 13, fontWeight: "700" }}>
        <LocaleText>{direction === "previous" ? "Previous" : "Next"}</LocaleText>
      </Text>
      {direction === "next" && <Icon name="next" size={16} color={palette.action} />}
    </Pressable>;
  };
  return <View style={{ gap: spacing.xs }}>
    {caption}
    <View accessibilityRole="none" style={{ flexDirection: "row", alignItems: "center", gap: spacing.sm,
      padding: spacing.xs, borderWidth: 1, borderColor: palette.border, borderRadius: 14, backgroundColor: palette.surface }}>
      {button("previous")}
      <View accessibilityLiveRegion="polite" style={{ minWidth: 62, minHeight: 40, alignItems: "center", justifyContent: "center",
        paddingHorizontal: spacing.sm, borderRadius: 10, backgroundColor: palette.brandTint }}>
        <Text style={{ color: palette.onBrandTint, fontSize: 13, fontWeight: "800" }}>{t("Page")} {page}</Text>
      </View>
      {button("next")}
    </View>
  </View>;
}
