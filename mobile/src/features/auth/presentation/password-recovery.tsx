import { LocaleText, Text, TextInput } from "@/shared/i18n/localized-text";
import { Link } from "expo-router";
import { useEffect, useState } from "react";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { Pressable, View } from "react-native";

import { apiFetch, initializeCsrf, readJson } from "@/shared/api/client";
import { spacing } from "@/shared/theme/tokens";
import { ThemeToggle } from "@/shared/theme/theme-toggle";
import { LanguageToggle } from "@/shared/i18n/language-toggle";

export function PasswordRecovery() {
  const palette = useAppTheme().palette;
  const [token, setToken] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (typeof window === "undefined") return;
    const value = new URLSearchParams(window.location.hash.slice(1)).get("token");
    if (!value) return;
    const afterHydration = setTimeout(() => {
      setToken(value);
      window.history.replaceState(window.history.state, "", window.location.pathname);
    }, 0);
    return () => clearTimeout(afterHydration);
  }, []);
  async function submit() {
    setBusy(true);
    setError("");
    try {
      await initializeCsrf();
      const response = await apiFetch(token ? "/auth/password-reset/confirm/" : "/auth/password-reset/", {
        method: "POST", body: JSON.stringify(token ? { token, password } : { email: email.trim() }),
      });
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        const issues = Object.values(data.fields ?? {}).flat().join(" ");
        if (issues) throw new Error(issues);
        await readJson(response);
      }
      setStatus(token ? "Password updated. Sign in with your new password." : "If the account is eligible, a password reset link will be sent.");
      setPassword("");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "The request could not be completed.");
    } finally {
      setBusy(false);
    }
  }
  const field = { borderWidth: 1, borderColor: palette.border, minHeight: 44, borderRadius: 6, padding: spacing.sm, color: palette.text };
  const disabled = busy || !(token ? password : email.trim());
  const label = token ? "Save new password" : "Send reset link";
  return <View style={{ flex: 1, justifyContent: "center", alignItems: "center", padding: spacing.lg, backgroundColor: palette.background }}>
    <View style={{ position: "absolute", top: spacing.lg, right: spacing.lg, flexDirection: "row", gap: spacing.sm }}>
      <ThemeToggle />
      <LanguageToggle />
    </View>
    <View style={{ width: "100%", maxWidth: 440, padding: spacing.lg, gap: spacing.md, borderColor: palette.border,
      borderWidth: 1, borderRadius: 12, backgroundColor: palette.surface }}>
      <Text accessibilityRole="header" style={{ color: palette.text, fontSize: 25, fontWeight: "700" }}><LocaleText>Reset password</LocaleText></Text>
      {status ? <Text accessibilityLiveRegion="polite" style={{ color: palette.text }}>{status}</Text> : <>
        {token ? <TextInput accessibilityLabel="New password" autoComplete="new-password" secureTextEntry
          placeholder="New password" placeholderTextColor={palette.muted} maxLength={128} style={field}
          value={password} onChangeText={setPassword} editable={!busy} /> :
          <TextInput accessibilityLabel="University account email" autoComplete="email" keyboardType="email-address"
            autoCapitalize="none" placeholder="University account email" placeholderTextColor={palette.muted} maxLength={254}
            style={field} value={email} onChangeText={setEmail} editable={!busy} />}
        <Pressable accessibilityRole="button" accessibilityState={{ disabled }} disabled={disabled} onPress={() => void submit()}
          style={{ minHeight: 44, padding: spacing.sm, justifyContent: "center", alignItems: "center", borderRadius: 6,
            backgroundColor: palette.action, opacity: disabled ? 0.5 : 1 }}>
          <Text style={{ color: palette.onAction, fontWeight: "700" }}>{busy ? "Please wait…" : label}</Text>
        </Pressable>
      </>}
      {error && <Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text>}
      <Link href="/sign-in" asChild>
        <Pressable accessibilityRole="link" style={{ minHeight: 44, justifyContent: "center" }}>
          <Text style={{ color: palette.action }}><LocaleText>Back to sign in</LocaleText></Text>
        </Pressable>
      </Link>
    </View>
  </View>;
}
