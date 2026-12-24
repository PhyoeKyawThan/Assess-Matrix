import { ActivityIndicator, View } from "react-native";
import { Redirect } from "expo-router";
import { useCurrentAuth } from "@/features/current-api/auth";
import { HOME } from "@/features/current-api/shell";
import { useAppTheme } from "@/shared/theme/theme-provider";

export default function IndexRoute() {
  const auth = useCurrentAuth();
  const { palette } = useAppTheme();
  if (auth.loading) return <View style={{ flex: 1, backgroundColor: palette.background, alignItems: "center", justifyContent: "center" }}><ActivityIndicator color={palette.action} /></View>;
  if (!auth.user) return <Redirect href="/sign-in" />;
  if (auth.user.password_change_required) return <Redirect href={"/change-password" as never} />;
  return <Redirect href={HOME[auth.user.role] as never} />;
}
