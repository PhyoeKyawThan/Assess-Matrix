import { Link } from "expo-router";
import { Pressable, Text, View } from "react-native";

import { useAppTheme } from "@/shared/theme/theme-provider";

export default function NotFound() {
  const { palette } = useAppTheme();
  return <View style={{ flex: 1, backgroundColor: palette.background, alignItems: "center", justifyContent: "center", padding: 20 }}>
    <View style={{ width: "100%", maxWidth: 460, backgroundColor: palette.surface, borderWidth: 1, borderColor: palette.border, borderRadius: 16, padding: 26, gap: 14 }}>
      <Text accessibilityRole="header" style={{ fontWeight: "800", fontSize: 27 }}>Page not found</Text>
      <Text style={{ color: palette.muted }}>This address does not match a page in your workspace.</Text>
      <Link href="/" replace asChild>
        <Pressable accessibilityRole="link" style={{ borderRadius: 11, minHeight: 44, backgroundColor: palette.action,
          alignItems: "center", justifyContent: "center" }}>
          <Text style={{ color: palette.onAction, fontWeight: "700" }}>Back to workspace</Text>
        </Pressable>
      </Link>
    </View>
  </View>;
}
