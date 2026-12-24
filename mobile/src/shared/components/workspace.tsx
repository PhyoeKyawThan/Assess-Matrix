import type { PropsWithChildren } from "react";
import { View } from "react-native";

import { Text } from "@/shared/i18n/localized-text";
import { useAppTheme } from "@/shared/theme/theme-provider";

import { Icon, type IconName } from "./icon";

export function PageHeading({ title, subtitle, children }: PropsWithChildren<{ title: string; subtitle?: string }>) {
  const { palette } = useAppTheme();
  return <View style={{ flexDirection: "row", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
    <View style={{ flexGrow: 1, flexBasis: 340, flexShrink: 1, minWidth: 0, gap: 5 }}>
      <Text accessibilityRole="header" style={{ fontSize: 32, fontWeight: "800", letterSpacing: -0.8 }}>{title}</Text>
      {subtitle && <Text style={{ fontSize: 14, lineHeight: 21, color: palette.muted }}>{subtitle}</Text>}
    </View>
    {children}
  </View>;
}

export function Panel({ title, children }: PropsWithChildren<{ title?: string }>) {
  const { palette } = useAppTheme();
  return <View style={{ padding: 18, gap: 14, minWidth: 0, backgroundColor: palette.surface, borderWidth: 1,
    borderRadius: 18, borderColor: palette.border, boxShadow: "0 12px 32px #23352d0d" }}>
    {title && <Text accessibilityRole="header" style={{ fontWeight: "700", fontSize: 18 }}>{title}</Text>}
    {children}
  </View>;
}

type Metric = { label: string; value: string | number | undefined; icon: IconName };
export function MetricCards({ entries }: { entries: Metric[] }) {
  const { palette, colorScheme } = useAppTheme();
  const tones = colorScheme === "dark" ? ["#24453e", "#263841", "#39331f", "#253b2b"]
    : ["#d9eee8", "#e5eff5", "#f6edcf", "#deeee2"];
  return <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 12 }}>
    {entries.map(({ icon, label, value }, i) => <View key={label} style={{ flexBasis: 138, minWidth: 0, flexGrow: 1, flexShrink: 1,
      borderWidth: 1, borderColor: palette.border, backgroundColor: palette.surface, borderRadius: 18,
      padding: 16, gap: 7, boxShadow: "0 12px 32px #23352d0d" }}>
      <View style={{ width: 36, height: 36, backgroundColor: tones[i % 4], borderRadius: 12, alignItems: "center", justifyContent: "center" }}>
        <Icon name={icon} color={palette.text} size={19} />
      </View>
      <Text style={{ fontSize: 13, fontWeight: "600", color: palette.muted }}>{label}</Text>
      <Text style={{ marginTop: "auto", fontSize: 27, fontWeight: "800", letterSpacing: -0.6 }}>{value ?? "—"}</Text>
    </View>)}
  </View>;
}

export function PercentageBar({ label, value }: { label: string; value: string | number }) {
  const { palette } = useAppTheme();
  const percent = Math.min(100, Math.max(0, Number(value)));
  if (!Number.isFinite(percent)) return null;
  return <View accessibilityRole="progressbar" accessibilityLabel={label} accessibilityValue={{ min: 0, max: 100, now: percent }}
    style={{ backgroundColor: palette.border, borderRadius: 6, height: 8 }}>
    <View style={{ width: (percent + "%") as `${number}%`, height: 8, borderRadius: 6, backgroundColor: palette.action }} />
  </View>;
}
