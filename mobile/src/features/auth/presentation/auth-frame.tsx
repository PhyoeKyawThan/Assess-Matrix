import type { PropsWithChildren } from "react";
import { ScrollView, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

import { LanguageToggle } from "@/shared/i18n/language-toggle";
import { Text } from "@/shared/i18n/localized-text";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { ThemeToggle } from "@/shared/theme/theme-toggle";

export function AuthFrame({ children }: PropsWithChildren) {
  const { palette } = useAppTheme();
  return <SafeAreaView style={{ flex: 1, backgroundColor: palette.background }}>
    <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ flexGrow: 1, padding: 16 }}>
      <View style={{ flexDirection: "row", gap: 8, alignItems: "center", justifyContent: "flex-end" }}>
        <ThemeToggle /><LanguageToggle />
      </View>
      <View style={{ flexGrow: 1, justifyContent: "center", alignItems: "center", paddingVertical: 22 }}>
        <View style={{ width: "100%", maxWidth: 440, backgroundColor: palette.surface, borderRadius: 20,
          borderWidth: 1, borderColor: palette.border, padding: 24, boxShadow: "0 12px 32px #23352d0d" }}>
          <View style={{ flexDirection: "row", alignItems: "center", gap: 11, marginBottom: 24 }}>
            <View style={{ alignItems: "center", justifyContent: "center", width: 44, height: 44, borderRadius: 15, backgroundColor: "#d8ef91" }}>
              <Text style={{ color: "#174b44", fontSize: 21, fontWeight: "800" }}>A</Text>
            </View>
            <View style={{ flex: 1, gap: 2 }}>
              <Text style={{ fontWeight: "800", fontSize: 16 }}>Assess-Matrix</Text>
              <Text style={{ color: palette.muted, fontSize: 12 }}>University of Computer Studies, Hinthada</Text>
            </View>
          </View>
          {children}
        </View>
      </View>
    </ScrollView>
  </SafeAreaView>;
}
