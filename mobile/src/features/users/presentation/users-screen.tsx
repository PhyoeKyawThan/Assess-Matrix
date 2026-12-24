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

function UserEditor({ account, ownId, fixedRole, onCancel, onSaved }: {
  account: AdminUser | null;
  ownId?: string;
  fixedRole?: AdminUser["role"];
  onCancel: () => void;
  onSaved: (account: AdminUser) => void;
}) {
  const [username, setUsername] = useState(account?.username ?? "");
  const [fullName, setFullName] = useState(account?.name ?? "");
  const [email, setEmail] = useState(account?.email ?? "");
  const [role, setRole] = useState<AdminUser["role"]>(account?.role ?? fixedRole ?? "STUDENT");
  const [active, setActive] = useState(account?.is_active ?? true);
  const [password, setPassword] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const ownAccount = !!account && account.id === ownId;
  const changed = !account || fullName.trim() !== account.name || email.trim() !== account.email || role !== account.role ||
    active !== account.is_active || password.length > 0;

  async function save(event: FormEvent) {
    event.preventDefault();
    if (saving || !changed) return;

    setSaving(true);
    setError("");
    try {
      if (!account) {
        onSaved(await createUser({
          username: username.trim(),
          full_name: fullName.trim(),
          ...(fixedRole ? {} : { email: email.trim() }),
          role,
          password,
        }));
        return;
      }
      const changes: UserPatchWritable = {};
      if (fullName.trim() !== account.name) changes.full_name = fullName.trim();
      if (!fixedRole && email.trim() !== account.email) changes.email = email.trim();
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
    <section className="users-card users-dialog" role="dialog" aria-modal="true" aria-labelledby="user-editor-title">
      <h2 id="user-editor-title">{account ? `Edit ${account.username}` : "Add user"}</h2>
      <form onSubmit={(event) => void save(event)}>
        <div className="users-fields">
          <div className="users-field">
            <label htmlFor="user-full-name"><LocaleText>Full name</LocaleText></label>
            <LocalizedInput id="user-full-name" autoComplete="name" value={fullName} maxLength={301}
              disabled={saving} onChange={(event) => setFullName(event.target.value)} />
          </div>
          <div className="users-field">
            <label htmlFor="user-name"><LocaleText>{fixedRole === "STUDENT" ? "Username / roll number" : "Username"}</LocaleText></label>
            <LocalizedInput id="user-name" autoComplete="off" value={username} required maxLength={150}
              disabled={saving} readOnly={!!account} onChange={(event) => setUsername(event.target.value)} />
          </div>
          {!fixedRole && <div className="users-field">
            <label htmlFor="user-email"><LocaleText>Email</LocaleText></label>
            <LocalizedInput id="user-email" type="email" autoComplete="off" value={email} required maxLength={254}
              disabled={saving} onChange={(event) => setEmail(event.target.value)} />
          </div>}
          {!fixedRole && <div className="users-field">
            <label htmlFor="user-role"><LocaleText>Role</LocaleText></label>
            <select id="user-role" value={role} disabled={saving || ownAccount}
              onChange={(event) => setRole(event.target.value as AdminUser["role"])}>
              <RoleOptions />
            </select>
          </div>}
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

export function UsersScreen({ fixedRole }: { fixedRole?: AdminUser["role"] } = {}) {
  const { t } = useI18n();
  const palette = useAppTheme().palette;
  const { user } = useAuth();
  const scopedEmptyFilters: UserFilters = { ...emptyFilters, role: fixedRole ?? "" };
  const [draftFilters, setDraftFilters] = useState(scopedEmptyFilters);
  const [filters, setFilters] = useState(scopedEmptyFilters);
  const [page, setPage] = useState(1);
  const [revision, setRevision] = useState(0);
  const [directory, setDirectory] = useState<UserPage>();
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [editor, setEditor] = useState<AdminUser | null>();
  const [deactivating, setDeactivating] = useState<AdminUser>();
  const [actionBusy, setActionBusy] = useState(false);

  useEffect(() => {
    let active = true;
    void listUsers({ ...filters, role: fixedRole ?? filters.role }, page).then((data) => {
      if (active) setDirectory(data);
    }).catch((error: unknown) => {
      if (active) setError(message(error));
    });
    return () => { active = false; };
  }, [filters, fixedRole, page, revision]);

  function load(nextPage: number, nextFilters = filters) {
    const scopedFilters: UserFilters = { ...nextFilters, role: fixedRole ?? nextFilters.role };
    setDirectory(undefined);
    setError("");
    setPage(nextPage);
    setFilters(scopedFilters);
    setRevision((value) => value + 1);
  }

  function saved(account: AdminUser) {
    setNotice(editor ? `Updated ${account.username}.` : `Created ${account.username}.`);
    setEditor(undefined);
    load(1);
  }

  async function setAccountActive(account: AdminUser, isActive: boolean) {
    if (actionBusy) return;
    setActionBusy(true);
    setError("");
    try {
      await updateUser(account.id, { is_active: isActive });
      setNotice(t(isActive ? "Activated {name}." : "Deactivated {name}.", { name: account.username }));
      setDeactivating(undefined);
      load(1);
    } catch (caught) {
      setError(message(caught));
    } finally {
      setActionBusy(false);
    }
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
        <div><h1>{t(fixedRole === "STUDENT" ? "Student directory" : "User directory")}</h1>
          <p className="users-muted">{t(fixedRole === "STUDENT" ? "Find student accounts and review their academic history." : "Manage staff access and account setup.")}</p></div>
        <button type="button" className="users-primary" disabled={editor !== undefined}
          onClick={() => { setNotice(""); setEditor(null); }}><Icon name="add" size={17} />{" "}<LocaleText>{fixedRole === "STUDENT" ? "Add student" : "Add user"}</LocaleText></button>
      </div>
      <p className="users-notice" role="status">{notice}</p>
      {editor !== undefined && <div className="users-dialog-backdrop">
        <UserEditor key={editor?.id ?? "new"} account={editor} fixedRole={fixedRole}
          ownId={user?.id} onCancel={() => setEditor(undefined)} onSaved={saved} />
      </div>}
      <form className="users-card users-filters" aria-label={t(fixedRole === "STUDENT" ? "Filter student accounts" : "Filter users")}
        onSubmit={(event) => { event.preventDefault(); load(1, draftFilters); }}>
        <div className="users-field">
          <label htmlFor="users-search"><LocaleText>{fixedRole === "STUDENT" ? "Search by name or username / roll number" : "Search users"}</LocaleText></label>
          <LocalizedInput id="users-search" type="search" placeholder={fixedRole === "STUDENT" ? "Name or username / roll number" : "Username or email"} maxLength={301}
            value={draftFilters.search} onChange={(event) => setDraftFilters({ ...draftFilters, search: event.target.value })} />
        </div>
        <div className="users-field">
          <label htmlFor="users-role-filter"><LocaleText>Filter by role</LocaleText></label>
          {!fixedRole && <select id="users-role-filter" value={draftFilters.role}
            onChange={(event) => setDraftFilters({ ...draftFilters, role: event.target.value as UserFilters["role"] })}>
            <option value=""><LocaleText>All roles</LocaleText></option><RoleOptions />
          </select>}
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
          <button type="button" onClick={() => { setDraftFilters(scopedEmptyFilters); load(1, scopedEmptyFilters); }}><Icon name="close" size={16} />{" "}<LocaleText>Clear filters</LocaleText></button>
        </div>
      </form>
      {error ? <div className="users-card">
        <p className="users-error" role="alert">{error}</p>
        <button type="button" onClick={() => load(page)}><LocaleText>Retry</LocaleText></button>
      </div> : !directory ? <p role="status"><LocaleText>Loading users…</LocaleText></p> : <>
        <p className="users-count" role="status">
          {directory.count === 0 ? t(fixedRole === "STUDENT" ? "No students match these filters." : "No users match these filters.")
            : fixedRole === "STUDENT" ? t(directory.count === 1 ? "{count} student account" : "{count} student accounts", { count: directory.count })
              : t(directory.count === 1 ? "{count} user" : "{count} users", { count: directory.count })}
        </p>
        {directory.results.length > 0 && <div className="am-table-wrap">
          <table className="am-table" role="table" aria-label={t("User accounts")}>
            <thead><tr><th scope="col"><LocaleText>{fixedRole === "STUDENT" ? "Student name and roll number" : "Account"}</LocaleText></th>{!fixedRole && <th scope="col"><LocaleText>Role</LocaleText></th>}<th scope="col"><LocaleText>Status</LocaleText></th><th scope="col"><LocaleText>Actions</LocaleText></th></tr></thead>
            <tbody>{directory.results.map((account) => <tr key={account.id}>
              <th scope="row">{fixedRole === "STUDENT" && account.name ? <>{account.name}<div className="am-meta">{account.username}</div></>
                : <>{account.username}{!fixedRole && <div className="am-meta">{account.email || t("No email")}</div>}</>}</th>
              {!fixedRole && <td data-label={t("Role")}>{t(roles[account.role])}</td>}
              <td data-label={t("Status")}><span className={`am-badge ${account.is_active ? "am-good" : "am-warn"}`}>
                {account.is_active ? "Active" : "Inactive"}</span>
                {!account.has_usable_password && <div className="am-meta"><LocaleText>Password not set</LocaleText></div>}
              </td>
              <td data-label={t("Actions")}><div className="users-actions">
                <IconButton name="edit" label={t("Edit {name}", { name: account.username })} palette={palette}
                  disabled={editor !== undefined || actionBusy} onPress={() => { setNotice(""); setEditor(account); }} />
                {fixedRole === "STUDENT" && <IconButton name={account.is_active ? "delete" : "check"}
                  label={t(account.is_active ? "Deactivate {name}" : "Activate {name}", { name: account.username })}
                  palette={palette} disabled={actionBusy}
                  onPress={() => account.is_active ? setDeactivating(account) : void setAccountActive(account, true)} />}
              </div></td>
            </tr>)}</tbody>
          </table>
        </div>}
        {(directory.previous || directory.next) && <nav className="am-pager" aria-label={t("Result pages")}>
          <button className="am-button" type="button" aria-label={t("Previous page")} onClick={() => load(page - 1)} disabled={!directory.previous}><LocaleText>Previous</LocaleText></button>
          <span className="am-pager-status" role="status" aria-live="polite"><LocaleText>Page</LocaleText> {page}</span>
          <button className="am-button" type="button" aria-label={t("Next page")} onClick={() => load(page + 1)} disabled={!directory.next}><LocaleText>Next</LocaleText></button>
        </nav>}
      </>}
      {deactivating && <div className="users-dialog-backdrop">
        <section className="users-card users-dialog" role="dialog" aria-modal="true" aria-labelledby="deactivate-student-title">
          <h2 id="deactivate-student-title"><LocaleText>Deactivate student account?</LocaleText></h2>
          <p><LocaleText>This prevents sign-in and preserves the student’s enrollment and academic history.</LocaleText></p>
          {error && <p className="users-error" role="alert">{error}</p>}
          <div className="users-actions">
            <button type="button" className="users-primary" disabled={actionBusy}
              onClick={() => void setAccountActive(deactivating, false)}><LocaleText>Deactivate account</LocaleText></button>
            <button type="button" disabled={actionBusy} onClick={() => { setDeactivating(undefined); setError(""); }}><LocaleText>Cancel</LocaleText></button>
          </div>
        </section>
      </div>}
    </div>
  );
}

const styles = `
  .users-screen { display: grid; gap: 20px; min-width: 0; color: var(--users-text); line-height: 1.45; }
  .users-screen h1, .users-screen h2, .users-screen p { margin: 0; }
  .users-screen h1 { letter-spacing: -.035em; line-height: 1.2; margin-bottom: 6px; }
  .users-screen h2 { font-size: 1.2rem; margin-bottom: 12px; }
  .users-header, .users-actions { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .users-header { justify-content: space-between; }
  .users-card { background: var(--users-surface); border: 1px solid var(--users-border); border-radius: 18px; padding: 18px; box-shadow: 0 12px 32px #23352d0d; }
  .users-fields, .users-filters { display: grid; gap: 12px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 178px), 1fr)); align-items: end; }
  .users-fields { align-items: start; margin-bottom: 14px; }
  .users-field { display: grid; gap: 5px; min-width: 0; }
  .users-screen label { font-weight: 600; }
  .users-screen input, .users-screen select, .users-screen button {
    box-sizing: border-box; min-height: 46px; border: 1px solid var(--users-border); border-radius: 11px; color: var(--users-text);
    background: var(--users-surface); padding: 7px 10px; font: inherit;
  }
  .users-screen input, .users-screen select { width: 100%; }
  .users-screen input[type="search"] { padding-left: 38px; background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='20' height='20' viewBox='0 0 24 24' fill='none' stroke='%236c7772' stroke-width='2' stroke-linecap='round'%3E%3Ccircle cx='11' cy='11' r='8'/%3E%3Cpath d='m21 21-4.3-4.3'/%3E%3C/svg%3E"); background-repeat: no-repeat; background-position: 11px center; }
  .users-screen button { font-weight: 600; cursor: pointer; display: inline-flex; gap: 7px; align-items: center; justify-content: center; }
  .users-screen button:disabled { opacity: .55; cursor: default; }
  .users-screen :focus-visible { outline: 2px solid var(--users-action); outline-offset: 2px; }
  .users-screen .users-primary { color: var(--users-on-action); background: var(--users-action); border-color: var(--users-action); }
  .users-screen small, .users-muted, .users-count, .users-notice { color: var(--users-muted); font-weight: 400; overflow-wrap: anywhere; }
  .users-notice:empty { display: none; }
  .users-screen .users-error { color: var(--users-error); white-space: pre-line; margin-bottom: 10px; }
  .users-dialog-backdrop { position: fixed; inset: 0; z-index: 1000; display: grid; place-items: center; padding: 20px; background: #1c2c2a99; }
  .users-dialog { width: min(100%, 560px); max-height: min(88vh, 760px); overflow-y: auto; }
  .users-list { margin: 0; padding: 0; list-style: none; display: grid; gap: 8px; }
  .users-record { display: grid; align-items: center; gap: 12px; grid-template-columns: minmax(0, 2fr) minmax(0, 1fr) minmax(0, 1fr) auto; overflow-wrap: anywhere; }
  @media(max-width: 650px) { .users-record { grid-template-columns: minmax(0, 1fr) auto; } }
  @media(max-width: 380px) { .users-record { grid-template-columns: minmax(0, 1fr); gap: 6px; } .users-record button { justify-self: start; } }
`;
