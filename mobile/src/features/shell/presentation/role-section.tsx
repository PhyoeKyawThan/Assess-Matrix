import { Text, useColorScheme, View } from "react-native";

import { color, darkColor, spacing } from "@/shared/theme/tokens";

export function RoleSection({ title }: { title: string }) {
  const palette = useColorScheme() === "dark" ? darkColor : color;
  return (
    <View>
      <Text style={{ color: palette.text, fontSize: 28, fontWeight: "700" }}>
        {title}
      </Text>
      <Text style={{ color: palette.muted, marginTop: spacing.sm }}>
        This foundation route is ready for its scheduled sprint implementation.
      </Text>
    </View>
  );
}
