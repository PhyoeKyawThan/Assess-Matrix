import { ActivityIndicator, View } from "react-native";
import { Redirect } from "expo-router";

import { useAuth } from "@/features/auth/application/auth-context";
import { HOME_BY_ROLE } from "@/features/auth/application/routes";
import { useAppTheme } from "@/shared/theme/theme-provider";

export default function IndexRoute() {
  const auth = useAuth();
  const { palette } = useAppTheme();
  if (auth.loading) {
    return (
      <View style={{ flex: 1, alignItems: "center", justifyContent: "center", backgroundColor: palette.background }}>
        <ActivityIndicator color={palette.action} />
      </View>
    );
  }
  return (
    <Redirect
      href={auth.user ? (HOME_BY_ROLE[auth.user.role] as never) : "/sign-in"}
    />
  );
}
