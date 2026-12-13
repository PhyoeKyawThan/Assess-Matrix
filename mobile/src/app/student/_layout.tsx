import { Slot } from "expo-router";
import { RoleGate } from "@/features/auth/presentation/role-gate";
import { AppShell } from "@/features/shell/presentation/app-shell";
export default function StudentLayout() {
  return <RoleGate role="STUDENT"><AppShell role="STUDENT"><Slot /></AppShell></RoleGate>;
}
