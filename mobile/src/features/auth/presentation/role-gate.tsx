import type { PropsWithChildren } from "react";
import { ActivityIndicator, View } from "react-native";
import { Redirect } from "expo-router";


import { useAuth } from "../application/auth-context";
import { HOME_BY_ROLE } from "../application/routes";
import { useAppTheme } from "@/shared/theme/theme-provider";
import type { Role } from "../domain/types";

export function RoleGate({
  role,
  children,
}: PropsWithChildren<{ role: Role }>) {
  const auth = useAuth();
  const { palette } = useAppTheme();
  if (auth.loading) {
    return (
      <View style={{ flex: 1, alignItems: "center", justifyContent: "center", backgroundColor: palette.background }}>
        <ActivityIndicator color={palette.action} />
      </View>
    );
  }
  if (!auth.user) return <Redirect href="/sign-in" />;
  if (auth.user.role !== role) {
    return <Redirect href={HOME_BY_ROLE[auth.user.role] as never} />;
  }
  return children;
}
