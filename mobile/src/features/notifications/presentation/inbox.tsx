import { LocaleText, Text } from "@/shared/i18n/localized-text";
import { useEffect, useState } from "react";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { Platform, Pressable, Switch, View } from "react-native";

import type { Dashboard, NotificationPage, Preferences } from "@/shared/api/generated";
import { Icon } from "@/shared/components/icon";
import { spacing, type Palette } from "@/shared/theme/tokens";

import { dashboard, inbox, preferences, readNotice, savePreferences } from "../data/inbox-api";
import { enablePush, unregisterPush } from "../data/native-device";

const message = (error: unknown) => error instanceof Error ? error.message : "The request could not be completed.";

function Button({ label, palette, run, disabled = false }: {
  label: string; palette: Palette; run: () => void; disabled?: boolean;
}) {
  const icon = label.includes("read") ? "check" : label.includes("Reload") ? "retry" : label === "Next" ? "next" : "back";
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
  const [options, setOptions] = useState<Preferences>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let current = true;
    void Promise.all([inbox(page), preferences()]).then(([notices, settings]) => {
      if (current) { setData(notices); setOptions(settings); }
    }).catch((caught: unknown) => { if (current) setError(message(caught)); });
    return () => { current = false; };
  }, [page, reload]);
  async function mark(id?: string) {
    setBusy(true);
    setError("");
    try {
      await readNotice(id);
      setReload((previous) => previous + 1);
    } catch (caught) {
      setError(message(caught));
    } finally {
      setBusy(false);
    }
  }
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
  return <View style={{ gap: spacing.md }}>
    <Text accessibilityRole="header" style={{ color: palette.text, fontSize: 26, fontWeight: "700" }}><LocaleText>Inbox</LocaleText></Text>
    {error && <>
      <Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text>
      <Button label="Reload inbox" palette={palette} run={() => { setError(""); setReload((n) => n + 1); }} />
    </>}
    {!data && !error && <Text style={{ color: palette.muted }}><LocaleText>Loading notifications…</LocaleText></Text>}
    {data && <>
      <Button label="Mark all read" palette={palette} run={() => void mark()} disabled={busy || !data.count} />
      {data.results.length === 0 && <Text style={{ color: palette.muted }}><LocaleText>No notifications yet.</LocaleText></Text>}
      {data.results.map((notice) => <View key={notice.id} style={{ gap: spacing.sm, padding: spacing.lg,
        borderWidth: 1, borderColor: palette.border, borderRadius: 14, backgroundColor: palette.surface }}>
        <View style={{ flexDirection: "row", gap: spacing.sm, alignItems: "center" }}>
          <Icon name="inbox" size={18} color={notice.read ? palette.muted : palette.action} />
          <Text accessibilityRole="header" style={{ color: palette.text, fontWeight: "700", flex: 1 }}>{notice.title}</Text>
        </View>
        <Text style={{ color: palette.text }}>{notice.body}</Text>
        <Text style={{ color: palette.muted }}>{new Date(notice.created_at).toLocaleString(undefined, { timeZone: "Asia/Yangon" })}</Text>
        {!notice.read && <Button label="Mark read" palette={palette} run={() => void mark(notice.id)} disabled={busy} />}
      </View>)}
      {(data.previous || data.next) && <View style={{ flexDirection: "row", gap: spacing.sm }}>
        <Button label="Previous" palette={palette} run={() => setPage(page - 1)} disabled={!data.previous || busy} />
        <Button label="Next" palette={palette} run={() => setPage(page + 1)} disabled={!data.next || busy} />
      </View>}
    </>}
    {options && <View style={{ gap: spacing.sm }}>
      <Text accessibilityRole="header" style={{ color: palette.text, fontWeight: "700" }}><LocaleText>Notification preferences</LocaleText></Text>
      <View style={{ flexDirection: "row", alignItems: "center", gap: spacing.md }}>
        <Switch accessibilityLabel="Email notifications" value={options.email} disabled={busy}
          onValueChange={(value) => void change("email", value)} />
        <Text style={{ color: palette.text }}><LocaleText>Email notifications</LocaleText></Text>
      </View>
      {Platform.OS === "android" && <View style={{ flexDirection: "row", alignItems: "center", gap: spacing.md }}>
        <Switch accessibilityLabel="Android push notifications" value={options.push} disabled={busy}
          onValueChange={(value) => void change("push", value)} />
        <Text style={{ color: palette.text }}><LocaleText>Android push notifications</LocaleText></Text>
        {options.push && <Button label="Register this device" palette={palette} run={() => void change("push", true)} disabled={busy} />}
      </View>}
    </View>}
  </View>;
}

export function OverviewCounts() {
  const palette = useAppTheme().palette;
  const [data, setData] = useState<Dashboard>();
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    void dashboard().then((summary) => { if (active) setData(summary); })
      .catch((caught: unknown) => { if (active) setError(message(caught)); });
    return () => { active = false; };
  }, []);
  if (error) return <Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text>;
  if (!data) return <Text style={{ color: palette.muted }}><LocaleText>Loading overview…</LocaleText></Text>;
  return <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.md }}>
    <View style={{ flex: 1, minWidth: 190, gap: spacing.sm, padding: spacing.lg, borderWidth: 1,
      borderColor: palette.border, borderRadius: 14, backgroundColor: palette.surface }}>
      <Icon name="tasks" size={20} color={palette.action} />
      <Text style={{ color: palette.muted, fontWeight: "600" }}><LocaleText>Pending actions</LocaleText></Text>
      <Text style={{ color: palette.text, fontSize: 25, fontWeight: "700" }}>{data.pending_actions}</Text>
    </View>
    <View style={{ flex: 1, minWidth: 190, gap: spacing.sm, padding: spacing.lg, borderWidth: 1,
      borderColor: palette.border, borderRadius: 14, backgroundColor: palette.surface }}>
      <Icon name="inbox" size={20} color={palette.action} />
      <Text style={{ color: palette.muted, fontWeight: "600" }}><LocaleText>Unread notifications</LocaleText></Text>
      <Text style={{ color: palette.text, fontSize: 25, fontWeight: "700" }}>{data.unread_notifications}</Text>
    </View>
  </View>;
}
