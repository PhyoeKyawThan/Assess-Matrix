import { Slot } from "expo-router";
import { RoleGate } from "@/features/auth/presentation/role-gate";
import { AppShell } from "@/features/shell/presentation/app-shell";
export default function LecturerLayout() {
  return <RoleGate role="LECTURER"><AppShell role="LECTURER"><Slot /></AppShell></RoleGate>;
}
