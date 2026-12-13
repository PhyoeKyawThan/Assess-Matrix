import { Slot } from "expo-router";

import { RoleGate } from "@/features/auth/presentation/role-gate";
import { AppShell } from "@/features/shell/presentation/app-shell";

export default function AdminLayout() {
  return (
    <RoleGate role="ADMIN">
      <AppShell role="ADMIN">
        <Slot />
      </AppShell>
    </RoleGate>
  );
}
