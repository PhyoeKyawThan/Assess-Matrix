import { LocaleText, LocalizedInput } from "@/shared/i18n/localized-text";
import { useEffect, useState, type CSSProperties, type FormEvent } from "react";
import { useAppTheme } from "@/shared/theme/theme-provider";

import { useAuth } from "@/features/auth/application/auth-context";
import { Icon } from "@/shared/components/icon";
import { IconButton } from "@/shared/components/icon-button";
import { useI18n } from "@/shared/i18n/i18n-provider";
import type { AdminUser, UserPage, UserPatchWritable } from "@/shared/api/generated";

import { createUser, listUsers, updateUser, type UserFilters } from "../data/users-api";

const roles: Record<AdminUser["role"], string> = {
  ADMIN: "Administrator",
  LECTURER: "Lecturer",
  STUDENT_AFFAIRS: "Student Affairs",
  STUDENT: "Student",
};
const emptyFilters: UserFilters = { search: "", role: "", status: "" };
const message = (error: unknown) => error instanceof Error ? error.message : "The request could not be completed.";

function RoleOptions() {
  const { t } = useI18n();
  return Object.entries(roles).map(([id, label]) => (
    <option key={id} value={id}>{t(label)}</option>
  ));
}

function UserEditor({ account, ownId, onCancel, onSaved }: {
  account: AdminUser | null;
  ownId?: string;
  onCancel: () => void;
  onSaved: (account: AdminUser) => void;
}) {
  const [username, setUsername] = useState(account?.username ?? "");
  const [email, setEmail] = useState(account?.email ?? "");
  const [role, setRole] = useState<AdminUser["role"]>(account?.role ?? "STUDENT");
  const [active, setActive] = useState(account?.is_active ?? true);
  const [password, setPassword] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const ownAccount = !!account && account.id === ownId;
  const changed = !account || email.trim() !== account.email || role !== account.role ||
    active !== account.is_active || password.length > 0;

  async function save(event: FormEvent) {
    event.preventDefault();
    if (saving || !changed) return;

    setSaving(true);
    setError("");
    try {
      if (!account) {
        onSaved(await createUser({ username: username.trim(), email: email.trim(), role, password }));
        return;
      }
      const changes: UserPatchWritable = {};
      if (email.trim() !== account.email) changes.email = email.trim();
      if (role !== account.role) changes.role = role;
      if (active !== account.is_active) changes.is_active = active;
      if (password) changes.password = password;
      onSaved(await updateUser(account.id, changes));
    } catch (error) {
      setError(message(error));
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="users-card" aria-labelledby="user-editor-title">
      <h2 id="user-editor-title">{account ? `Edit ${account.username}` : "Add user"}</h2>
      <form onSubmit={(event) => void save(event)}>
        <div className="users-fields">
          <div className="users-field">
            <label htmlFor="user-name"><LocaleText>Username</LocaleText></label>
            <LocalizedInput id="user-name" autoComplete="off" value={username} required maxLength={150}
              disabled={saving} readOnly={!!account} onChange={(event) => setUsername(event.target.value)} />
          </div>
          <div className="users-field">
            <label htmlFor="user-email"><LocaleText>Email</LocaleText></label>
            <LocalizedInput id="user-email" type="email" autoComplete="off" value={email} required maxLength={254}
              disabled={saving} onChange={(event) => setEmail(event.target.value)} />
          </div>
          <div className="users-field">
            <label htmlFor="user-role"><LocaleText>Role</LocaleText></label>
            <select id="user-role" value={role} disabled={saving || ownAccount}
              onChange={(event) => setRole(event.target.value as AdminUser["role"])}>
              <RoleOptions />
            </select>
          </div>
          {account && <div className="users-field">
            <label htmlFor="user-status"><LocaleText>Account status</LocaleText></label>
            <select id="user-status" value={String(active)} disabled={saving || ownAccount}
              onChange={(event) => setActive(event.target.value === "true")}>
              <option value="true"><LocaleText>Active</LocaleText></option>
              <option value="false"><LocaleText>Inactive</LocaleText></option>
            </select>
          </div>}
          {!ownAccount && <div className="users-field">
            <label htmlFor="user-password">{account ? "New password (optional)" : "Initial password"}</label>
            <LocalizedInput id="user-password" type="password" autoComplete="new-password" value={password}
              required={!account} minLength={8} maxLength={128} disabled={saving}
              aria-describedby="user-password-help" onChange={(event) => setPassword(event.target.value)} />
            <small id="user-password-help">
              {account ? "Setting a password signs this user out of existing sessions." : "Share this password securely with the account owner."}
            </small>
          </div>}
        </div>
        {error && <p className="users-error" role="alert">{error}</p>}
        <div className="users-actions">
          <button type="submit" className="users-primary" disabled={saving || !changed}>
            <Icon name={account ? "save" : "add"} size={16} /> {account ? "Save changes" : "Create account"}
          </button>
          <button type="button" onClick={onCancel} disabled={saving}><Icon name="close" size={16} />{" "}<LocaleText>Cancel</LocaleText></button>
        </div>
      </form>
    </section>
  );
}

export function UsersScreen() {
  const { t } = useI18n();
  const palette = useAppTheme().palette;
  const { user } = useAuth();
  const [draftFilters, setDraftFilters] = useState(emptyFilters);
  const [filters, setFilters] = useState(emptyFilters);
  const [page, setPage] = useState(1);
  const [revision, setRevision] = useState(0);
  const [directory, setDirectory] = useState<UserPage>();
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [editor, setEditor] = useState<AdminUser | null>();

  useEffect(() => {
    let active = true;
    void listUsers(filters, page).then((data) => {
      if (active) setDirectory(data);
    }).catch((error: unknown) => {
      if (active) setError(message(error));
    });
    return () => { active = false; };
  }, [filters, page, revision]);

  function load(nextPage: number, nextFilters = filters) {
    setDirectory(undefined);
    setError("");
    setPage(nextPage);
    setFilters(nextFilters);
    setRevision((value) => value + 1);
  }

  function saved(account: AdminUser) {
    setNotice(editor ? `Updated ${account.username}.` : `Created ${account.username}.`);
    setEditor(undefined);
    load(1);
  }

  const theme = {
    "--users-text": palette.text,
    "--users-muted": palette.muted,
    "--users-surface": palette.surface,
    "--users-border": palette.border,
    "--users-action": palette.action,
    "--users-on-action": palette.onAction,
    "--users-error": palette.error,
  } as CSSProperties;

  return (
    <div className="users-screen" style={theme}>
      <style>{styles}</style>
      <div className="users-header">
        <h1><LocaleText>Users</LocaleText></h1>
        <button type="button" className="users-primary" disabled={editor !== undefined}
          onClick={() => { setNotice(""); setEditor(null); }}><Icon name="add" size={17} />{" "}<LocaleText>Add user</LocaleText></button>
      </div>
      <p className="users-notice" role="status">{notice}</p>
      {editor !== undefined && <UserEditor key={editor?.id ?? "new"} account={editor}
        ownId={user?.id} onCancel={() => setEditor(undefined)} onSaved={saved} />}
      <form className="users-card users-filters" aria-label={t("Filter users")}
        onSubmit={(event) => { event.preventDefault(); load(1, draftFilters); }}>
        <div className="users-field">
          <label htmlFor="users-search"><LocaleText>Search users</LocaleText></label>
          <LocalizedInput id="users-search" type="search" placeholder="Username or email" maxLength={254}
            value={draftFilters.search} onChange={(event) => setDraftFilters({ ...draftFilters, search: event.target.value })} />
        </div>
        <div className="users-field">
          <label htmlFor="users-role-filter"><LocaleText>Filter by role</LocaleText></label>
          <select id="users-role-filter" value={draftFilters.role}
            onChange={(event) => setDraftFilters({ ...draftFilters, role: event.target.value as UserFilters["role"] })}>
            <option value=""><LocaleText>All roles</LocaleText></option><RoleOptions />
          </select>
        </div>
        <div className="users-field">
          <label htmlFor="users-status-filter"><LocaleText>Filter by status</LocaleText></label>
          <select id="users-status-filter" value={draftFilters.status}
            onChange={(event) => setDraftFilters({ ...draftFilters, status: event.target.value as UserFilters["status"] })}>
            <option value=""><LocaleText>All statuses</LocaleText></option>
            <option value="true"><LocaleText>Active</LocaleText></option>
            <option value="false"><LocaleText>Inactive</LocaleText></option>
          </select>
        </div>
        <div className="users-actions">
          <button type="submit"><Icon name="filter" size={16} />{" "}<LocaleText>Apply filters</LocaleText></button>
          <button type="button" onClick={() => { setDraftFilters(emptyFilters); load(1, emptyFilters); }}><Icon name="close" size={16} />{" "}<LocaleText>Clear filters</LocaleText></button>
        </div>
      </form>
      {error ? <div className="users-card">
        <p className="users-error" role="alert">{error}</p>
        <button type="button" onClick={() => load(page)}><LocaleText>Retry</LocaleText></button>
      </div> : !directory ? <p role="status"><LocaleText>Loading users…</LocaleText></p> : <>
        <p className="users-count" role="status">
          {directory.count === 0 ? t("No users match these filters.") : t(directory.count === 1 ? "{count} user" : "{count} users", { count: directory.count })}
        </p>
        {directory.results.length > 0 && <div className="am-table-wrap">
          <table className="am-table" role="table" aria-label={t("User accounts")}>
            <thead><tr><th scope="col"><LocaleText>Account</LocaleText></th><th scope="col"><LocaleText>Role</LocaleText></th><th scope="col"><LocaleText>Status</LocaleText></th><th scope="col"><LocaleText>Actions</LocaleText></th></tr></thead>
            <tbody>{directory.results.map((account) => <tr key={account.id}>
              <th scope="row">{account.username}<div className="am-meta">{account.email || "No email"}</div></th>
              <td data-label={t("Role")}>{t(roles[account.role])}</td>
              <td data-label={t("Status")}><span className={`am-badge ${account.is_active ? "am-good" : "am-warn"}`}>
                {account.is_active ? "Active" : "Inactive"}</span>
                {!account.has_usable_password && <div className="am-meta"><LocaleText>Password not set</LocaleText></div>}
              </td>
              <td data-label={t("Actions")}><IconButton name="edit" label={t("Edit {name}", { name: account.username })} palette={palette}
                disabled={editor !== undefined} onPress={() => { setNotice(""); setEditor(account); }} /></td>
            </tr>)}</tbody>
          </table>
        </div>}
        {(directory.previous || directory.next) && <nav className="users-actions" aria-label="User pages">
          <button type="button" onClick={() => load(page - 1)} disabled={!directory.previous}><LocaleText>Previous</LocaleText></button>
          <span>Page {page}</span>
          <button type="button" onClick={() => load(page + 1)} disabled={!directory.next}><LocaleText>Next</LocaleText></button>
        </nav>}
      </>}
    </div>
  );
}

const styles = `
  .users-screen { display: grid; gap: 16px; color: var(--users-text); font-family: system-ui, sans-serif; line-height: 1.45; }
  .users-screen h1, .users-screen h2, .users-screen p { margin: 0; }
  .users-screen h1 { font-size: 1.65rem; }
  .users-screen h2 { font-size: 1.2rem; margin-bottom: 12px; }
  .users-header, .users-actions { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .users-header { justify-content: space-between; }
  .users-card { background: var(--users-surface); border: 1px solid var(--users-border); border-radius: 8px; padding: 14px; }
  .users-fields, .users-filters { display: grid; gap: 12px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 178px), 1fr)); align-items: end; }
  .users-fields { align-items: start; margin-bottom: 14px; }
  .users-field { display: grid; gap: 5px; min-width: 0; }
  .users-screen label { font-weight: 600; }
  .users-screen input, .users-screen select, .users-screen button {
    box-sizing: border-box; min-height: 44px; border: 1px solid var(--users-muted); border-radius: 6px; color: var(--users-text);
    background: var(--users-surface); padding: 7px 10px; font: inherit;
  }
  .users-screen input, .users-screen select { width: 100%; }
  .users-screen input[type="search"] { padding-left: 38px; background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='20' height='20' viewBox='0 0 24 24' fill='none' stroke='%23526875' stroke-width='2' stroke-linecap='round'%3E%3Ccircle cx='11' cy='11' r='8'/%3E%3Cpath d='m21 21-4.3-4.3'/%3E%3C/svg%3E"); background-repeat: no-repeat; background-position: 11px center; }
  .users-screen button { font-weight: 600; cursor: pointer; display: inline-flex; gap: 7px; align-items: center; justify-content: center; }
  .users-screen button:disabled { opacity: .55; cursor: default; }
  .users-screen :focus-visible { outline: 2px solid var(--users-action); outline-offset: 2px; }
  .users-screen .users-primary { color: var(--users-on-action); background: var(--users-action); border-color: var(--users-action); }
  .users-screen small, .users-muted, .users-count, .users-notice { color: var(--users-muted); font-weight: 400; overflow-wrap: anywhere; }
  .users-notice:empty { display: none; }
  .users-screen .users-error { color: var(--users-error); white-space: pre-line; margin-bottom: 10px; }
  .users-list { margin: 0; padding: 0; list-style: none; display: grid; gap: 8px; }
  .users-record { display: grid; align-items: center; gap: 12px; grid-template-columns: minmax(0, 2fr) minmax(0, 1fr) minmax(0, 1fr) auto; overflow-wrap: anywhere; }
  @media(max-width: 650px) { .users-record { grid-template-columns: minmax(0, 1fr) auto; } }
  @media(max-width: 380px) { .users-record { grid-template-columns: minmax(0, 1fr); gap: 6px; } .users-record button { justify-self: start; } }
`;
