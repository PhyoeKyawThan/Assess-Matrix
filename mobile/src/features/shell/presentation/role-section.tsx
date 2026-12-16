import { LocaleText, Text } from "@/shared/i18n/localized-text";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { View } from "react-native";

import { spacing } from "@/shared/theme/tokens";

export function RoleSection({ title }: { title: string }) {
  const palette = useAppTheme().palette;
  return (
    <View>
      <Text style={{ color: palette.text, fontSize: 28, fontWeight: "700" }}>
        {title}
      </Text>
      <Text style={{ color: palette.muted, marginTop: spacing.sm }}><LocaleText>This foundation route is ready for its scheduled sprint implementation.</LocaleText></Text>
    </View>
  );
}
