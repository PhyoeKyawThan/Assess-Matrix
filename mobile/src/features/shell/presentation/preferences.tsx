import { Pressable, View } from "react-native";

import { NotificationPreferences } from "@/features/notifications/presentation/inbox";
import { PageHeading, Panel } from "@/shared/components/workspace";
import { LanguageToggle } from "@/shared/i18n/language-toggle";
import { Text } from "@/shared/i18n/localized-text";
import { useAppTheme } from "@/shared/theme/theme-provider";

export function PreferencesScreen() {
  const { mode, setMode, palette } = useAppTheme();
  return <View style={{ gap: 20 }}>
    <PageHeading title="More" subtitle="Manage your display and notification preferences." />
    <View style={{ flexDirection: "row", alignItems: "flex-start", flexWrap: "wrap", gap: 18 }}>
      <View style={{ flexGrow: 1, flexBasis: 320, flexShrink: 1, minWidth: 0 }}>
        <Panel title="Appearance">
          <View style={{ flexDirection: "row", gap: 8, flexWrap: "wrap" }}>
            {(["system", "light", "dark"] as const).map((value) =>
              <Pressable key={value} accessibilityRole="button" accessibilityState={{ selected: value === mode }}
                onPress={() => setMode(value)} style={{ paddingHorizontal: 14, justifyContent: "center", minHeight: 44,
                  borderRadius: 11, borderColor: palette.border, borderWidth: 1, backgroundColor: value === mode ? palette.brandTint : palette.surface }}>
                <Text style={{ fontWeight: "600" }}>{value === "system" ? "System" : value === "light" ? "Light" : "Dark"}</Text>
              </Pressable>)}
          </View>
          <View style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between" }}>
            <Text>Language</Text><LanguageToggle />
          </View>
        </Panel>
      </View>
      <NotificationPreferences />
    </View>
  </View>;
}
