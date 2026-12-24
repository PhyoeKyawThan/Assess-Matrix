import { LocaleText, Text } from "@/shared/i18n/localized-text";
import { useEffect, useState } from "react";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { Platform, Pressable, Switch, View } from "react-native";

import type { NotificationPage, Preferences } from "@/shared/api/generated";
import { useWorkspaceSummary } from "@/features/shell/presentation/use-workspace";
import { Icon } from "@/shared/components/icon";
import { PageNavigation } from "@/shared/components/page-navigation";
import { spacing, type Palette } from "@/shared/theme/tokens";

import { inbox, preferences, readNotice, savePreferences } from "../data/inbox-api";
import { enablePush, unregisterPush } from "../data/native-device";

const message = (error: unknown) => error instanceof Error ? error.message : "The request could not be completed.";

function Button({ label, palette, run, disabled = false }: {
  label: string; palette: Palette; run: () => void; disabled?: boolean;
}) {
  const icon = label.includes("read") ? "check" : label.includes("Reload") || label === "Retry" ? "retry" : label === "Next" ? "next" : "back";
  return <Pressable accessibilityRole="button" accessibilityState={{ disabled }} onPress={run} disabled={disabled}
    style={{ minHeight: 46, justifyContent: "center", paddingHorizontal: spacing.md, borderWidth: 1,
      borderColor: palette.border, borderRadius: 12, backgroundColor: palette.surface, opacity: disabled ? 0.5 : 1 }}>
    <View style={{ flexDirection: "row", gap: spacing.xs, alignItems: "center" }}>
      <Icon name={icon} size={16} color={palette.action} /><Text style={{ color: palette.text, fontWeight: "600" }}>{label}</Text>
    </View>
  </Pressable>;
}

export function Inbox() {
  const palette = useAppTheme().palette;
  const [page, setPage] = useState(1);
  const [reload, setReload] = useState(0);
  const [data, setData] = useState<NotificationPage>();
  const { refresh, summary } = useWorkspaceSummary();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let current = true;
    void inbox(page).then((notices) => {
      if (current) setData(notices);
    }).catch((caught: unknown) => { if (current) setError(message(caught)); });
    return () => { current = false; };
  }, [page, reload]);
  async function mark(id?: string) {
    setBusy(true);
    setError("");
    try {
      await readNotice(id);
      refresh();
      setReload((previous) => previous + 1);
    } catch (caught) {
      setError(message(caught));
    } finally {
      setBusy(false);
    }
  }
  return <View style={{ gap: spacing.md }}>
    <Text accessibilityRole="header" style={{ color: palette.text, fontSize: 32, fontWeight: "800", letterSpacing: -0.6 }}><LocaleText>Inbox</LocaleText></Text>
    <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 18, alignItems: "flex-start" }}>
    <View style={{ flexGrow: 2, flexBasis: 460, flexShrink: 1, minWidth: 0, gap: 12 }}>
    {!!error && <>
      <Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text>
      <Button label="Reload inbox" palette={palette} run={() => { setError(""); setReload((n) => n + 1); }} />
    </>}
    {!data && !error && <Text style={{ color: palette.muted }}><LocaleText>Loading notifications…</LocaleText></Text>}
    {data && <>
      <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 10, alignItems: "center", justifyContent: "space-between" }}>
      <Text style={{ color: palette.muted }}>Unread notifications · {summary?.unread_notifications ?? "—"}</Text>
      <Button label="Mark all read" palette={palette} run={() => void mark()} disabled={busy || !data.count || summary?.unread_notifications === 0} />
      </View>
      {data.results.length === 0 && <Text style={{ color: palette.muted }}><LocaleText>No notifications yet.</LocaleText></Text>}
      {data.results.map((notice) => <View key={notice.id} style={{ gap: spacing.sm, padding: spacing.lg,
        borderWidth: 1, borderColor: notice.read ? palette.border : palette.action, borderRadius: 18, backgroundColor: palette.surface }}>
        <View style={{ flexDirection: "row", gap: spacing.sm, alignItems: "center" }}>
          <Icon name="inbox" size={18} color={notice.read ? palette.muted : palette.action} />
          <Text accessibilityRole="header" style={{ color: palette.text, fontWeight: "700", flex: 1 }}>{notice.title}</Text>
        </View>
        <Text style={{ color: palette.text }}>{notice.body}</Text>
        <Text style={{ color: palette.muted }}>{new Date(notice.created_at).toLocaleString(undefined, { timeZone: "Asia/Yangon" })}</Text>
        {!notice.read && <Button label="Mark read" palette={palette} run={() => void mark(notice.id)} disabled={busy} />}
      </View>)}
      {(data.previous || data.next) && <PageNavigation page={page} previous={!!data.previous} next={!!data.next}
        onChange={setPage} disabled={busy} />}
    </>}
    </View>
    <NotificationPreferences />
    </View>
  </View>;
}

export function NotificationPreferences() {
  const { palette } = useAppTheme();
  const [options, setOptions] = useState<Preferences>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [reload, setReload] = useState(0);
  useEffect(() => {
    let current = true;
    void preferences().then((data) => { if (current) setOptions(data); })
      .catch((caught: unknown) => { if (current) setError(message(caught)); });
    return () => { current = false; };
  }, [reload]);
  async function change(key: keyof Preferences, value: boolean) {
    setBusy(true);
    setError("");
    try {
      if (key === "push" && value) await enablePush();
      setOptions(await savePreferences({ [key]: value }));
      if (key === "push" && !value) await unregisterPush();
    } catch (caught) {
      setError(message(caught));
    } finally {
      setBusy(false);
    }
  }
  return <View style={{ flexGrow: 1, flexBasis: 270, flexShrink: 1, minWidth: 0, gap: 14, padding: 18, borderRadius: 18,
    backgroundColor: palette.surface, borderColor: palette.border, borderWidth: 1 }}>
    {!!error && <>
      <Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text>
      <Button label="Retry" palette={palette} run={() => { setError(""); setReload((n) => n + 1); }} />
    </>}
    {!options && !error && <Text>Loading…</Text>}
    {options && <View style={{ gap: 16 }}>
      <Text accessibilityRole="header" style={{ color: palette.text, fontWeight: "700" }}><LocaleText>Notification preferences</LocaleText></Text>
      <View style={{ flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: spacing.md }}>
        <Switch accessibilityLabel="Email notifications" value={options.email} disabled={busy}
          onValueChange={(value) => void change("email", value)} />
        <Text style={{ color: palette.text }}><LocaleText>Email notifications</LocaleText></Text>
      </View>
      {Platform.OS === "android" && <View style={{ flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: spacing.md }}>
        <Switch accessibilityLabel="Android push notifications" value={options.push} disabled={busy}
          onValueChange={(value) => void change("push", value)} />
        <Text style={{ color: palette.text }}><LocaleText>Android push notifications</LocaleText></Text>
        {options.push && <Button label="Register this device" palette={palette} run={() => void change("push", true)} disabled={busy} />}
      </View>}
    </View>}
  </View>;
}
