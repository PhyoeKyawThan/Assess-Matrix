import { useEffect, useState } from "react";
import { Platform, Pressable, Switch, Text, useColorScheme, View } from "react-native";

import type { Dashboard, NotificationPage, Preferences } from "@/shared/api/generated";
import { color, darkColor, spacing, type Palette } from "@/shared/theme/tokens";

import { dashboard, inbox, preferences, readNotice, savePreferences } from "../data/inbox-api";
import { enablePush, unregisterPush } from "../data/native-device";

const message = (error: unknown) => error instanceof Error ? error.message : "The request could not be completed.";

function Button({ label, palette, run, disabled = false }: {
  label: string; palette: Palette; run: () => void; disabled?: boolean;
}) {
  return <Pressable accessibilityRole="button" accessibilityState={{ disabled }} onPress={run} disabled={disabled}
    style={{ minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.sm, borderWidth: 1,
      borderColor: palette.border, borderRadius: 6, opacity: disabled ? 0.5 : 1 }}>
    <Text style={{ color: palette.text }}>{label}</Text>
  </Pressable>;
}

export function Inbox() {
  const palette = useColorScheme() === "dark" ? darkColor : color;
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
    <Text accessibilityRole="header" style={{ color: palette.text, fontSize: 26, fontWeight: "700" }}>Inbox</Text>
    {error && <>
      <Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text>
      <Button label="Reload inbox" palette={palette} run={() => { setError(""); setReload((n) => n + 1); }} />
    </>}
    {!data && !error && <Text style={{ color: palette.muted }}>Loading notifications…</Text>}
    {data && <>
      <Button label="Mark all read" palette={palette} run={() => void mark()} disabled={busy || !data.count} />
      {data.results.length === 0 && <Text style={{ color: palette.muted }}>No notifications yet.</Text>}
      {data.results.map((notice) => <View key={notice.id} style={{ gap: spacing.xs, paddingVertical: spacing.sm,
        borderBottomWidth: 1, borderColor: palette.border }}>
        <Text accessibilityRole="header" style={{ color: palette.text, fontWeight: "700" }}>{notice.title}</Text>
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
      <Text accessibilityRole="header" style={{ color: palette.text, fontWeight: "700" }}>Notification preferences</Text>
      <View style={{ flexDirection: "row", alignItems: "center", gap: spacing.md }}>
        <Switch accessibilityLabel="Email notifications" value={options.email} disabled={busy}
          onValueChange={(value) => void change("email", value)} />
        <Text style={{ color: palette.text }}>Email notifications</Text>
      </View>
      {Platform.OS === "android" && <View style={{ flexDirection: "row", alignItems: "center", gap: spacing.md }}>
        <Switch accessibilityLabel="Android push notifications" value={options.push} disabled={busy}
          onValueChange={(value) => void change("push", value)} />
        <Text style={{ color: palette.text }}>Android push notifications</Text>
        {options.push && <Button label="Register this device" palette={palette} run={() => void change("push", true)} disabled={busy} />}
      </View>}
    </View>}
  </View>;
}

export function OverviewCounts() {
  const palette = useColorScheme() === "dark" ? darkColor : color;
  const [data, setData] = useState<Dashboard>();
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    void dashboard().then((summary) => { if (active) setData(summary); })
      .catch((caught: unknown) => { if (active) setError(message(caught)); });
    return () => { active = false; };
  }, []);
  if (error) return <Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text>;
  if (!data) return <Text style={{ color: palette.muted }}>Loading overview…</Text>;
  return <View style={{ gap: spacing.sm }}>
    <Text style={{ color: palette.text }}>Pending actions: {data.pending_actions}</Text>
    <Text style={{ color: palette.text }}>Unread notifications: {data.unread_notifications}</Text>
  </View>;
}
