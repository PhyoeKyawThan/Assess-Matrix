import { usePathname } from "expo-router";
import { createContext, useContext, useEffect, useState } from "react";

import { useAuth } from "@/features/auth/application/auth-context";
import { HOME_BY_ROLE } from "@/features/auth/application/routes";
import type { Role } from "@/features/auth/domain/types";
import { dashboard } from "@/features/notifications/data/inbox-api";
import type { Dashboard } from "@/shared/api/generated";

import { NAV_BY_ROLE, type NavItem } from "../domain/navigation";

const roles: Record<Role, string> = {
  ADMIN: "Administrator", LECTURER: "Lecturer", STUDENT_AFFAIRS: "Student Affairs", STUDENT: "Student",
};

export const WorkspaceContext = createContext<{
  summary?: Dashboard; refresh: () => void; unavailable: boolean;
}>({ refresh: () => {}, unavailable: false });
export const useWorkspaceSummary = () => useContext(WorkspaceContext);

export function useWorkspace(role: Role) {
  const pathname = usePathname();
  const auth = useAuth();
  const [summary, setSummary] = useState<Dashboard>();
  const [unavailable, setUnavailable] = useState(false);
  const [revision, setRevision] = useState(0);
  const [logoutError, setLogoutError] = useState(false);
  const home = HOME_BY_ROLE[role];
  const inbox: NavItem = { label: "Inbox", href: home + "/inbox", icon: "inbox" };
  const nav = [...NAV_BY_ROLE[role], inbox];
  const active = nav.find((item) => item.href === pathname) ?? nav[0]!;
  const name = auth.user?.username ?? "";
  useEffect(() => {
    let current = true;
    void dashboard().then((data) => {
      if (current) { setSummary(data); setUnavailable(false); }
    }).catch(() => { if (current) { setUnavailable(true); setSummary(undefined); } });
    return () => { current = false; };
  }, [auth.user?.id, pathname, revision]);

  return {
    nav, active, home, inbox, pathname, roleLabel: roles[role], name,
    initials: name.slice(0, 2).toUpperCase(), unread: summary?.unread_notifications ?? 0,
    counts: { summary, unavailable, refresh: () => setRevision((value) => value + 1) },
    logoutError, logout: () => {
      setLogoutError(false);
      void auth.logout().catch(() => setLogoutError(true));
    },
  };
}
