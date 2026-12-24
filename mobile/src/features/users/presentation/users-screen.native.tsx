import { useCallback, useEffect, useState } from "react";
import { FlatList, Modal, Pressable, ScrollView, StyleSheet, View } from "react-native";
import { Picker } from "@react-native-picker/picker";

import { createUser, listUsers, updateUser, type UserFilters } from "../data/users-api";
import { useAuth } from "@/features/auth/application/auth-context";
import type { AdminUser, UserPage, UserPatchWritable } from "@/shared/api/generated";
import { Icon } from "@/shared/components/icon";
import { PageNavigation } from "@/shared/components/page-navigation";
import { Text, TextInput } from "@/shared/i18n/localized-text";
import { useI18n } from "@/shared/i18n/i18n-provider";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { spacing } from "@/shared/theme/tokens";

const roles: AdminUser["role"][] = ["ADMIN", "LECTURER", "STUDENT_AFFAIRS", "STUDENT"];
const roleLabel: Record<AdminUser["role"], string> = {
  ADMIN: "Administrator", LECTURER: "Lecturer", STUDENT_AFFAIRS: "Student Affairs", STUDENT: "Student",
};
const empty: UserFilters = { search: "", role: "", status: "" };
const errorMessage = (error: unknown) => error instanceof Error ? error.message : "The request could not be completed.";

export function UsersScreen({ fixedRole }: { fixedRole?: AdminUser["role"] } = {}) {
  const { palette } = useAppTheme();
  const { t } = useI18n();
  const { user } = useAuth();
  const scopedEmpty: UserFilters = { ...empty, role: fixedRole ?? "" };
  const [draft, setDraft] = useState(scopedEmpty);
  const [filters, setFilters] = useState(scopedEmpty);
  const [page, setPage] = useState(1);
  const [revision, setRevision] = useState(0);
  const [data, setData] = useState<UserPage>();
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [editing, setEditing] = useState<AdminUser | null | undefined>();
  const [saving, setSaving] = useState(false);
  const [deactivating, setDeactivating] = useState<AdminUser>();

  useEffect(() => {
    let active = true;
    void listUsers({ ...filters, role: fixedRole ?? filters.role }, page).then((result) => { if (active) setData(result); })
      .catch((caught: unknown) => { if (active) setError(errorMessage(caught)); });
    return () => { active = false; };
  }, [filters, fixedRole, page, revision]);

  const refresh = useCallback(() => { setError(""); setData(undefined); setRevision((value) => value + 1); }, []);
  async function save(form: { username: string; fullName: string; email: string; role: AdminUser["role"]; active: boolean; password: string }) {
    if (editing === undefined || saving) return;
    setSaving(true); setError("");
    try {
      if (editing === null) {
        await createUser({
          username: form.username.trim(),
          full_name: form.fullName.trim(),
          ...(fixedRole ? {} : { email: form.email.trim() }),
          role: form.role,
          password: form.password,
        });
        setNotice("Account created.");
      } else {
        const patch: UserPatchWritable = {};
        if (form.fullName.trim() !== editing.name) patch.full_name = form.fullName.trim();
        if (!fixedRole && form.email.trim() !== editing.email) patch.email = form.email.trim();
        if (form.role !== editing.role) patch.role = form.role;
        if (form.active !== editing.is_active) patch.is_active = form.active;
        if (form.password) patch.password = form.password;
        await updateUser(editing.id, patch);
        setNotice("Account updated.");
      }
      setEditing(undefined); setPage(1); setData(undefined); refresh();
    } catch (caught) { setError(errorMessage(caught)); }
    finally { setSaving(false); }
  }

  async function setAccountActive(account: AdminUser, active: boolean) {
    if (saving) return;
    setSaving(true);
    setError("");
    try {
      await updateUser(account.id, { is_active: active });
      setNotice(t(active ? "Activated {name}." : "Deactivated {name}.", { name: account.username }));
      setDeactivating(undefined);
      setPage(1);
      setData(undefined);
      refresh();
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setSaving(false);
    }
  }

  const styles = makeStyles(palette);
  return <View style={styles.page}>
    <View style={styles.headingRow}>
      <View style={styles.headingIcon}><Icon name="users" size={22} color={palette.action} /></View>
      <View style={{ flex: 1 }}><Text style={styles.title}>{t(fixedRole === "STUDENT" ? "Students" : "Users")}</Text><Text style={styles.muted}>{t(fixedRole === "STUDENT" ? "Manage student profiles and access" : "Manage role-based accounts")}</Text></View>
      <Pressable accessibilityRole="button" style={styles.primaryButton} onPress={() => { setError(""); setEditing(null); }}>
        <Icon name="add" color={palette.onAction} /><Text style={styles.primaryText}>{t(fixedRole === "STUDENT" ? "Add student" : "Add user")}</Text>
      </Pressable>
    </View>
    {!!notice && <Text accessibilityRole="alert" style={styles.notice}>{notice}</Text>}
    <View style={styles.card}>
      <Text style={styles.sectionTitle}>{t(fixedRole === "STUDENT" ? "Filter student accounts" : "Filter accounts")}</Text>
      <TextInput style={styles.input} placeholder={t(fixedRole === "STUDENT" ? "Name or username / roll number" : "Username or email")} value={draft.search} maxLength={301}
        onChangeText={(search) => setDraft({ ...draft, search })} />
      {!fixedRole && <Picker selectedValue={draft.role} onValueChange={(role) => setDraft({ ...draft, role })} style={styles.picker}>
        <Picker.Item label={t("All roles")} value="" />{roles.map((role) => <Picker.Item key={role} label={t(roleLabel[role])} value={role} />)}
      </Picker>}
      <Picker selectedValue={draft.status} onValueChange={(status) => setDraft({ ...draft, status })} style={styles.picker}>
        <Picker.Item label={t("All statuses")} value="" /><Picker.Item label={t("Active")} value="true" /><Picker.Item label={t("Inactive")} value="false" />
      </Picker>
      <View style={styles.actionRow}>
        <Pressable style={styles.primaryButton} onPress={() => { setError(""); setPage(1); setFilters(draft); setData(undefined); }}>
          <Icon name="filter" color={palette.onAction} /><Text style={styles.primaryText}>Apply filters</Text>
        </Pressable>
        <Pressable style={styles.secondaryButton} onPress={() => { setError(""); setDraft(scopedEmpty); setFilters(scopedEmpty); setPage(1); setData(undefined); }}>
          <Text style={styles.secondaryText}>Clear</Text>
        </Pressable>
      </View>
    </View>
    {!!error && <View style={styles.errorCard}><Text style={styles.error}>{error}</Text><Pressable onPress={refresh}><Text style={styles.link}>Retry</Text></Pressable></View>}
    {!data && !error ? <Text style={styles.muted}>Loading users…</Text> : null}
    {data && <>
      <Text style={styles.muted}>{fixedRole === "STUDENT"
        ? t(data.count === 1 ? "{count} student account" : "{count} student accounts", { count: data.count })
        : t(data.count === 1 ? "{count} user" : "{count} users", { count: data.count })}</Text>
      <FlatList data={data.results} keyExtractor={(item) => item.id} contentContainerStyle={{ gap: spacing.sm, paddingBottom: spacing.xl }}
        renderItem={({ item }) => <View style={styles.userCard}>
          <View style={styles.userTop}><View style={{ flex: 1 }}>{fixedRole === "STUDENT" && item.name
            ? <><Text style={styles.userName}>{item.name}</Text><Text style={styles.muted}>{item.username}</Text></>
            : <Text style={styles.userName}>{item.username}</Text>}
            {!fixedRole && <Text style={styles.muted}>{item.email || t("No email")}</Text>}</View>
            <View style={styles.actionRow}>
              <Pressable accessibilityRole="button" accessibilityLabel={`Edit ${item.username}`} style={styles.iconButton} onPress={() => setEditing(item)}>
                <Icon name="edit" color={palette.action} /></Pressable>
              {fixedRole === "STUDENT" && <Pressable accessibilityRole="button"
                accessibilityLabel={item.is_active ? `Deactivate ${item.username}` : `Activate ${item.username}`}
                style={styles.iconButton} onPress={() => item.is_active ? setDeactivating(item) : void setAccountActive(item, true)}>
                <Icon name={item.is_active ? "delete" : "check"} color={item.is_active ? palette.error : palette.success} />
              </Pressable>}
            </View></View>
          <View style={styles.badges}>{!fixedRole && <Text style={styles.roleBadge}>{t(roleLabel[item.role])}</Text>}
            <Text style={[styles.statusBadge, item.is_active ? styles.active : styles.inactive]}>{item.is_active ? "Active" : "Inactive"}</Text></View>
          {!item.has_usable_password && <Text style={styles.warning}>Password not set</Text>}
        </View>} ListEmptyComponent={<View style={styles.card}><Text style={styles.muted}>{t(fixedRole === "STUDENT" ? "No students match these filters." : "No users match these filters.")}</Text></View>} />
      {(data.previous || data.next) && <PageNavigation page={page} previous={!!data.previous} next={!!data.next}
        onChange={(value) => { setError(""); setPage(value); setData(undefined); }} />}
    </>}
    <UserEditor key={editing?.id ?? "new"} visible={editing !== undefined} account={editing ?? null} fixedRole={fixedRole} ownId={user?.id} saving={saving} error={error}
      onClose={() => { setEditing(undefined); setError(""); }} onSave={save} />
    <Modal visible={!!deactivating} transparent animationType="fade" onRequestClose={() => setDeactivating(undefined)}>
      <View style={{ flex: 1, justifyContent: "center", padding: spacing.lg, backgroundColor: "#0008" }}>
        <View style={styles.modal}>
          <Text style={styles.sectionTitle}>{t("Deactivate student account?")}</Text>
          <Text style={styles.muted}>{t("This prevents sign-in and preserves the student’s enrollment and academic history.")}</Text>
          {!!error && <Text accessibilityRole="alert" style={styles.error}>{error}</Text>}
          <View style={styles.actionRow}>
            <Pressable disabled={saving} style={styles.primaryButton} onPress={() => deactivating && void setAccountActive(deactivating, false)}>
              <Text style={styles.primaryText}>{t("Deactivate account")}</Text>
            </Pressable>
            <Pressable disabled={saving} style={styles.secondaryButton} onPress={() => { setDeactivating(undefined); setError(""); }}>
              <Text style={styles.secondaryText}>Cancel</Text>
            </Pressable>
          </View>
        </View>
      </View>
    </Modal>
  </View>;
}

function UserEditor({ visible, account, fixedRole, ownId, saving, error, onClose, onSave }: {
  visible: boolean; account: AdminUser | null; fixedRole?: AdminUser["role"]; ownId?: string; saving: boolean; error: string;
  onClose: () => void; onSave: (value: { username: string; fullName: string; email: string; role: AdminUser["role"]; active: boolean; password: string }) => void;
}) {
  const { palette } = useAppTheme();
  const { t } = useI18n();
  const [username, setUsername] = useState(account?.username ?? ""); const [email, setEmail] = useState(account?.email ?? "");
  const [fullName, setFullName] = useState(account?.name ?? "");
  const [role, setRole] = useState<AdminUser["role"]>(account?.role ?? fixedRole ?? "STUDENT"); const [active, setActive] = useState(account?.is_active ?? true); const [password, setPassword] = useState("");
  const own = account?.id === ownId;
  return <Modal visible={visible} transparent animationType="slide" onRequestClose={onClose}>
    <View style={{ flex: 1, justifyContent: "flex-end", backgroundColor: "#0008" }}><ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ flexGrow: 1, justifyContent: "flex-end" }}>
      <View style={makeStyles(palette).modal}>
        <View style={makeStyles(palette).headingRow}><Text style={makeStyles(palette).sectionTitle}>{account ? `Edit ${account.username}` : "Add user"}</Text>
          <Pressable accessibilityRole="button" accessibilityLabel="Close" onPress={onClose}><Icon name="close" color={palette.muted} /></Pressable></View>
        <Text style={makeStyles(palette).label}>{t(fixedRole === "STUDENT" ? "Username / roll number" : "Username")}</Text>
        <TextInput style={makeStyles(palette).input} value={username} editable={!account && !saving} autoCapitalize="none" onChangeText={setUsername} />
        <Text style={makeStyles(palette).label}>{t("Full name")}</Text>
        <TextInput style={makeStyles(palette).input} value={fullName} editable={!saving} maxLength={301} autoComplete="name" onChangeText={setFullName} />
        {!fixedRole && <><Text style={makeStyles(palette).label}>{t("Email")}</Text>
          <TextInput style={makeStyles(palette).input} value={email} keyboardType="email-address" autoCapitalize="none" maxLength={254} onChangeText={setEmail} /></>}
        {!fixedRole && <><Text style={makeStyles(palette).label}>Role</Text><Picker enabled={!own && !saving} selectedValue={role} onValueChange={setRole} style={makeStyles(palette).picker}>{roles.map((r) => <Picker.Item key={r} label={t(roleLabel[r])} value={r} />)}</Picker></>}
        {account && <><Text style={makeStyles(palette).label}>Account status</Text><Picker enabled={!own && !saving} selectedValue={active} onValueChange={setActive} style={makeStyles(palette).picker}><Picker.Item label={t("Active")} value={true} /><Picker.Item label={t("Inactive")} value={false} /></Picker></>}
        <Text style={makeStyles(palette).label}>{account ? "New password (optional)" : "Initial password"}</Text>
        <TextInput style={makeStyles(palette).input} secureTextEntry value={password} maxLength={128} onChangeText={setPassword} placeholder="At least 8 characters" />
        {account && <Text style={makeStyles(palette).muted}>Changing the password signs out existing sessions.</Text>}
        {!!error && <Text accessibilityRole="alert" style={makeStyles(palette).error}>{error}</Text>}
        <View style={makeStyles(palette).actionRow}><Pressable disabled={saving || (!fixedRole && !email.trim()) || (!account && (!username.trim() || password.length < 8)) || (!!account && password.length > 0 && password.length < 8)} style={makeStyles(palette).primaryButton}
          onPress={() => onSave({ username, fullName, email, role, active, password })}><Text style={makeStyles(palette).primaryText}>{saving ? "Saving…" : account ? "Save changes" : "Create account"}</Text></Pressable>
          <Pressable style={makeStyles(palette).secondaryButton} onPress={onClose}><Text style={makeStyles(palette).secondaryText}>Cancel</Text></Pressable></View>
      </View>
    </ScrollView></View>
  </Modal>;
}

function makeStyles(p: ReturnType<typeof useAppTheme>["palette"]) {
  return StyleSheet.create({
    page: { flex: 1, gap: spacing.md, backgroundColor: p.background },
    headingRow: { flexDirection: "row", alignItems: "center", gap: spacing.md },
    headingIcon: { width: 44, height: 44, borderRadius: 14, alignItems: "center", justifyContent: "center", backgroundColor: p.brandTint },
    title: { color: p.text, fontSize: 24, fontWeight: "800" },
    sectionTitle: { flex: 1, color: p.text, fontSize: 18, fontWeight: "700" },
    muted: { color: p.muted, fontSize: 14 },
    card: { padding: spacing.md, gap: spacing.sm, borderWidth: 1, borderColor: p.border, borderRadius: 18, backgroundColor: p.surface },
    userCard: { padding: spacing.md, gap: spacing.sm, borderWidth: 1, borderColor: p.border, borderRadius: 18, backgroundColor: p.surface },
    userTop: { flexDirection: "row", alignItems: "center", gap: spacing.md },
    userName: { color: p.text, fontSize: 16, fontWeight: "700" },
    input: { minHeight: 46, paddingHorizontal: spacing.md, borderWidth: 1, borderColor: p.border, borderRadius: 11, color: p.text, backgroundColor: p.surface },
    picker: { color: p.text, backgroundColor: p.surface },
    actionRow: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: spacing.sm },
    primaryButton: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: 11, backgroundColor: p.action, flexDirection: "row", alignItems: "center", justifyContent: "center", gap: spacing.xs },
    primaryText: { color: p.onAction, fontWeight: "700" },
    secondaryButton: { minHeight: 44, paddingHorizontal: spacing.md, borderWidth: 1, borderColor: p.border, borderRadius: 11, alignItems: "center", justifyContent: "center", backgroundColor: p.surface },
    secondaryText: { color: p.text, fontWeight: "600" },
    iconButton: { minWidth: 44, minHeight: 44, alignItems: "center", justifyContent: "center", borderWidth: 1, borderColor: p.border, borderRadius: 11, backgroundColor: p.surface },
    badges: { flexDirection: "row", gap: spacing.sm },
    roleBadge: { color: p.action, backgroundColor: p.brandTint, overflow: "hidden", borderRadius: 30, paddingHorizontal: spacing.sm, paddingVertical: spacing.xs, fontWeight: "700" },
    statusBadge: { overflow: "hidden", borderRadius: 30, paddingHorizontal: spacing.sm, paddingVertical: spacing.xs, fontWeight: "700" },
    active: { color: p.success, backgroundColor: p.brandTint },
    inactive: { color: p.warning, backgroundColor: p.warning + "22" },
    warning: { color: p.warning },
    notice: { color: p.success },
    errorCard: { padding: spacing.md, borderWidth: 1, borderColor: p.error, borderRadius: 12 },
    error: { color: p.error, marginVertical: spacing.sm },
    link: { color: p.action, fontWeight: "700" },
    label: { color: p.text, fontWeight: "600", marginTop: spacing.sm },
    disabled: { opacity: 0.45 },
    modal: { gap: spacing.sm, padding: spacing.lg, borderTopLeftRadius: 22, borderTopRightRadius: 22, backgroundColor: p.surface },
  });
}
