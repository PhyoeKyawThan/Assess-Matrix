import { Slot } from "expo-router";
import { RoleGate } from "@/features/auth/presentation/role-gate";
import { AppShell } from "@/features/shell/presentation/app-shell";
export default function StudentAffairsLayout() {
  return <RoleGate role="STUDENT_AFFAIRS"><AppShell role="STUDENT_AFFAIRS"><Slot /></AppShell></RoleGate>;
}
