import { Text } from "@/shared/i18n/localized-text";
import { Link } from "expo-router";
import { Pressable, View } from "react-native";

import { Icon } from "@/shared/components/icon";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { spacing } from "@/shared/theme/tokens";

const steps = [
  { href: "/admin/curriculum", label: "Curriculum", detail: "Programs, semesters and modules", icon: "academics" },
  { href: "/admin/calendar", label: "Calendar and sections", detail: "Years, terms and class sections", icon: "calendar" },
  { href: "/admin/yearly-lecturers", label: "Yearly lecturer assignments", detail: "Assign lecturers after setup", icon: "teaching" },
] as const;

export function SetupHierarchy({ active }: { active: (typeof steps)[number]["href"] }) {
  const palette = useAppTheme().palette;
  return <View accessibilityRole="navigation" aria-label="Academic setup sequence"
    style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm }}>
    {steps.map((step, index) => {
      const selected = step.href === active;
      return <Link key={step.href} href={step.href as never} asChild>
        <Pressable accessibilityRole="link" accessibilityState={{ selected }} style={{
          flexGrow: 1, flexBasis: 220, minHeight: 72, flexDirection: "row", alignItems: "center", gap: spacing.sm,
          padding: spacing.md, borderWidth: 1, borderColor: selected ? palette.action : palette.border,
          borderRadius: 12, backgroundColor: selected ? palette.brandTint : palette.surface,
        }}>
          <View style={{ width: 34, height: 34, borderRadius: 17, alignItems: "center", justifyContent: "center",
            backgroundColor: selected ? palette.action : palette.brandTint }}>
            {selected ? <Icon name={step.icon} size={17} color={palette.onBrand} /> :
              <Text style={{ color: palette.action, fontWeight: "800" }}>{index + 1}</Text>}
          </View>
          <View style={{ flex: 1, minWidth: 0 }}>
            <Text style={{ color: palette.text, fontSize: 13, fontWeight: "700" }}>{step.label}</Text>
            <Text style={{ color: palette.muted, fontSize: 11, marginTop: 3 }}>{step.detail}</Text>
          </View>
          {index < steps.length - 1 && <Icon name="chevron" size={16} color={palette.muted} />}
        </Pressable>
      </Link>;
    })}
  </View>;
}
