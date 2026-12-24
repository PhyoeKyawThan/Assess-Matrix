import { Link } from "expo-router";
import { useEffect, useRef, useState, type ComponentProps, type PropsWithChildren } from "react";

import { useAcademicTerms } from "@/features/academics/application/use-academic-terms";
import type { Role } from "@/features/auth/domain/types";
import { Icon } from "@/shared/components/icon";
import { LanguageToggle } from "@/shared/i18n/language-toggle";
import { useI18n } from "@/shared/i18n/i18n-provider";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { ThemeToggle } from "@/shared/theme/theme-toggle";

import { compactLabel } from "../domain/navigation";
import { useWorkspace, WorkspaceContext } from "./use-workspace";
import { workspaceStyles } from "./workspace-styles";

// Expo Router supplies both handlers to custom children. DOM links use onClick.
function Anchor({ onPress: _onPress, ...props }: ComponentProps<"a"> & { onPress?: unknown }) {
  return <a {...props} />;
}

function CurrentTerm() {
  const { periods } = useAcademicTerms();
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 60_000);
    return () => window.clearInterval(timer);
  }, []);
  const active = periods?.filter((period) => Date.parse(period.starts_at) <= now && now < Date.parse(period.ends_at));
  if (active?.length !== 1) return null;
  return <span className="am-term"><Icon name="calendar" size={15} />{active[0]!.label}</span>;
}

export function AppShell({ role, children }: PropsWithChildren<{ role: Role }>) {
  const { t, locale } = useI18n();
  const { colorScheme } = useAppTheme();
  const workspace = useWorkspace(role);
  const { nav, home, active, name, initials, unread, roleLabel, pathname } = workspace;
  const drawer = useRef<HTMLDialogElement>(null);
  const profile = useRef<HTMLDetailsElement>(null);
  const shell = useRef<HTMLDivElement>(null);
  const label = (item: typeof active) => t(item.href === "/lecturer/markbook" ? "Markbook" : item.label);
  useEffect(() => {
    drawer.current?.close();
    if (profile.current) profile.current.open = false;
    shell.current?.scrollTo(0, 0);
  }, [pathname]);
  useEffect(() => {
    const wide = window.matchMedia("(min-width: 961px)");
    function resize() { if (wide.matches) drawer.current?.close(); }
    function dismiss(event: Event) {
      if (profile.current && !profile.current.contains(event.target as Node)) profile.current.open = false;
    }
    wide.addEventListener("change", resize);
    document.addEventListener("pointerdown", dismiss);
    document.addEventListener("focusin", dismiss);
    return () => {
      wide.removeEventListener("change", resize);
      document.removeEventListener("pointerdown", dismiss);
      document.removeEventListener("focusin", dismiss);
    };
  }, []);

  const navigation = (compact: boolean) => <aside className="am-sidebar">
    <div className="am-brand-row">
      <Link href={home as never} asChild><Anchor className="am-brand" onClick={() => drawer.current?.close()}>
        <span className="am-brand-mark" aria-hidden="true">A</span>
        <span><strong>Assess-Matrix</strong><small>{t("Academic workspace")}</small></span>
      </Anchor></Link>
      {compact && <button type="button" aria-label={t("Close menu")} onClick={() => drawer.current?.close()}><Icon name="close" /></button>}
    </div>
    <div className="am-caption">{t("Workspace role")}</div>
    <div className="am-role"><Icon name={role === "STUDENT" ? "students" : "users"} />{t(roleLabel)}</div>
    <div className="am-caption">{t("Workspace")}</div>
    <nav aria-label={t("Workspace")}>
      {nav.map((item) => <Link key={item.href} href={item.href as never} asChild>
        <Anchor className="am-nav-link" aria-current={pathname === item.href ? "page" : undefined}
          onClick={() => drawer.current?.close()}>
          <Icon name={item.icon} />{label(item)}
          {item.icon === "inbox" && unread > 0 && <span className="am-unread">{unread}</span>}
        </Anchor>
      </Link>)}
    </nav>
  </aside>;

  return <WorkspaceContext.Provider value={workspace.counts}>
    <div className="am-shell" ref={shell} data-theme={colorScheme} lang={locale}>
      <style>{workspaceStyles}</style>
      <a className="am-skip" href="#workspace-content">{t("Skip to content")}</a>
      {navigation(false)}
      <dialog className="am-drawer" aria-label={t("Menu")} ref={drawer}
        onClick={(event) => { if (event.target === event.currentTarget) drawer.current?.close(); }}>
        {navigation(true)}
      </dialog>
      <div className="am-main">
        <header className="am-top">
          <div className="am-top-title">
            <button type="button" className="am-button am-menu" aria-haspopup="dialog" aria-label={t("Menu")}
              onClick={() => drawer.current?.showModal()}><Icon name="menu" size={20} /></button>
            <span>{t(roleLabel)}</span><span aria-hidden="true">/</span><strong>{label(active)}</strong>
          </div>
          <div className="am-top-actions">
            {(role === "ADMIN" || role === "STUDENT_AFFAIRS") && <CurrentTerm />}
            <ThemeToggle /><LanguageToggle />
            <Link href={workspace.inbox.href as never} asChild>
              <Anchor className="am-button am-top-icon" aria-label={t("Inbox") + (unread ? " (" + unread + ")" : "")}>
                <Icon name="inbox" size={20} />{unread > 0 && <i />}
              </Anchor>
            </Link>
            <details className="am-profile" ref={profile} onKeyDown={(event) => {
              if (event.key === "Escape") {
                event.currentTarget.open = false;
                event.currentTarget.querySelector("summary")?.focus();
              }
            }}>
              <summary aria-label={name + ", " + t(roleLabel)}>
                <b>{initials}</b><span>{name}<small>{t(roleLabel)}</small></span><Icon name="chevron" size={14} />
              </summary>
              <div><strong>{name}</strong><small>{t(roleLabel)}</small>
                <button type="button" className="am-button" onClick={workspace.logout}><Icon name="signOut" />{t("Sign out")}</button>
              </div>
            </details>
          </div>
        </header>
        <main id="workspace-content" tabIndex={-1} className="am-content">
          <div className="am-kicker"><Icon name={active.icon} size={16} />{t(roleLabel)}</div>
          {workspace.logoutError && <p role="alert" className="am-message am-error">{t("Could not sign out. Try again.")}</p>}
          {children}
        </main>
      </div>
      <nav className="am-bottom" aria-label={t("Quick access")}>
        {nav.slice(0, 5).map((item) => <Link key={item.href} href={item.href as never} asChild>
          <Anchor aria-current={pathname === item.href ? "page" : undefined} aria-label={label(item)}>
            <Icon name={item.icon} size={20} /><span>{t(compactLabel(item))}</span>
          </Anchor>
        </Link>)}
      </nav>
    </div>
  </WorkspaceContext.Provider>;
}
