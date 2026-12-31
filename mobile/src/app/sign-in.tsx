import { useState } from "react";
import { ActivityIndicator, Image, Pressable, ScrollView, Text, TextInput, useWindowDimensions, View } from "react-native";
import { Picker } from "@react-native-picker/picker";
import { Eye, EyeOff } from "@/shared/components/app-icons";
import { Redirect } from "expo-router";

import { useCurrentAuth } from "@/features/current-api/auth";
import { HOME } from "@/features/current-api/shell";
import type { Role } from "@/features/current-api/types";
import { useAppTheme } from "@/shared/theme/theme-provider";

export default function SignInRoute() {
  const auth = useCurrentAuth();
  const { palette } = useAppTheme();
  const { width } = useWindowDimensions();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [visible, setVisible] = useState(false);
  const [role, setRole] = useState<Role>("administrator");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  if (auth.user) return <Redirect href={(auth.user.password_change_required ? "/change-password" : HOME[auth.user.role]) as never} />;
  async function submit() {
    setBusy(true); setError("");
    try { await auth.login(email.trim(), password, role); }
    catch (caught) { setError(caught instanceof Error ? caught.message : "Sign in could not be completed."); }
    finally { setBusy(false); }
  }
  const inputStyle = { minHeight: 48, borderWidth: 1, borderColor: palette.border, borderRadius: 9, paddingHorizontal: 12, color: palette.text, backgroundColor: palette.surface } as const;
  return <ScrollView contentContainerStyle={{ flexGrow: 1, backgroundColor: palette.background, alignItems: "center", justifyContent: "center", padding: 20 }} keyboardShouldPersistTaps="handled">
    <View style={{ width: "100%", maxWidth: 460, backgroundColor: palette.surface, borderWidth: 1, borderColor: palette.border, borderRadius: 16, padding: width < 400 ? 20 : 28, gap: 14, boxShadow: "0 18px 55px #0c2b471c" }}>
      <View style={{ alignItems: "center", gap: 10, marginBottom: 6 }}>
        <View style={{ width: 64, height: 64, borderRadius: 14, overflow: "hidden", backgroundColor: "white", borderWidth: 2, borderColor: "#eab308" }}><Image source={require("../../assets/logo.png")} style={{ width: 64, height: 64 }} resizeMode="cover" /></View>
        <Text style={{ fontSize: 22, fontWeight: "800", color: palette.text }}>Assess-Matrix</Text>
        <Text style={{ color: palette.muted, textAlign: "center" }}>Academic operations and assessment workspace</Text>
      </View>
      <Text style={{ color: palette.text, fontWeight: "700", marginTop: 4 }}>Email address</Text>
      <TextInput accessibilityLabel="Email address" autoCapitalize="none" autoComplete="email" keyboardType="email-address" value={email} onChangeText={setEmail} placeholder="name@university.edu" placeholderTextColor={palette.muted} style={inputStyle} />
      <Text style={{ color: palette.text, fontWeight: "700" }}>Password</Text>
      <View style={{ ...inputStyle, flexDirection: "row", alignItems: "center" }}><TextInput accessibilityLabel="Password" autoComplete="current-password" secureTextEntry={!visible} value={password} onChangeText={setPassword} onSubmitEditing={() => void submit()} placeholder="Enter your password" placeholderTextColor={palette.muted} style={{ flex: 1, minHeight: 46, color: palette.text }} /><Pressable accessibilityRole="button" accessibilityLabel={visible ? "Hide password" : "Show password"} onPress={() => setVisible(v => !v)} style={{ minWidth: 44, minHeight: 44, alignItems: "center", justifyContent: "center" }}>{visible ? <EyeOff size={20} color={palette.muted} /> : <Eye size={20} color={palette.muted} />}</Pressable></View>
      <Text style={{ color: palette.text, fontWeight: "700" }}>Sign in as</Text>
      <View style={{ borderWidth: 1, borderColor: palette.border, borderRadius: 9, overflow: "hidden", minHeight: 48, justifyContent: "center", paddingHorizontal: 10 }}><Picker accessibilityLabel="Sign in as" selectedValue={role} onValueChange={(value) => setRole(value as Role)} style={{ minHeight: 46, color: palette.text, backgroundColor: palette.surface }}>
        <Picker.Item label="Administrator" value="administrator" /><Picker.Item label="Student Affairs" value="student_affairs" /><Picker.Item label="Lecturer" value="lecturer" /><Picker.Item label="Student" value="student" />
      </Picker></View>
      {error ? <Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text> : null}
      <Pressable accessibilityRole="button" disabled={busy || !email || !password} onPress={() => void submit()} style={{ minHeight: 48, backgroundColor: palette.action, opacity: busy || !email || !password ? 0.58 : 1, borderRadius: 9, alignItems: "center", justifyContent: "center", marginTop: 4 }}>
        {busy ? <ActivityIndicator color={palette.onAction} /> : <Text style={{ color: palette.onAction, fontWeight: "800" }}>Sign in</Text>}
      </Pressable>
      <Text style={{ color: palette.muted, fontSize: 12, textAlign: "center" }}>Forgot password? Contact an administrator. Self-service recovery is not enabled.</Text>
    </View>
  </ScrollView>;
}
