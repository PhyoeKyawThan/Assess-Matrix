import { useState } from "react";
import { ActivityIndicator, Pressable, Text, TextInput, View } from "react-native";
import { Redirect, router } from "expo-router";

import { useCurrentAuth } from "@/features/current-api/auth";
import { HOME } from "@/features/current-api/shell";
import { useAppTheme } from "@/shared/theme/theme-provider";

export default function ChangePasswordRoute() {
  const auth = useCurrentAuth();
  const { palette } = useAppTheme();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  if (!auth.loading && !auth.user) return <Redirect href="/sign-in" />;
  if (auth.user && !auth.user.password_change_required) return <Redirect href={HOME[auth.user.role] as never} />;
  const field = { minHeight: 48, borderWidth: 1, borderColor: palette.border, borderRadius: 9, paddingHorizontal: 12, color: palette.text, backgroundColor: palette.surface } as const;
  async function save() {
    setBusy(true); setError("");
    try { await auth.changePassword(current, next); router.replace((auth.user ? HOME[auth.user.role] : "/") as never); }
    catch (caught) { setError(caught instanceof Error ? caught.message : "Password could not be changed."); }
    finally { setBusy(false); }
  }
  return <View style={{ flex: 1, backgroundColor: palette.background, alignItems: "center", justifyContent: "center", padding: 20 }}>
    <View style={{ width: "100%", maxWidth: 460, backgroundColor: palette.surface, borderWidth: 1, borderColor: palette.border, borderRadius: 16, padding: 26, gap: 14 }}>
      <Text style={{ color: palette.action, fontSize: 11, fontWeight: "800", letterSpacing: 1 }}>ACCOUNT SECURITY</Text>
      <Text accessibilityRole="header" style={{ fontSize: 26, color: palette.text, fontWeight: "800" }}>Change your password</Text>
      <Text style={{ color: palette.muted, lineHeight: 21 }}>Your account was created through an academic import. Set a new password to continue.</Text>
      <Text style={{ color: palette.text, fontWeight: "700" }}>Current password</Text><TextInput secureTextEntry value={current} onChangeText={setCurrent} style={field} />
      <Text style={{ color: palette.text, fontWeight: "700" }}>New password</Text><TextInput secureTextEntry value={next} onChangeText={setNext} style={field} />
      {error ? <Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text> : null}
      <Pressable disabled={busy || !current || !next} onPress={() => void save()} style={{ minHeight: 48, backgroundColor: palette.action, opacity: busy || !current || !next ? 0.55 : 1, borderRadius: 9, alignItems: "center", justifyContent: "center" }}>{busy ? <ActivityIndicator color={palette.onAction} /> : <Text style={{ color: palette.onAction, fontWeight: "800" }}>Update password</Text>}</Pressable>
    </View>
  </View>;
}
