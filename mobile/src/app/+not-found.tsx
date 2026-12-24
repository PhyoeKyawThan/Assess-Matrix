import { Link } from "expo-router";
import { Pressable, View } from "react-native";

import { AuthFrame } from "@/features/auth/presentation/auth-frame";
import { Text } from "@/shared/i18n/localized-text";
import { useAppTheme } from "@/shared/theme/theme-provider";

export default function NotFound() {
  const { palette } = useAppTheme();
  return <AuthFrame>
    <View style={{ gap: 14 }}>
      <Text accessibilityRole="header" style={{ fontWeight: "800", fontSize: 27 }}>Page not found</Text>
      <Text style={{ color: palette.muted }}>This address does not match a page in your workspace.</Text>
      <Link href="/" replace asChild>
        <Pressable accessibilityRole="link" style={{ borderRadius: 11, minHeight: 44, backgroundColor: palette.action,
          alignItems: "center", justifyContent: "center" }}>
          <Text style={{ color: palette.onAction, fontWeight: "700" }}>Back to workspace</Text>
        </Pressable>
      </Link>
    </View>
  </AuthFrame>;
}
