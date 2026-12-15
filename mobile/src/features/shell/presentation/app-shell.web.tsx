import { Link, usePathname } from "expo-router";
import { useState, type PropsWithChildren } from "react";

import { useAuth } from "@/features/auth/application/auth-context";
import type { Role } from "@/features/auth/domain/types";

import { NAV_BY_ROLE } from "../domain/navigation";
import { workspaceStyles } from "./workspace-styles";

const roles: Record<Role, string> = {
  ADMIN: "Administrator", LECTURER: "Lecturer", STUDENT_AFFAIRS: "Student Affairs", STUDENT: "Student",
};
const roots: Record<Role, string> = {
  ADMIN: "/admin", LECTURER: "/lecturer", STUDENT_AFFAIRS: "/student-affairs", STUDENT: "/student",
};

export function AppShell({ role, children }: PropsWithChildren<{ role: Role }>) {
  const pathname = usePathname();
  const auth = useAuth();
  const [open, setOpen] = useState(false);
  const [error, setError] = useState(false);
  const nav = NAV_BY_ROLE[role].map((item) => item.href === "/lecturer/markbook"
    ? { ...item, label: "Markbook" } : item);
  const active = nav.find((item) => item.href === pathname);
  const name = auth.user?.username;
  return (
    <div className="am-shell">
      <style>{workspaceStyles}</style>
      <a className="am-skip" href="#workspace-content">Skip to content</a>
      <aside className="am-sidebar" data-open={open}>
        <Link href={roots[role] as never} className="am-brand" onPress={() => setOpen(false)}>
          <span className="am-brand-mark" aria-hidden="true">A</span>
          <span><strong>Assess-Matrix</strong><small>{roles[role]}</small></span>
        </Link>
        <nav id="workspace-nav" aria-label="Workspace">
          {nav.map((item) => (
            <Link key={item.href} href={item.href as never} className="am-nav-link"
              aria-current={item.href === pathname ? "page" : undefined} onPress={() => setOpen(false)}>
              {item.label}
            </Link>
          ))}
        </nav>
      </aside>
      <div className="am-main">
        <header className="am-top">
          <div className="am-top-title">
            <button type="button" className="am-button am-menu" aria-expanded={open} aria-controls="workspace-nav"
              onClick={() => setOpen((before) => !before)}>{open ? "Close menu" : "Menu"}</button>
            <span>{active?.label ?? roles[role]}</span>
          </div>
          <div className="am-top-actions">
            {name && <span className="am-user" title={name}>{name}</span>}
            <Link className="am-button" href={`${roots[role]}/inbox` as never}>Inbox</Link>
            <button type="button" className="am-button" onClick={() => {
              setError(false);
              void auth.logout().catch(() => setError(true));
            }}>Sign out</button>
          </div>
        </header>
        <main id="workspace-content" tabIndex={-1} className="am-content">
          {error && <p role="alert" className="am-message am-error">Could not sign out. Try again.</p>}
          {children}
        </main>
      </div>
    </div>
  );
}
