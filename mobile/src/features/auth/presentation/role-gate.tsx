import type { PropsWithChildren } from "react";
import { ActivityIndicator, View } from "react-native";
import { Redirect } from "expo-router";

import { color } from "@/shared/theme/tokens";

import { useAuth } from "../application/auth-context";
import { HOME_BY_ROLE } from "../application/routes";
import type { Role } from "../domain/types";

export function RoleGate({
  role,
  children,
}: PropsWithChildren<{ role: Role }>) {
  const auth = useAuth();
  if (auth.loading) {
    return (
      <View style={{ flex: 1, alignItems: "center", justifyContent: "center" }}>
        <ActivityIndicator color={color.action} />
      </View>
    );
  }
  if (!auth.user) return <Redirect href="/sign-in" />;
  if (auth.user.role !== role) {
    return <Redirect href={HOME_BY_ROLE[auth.user.role] as never} />;
  }
  return children;
}
