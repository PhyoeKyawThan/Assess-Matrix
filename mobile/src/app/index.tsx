import { ActivityIndicator, View } from "react-native";
import { Redirect } from "expo-router";

import { useAuth } from "@/features/auth/application/auth-context";
import { HOME_BY_ROLE } from "@/features/auth/application/routes";
import { color } from "@/shared/theme/tokens";

export default function IndexRoute() {
  const auth = useAuth();
  if (auth.loading) {
    return (
      <View style={{ flex: 1, alignItems: "center", justifyContent: "center" }}>
        <ActivityIndicator color={color.action} />
      </View>
    );
  }
  return (
    <Redirect
      href={auth.user ? (HOME_BY_ROLE[auth.user.role] as never) : "/sign-in"}
    />
  );
}
