import { LocaleText, Text, TextInput } from "@/shared/i18n/localized-text";
import { useState } from "react";
import { ActivityIndicator, Image, Pressable, StyleSheet, View } from "react-native";
import { Link, Redirect } from "expo-router";

import { useAppTheme } from "@/shared/theme/theme-provider";
import { ThemeToggle } from "@/shared/theme/theme-toggle";
import { LanguageToggle } from "@/shared/i18n/language-toggle";
import { color, darkColor, spacing, touchTarget, type Palette } from "@/shared/theme/tokens";

import { useAuth } from "../application/auth-context";
import { HOME_BY_ROLE } from "../application/routes";

export function SignInScreen() {
  const { colorScheme } = useAppTheme();
  const dark = colorScheme === "dark";
  const styles = dark ? darkStyles : lightStyles;
  const palette = dark ? darkColor : color;
  const auth = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function submit() {
    setSubmitting(true);
    setError("");
    try {
      await auth.login(username, password);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Sign in failed.");
    } finally {
      setSubmitting(false);
    }
  }

  if (auth.user) {
    return <Redirect href={HOME_BY_ROLE[auth.user.role] as never} />;
  }

  return (
    <View style={styles.page}>
      <View style={{ position: "absolute", top: spacing.lg, right: spacing.lg, flexDirection: "row", gap: spacing.sm }}>
        <ThemeToggle />
        <LanguageToggle />
      </View>
      <View style={styles.card}>
        <Image
          accessible={false}
          source={require("../../../../assets/logo.png")}
          style={styles.logo}
          resizeMode="contain"
        />
        <Text style={styles.eyebrow}><LocaleText>University of Computer Studies, Hinthada</LocaleText></Text>
        <Text style={styles.title}><LocaleText>Assess-Matrix</LocaleText></Text>
        <Text style={styles.subtitle}><LocaleText>Assessment-based performance analysis</LocaleText></Text>
        <Text style={styles.label}><LocaleText>Username</LocaleText></Text>
        <TextInput
          accessibilityLabel="Username"
          autoCapitalize="none"
          autoComplete="username"
          onChangeText={setUsername}
          style={styles.input}
          value={username}
        />
        <Text style={styles.label}><LocaleText>Password</LocaleText></Text>
        <TextInput
          accessibilityLabel="Password"
          autoComplete="current-password"
          onChangeText={setPassword}
          onSubmitEditing={submit}
          secureTextEntry
          style={styles.input}
          value={password}
        />
        {error ? (
          <Text accessibilityRole="alert" style={styles.error}>
            {error}
          </Text>
        ) : null}
        <Pressable
          accessibilityRole="button"
          disabled={submitting || !username || !password}
          onPress={submit}
          style={({ pressed }) => [
            styles.button,
            pressed && styles.buttonPressed,
            (submitting || !username || !password) && styles.buttonDisabled,
          ]}
        >
          {submitting ? (
            <ActivityIndicator color={palette.onAction} />
          ) : (
            <Text style={styles.buttonText}><LocaleText>Sign in</LocaleText></Text>
          )}
        </Pressable>
        <Link href={"/reset-password" as never} asChild>
          <Pressable accessibilityRole="link" style={styles.resetLink}>
            <Text style={styles.resetLabel}><LocaleText>Forgot password?</LocaleText></Text>
          </Pressable>
        </Link>
      </View>
    </View>
  );
}

const createStyles = (color: Palette) => StyleSheet.create({
  logo: { width: 86, height: 86, marginBottom: spacing.md },
  page: {
    alignItems: "center",
    backgroundColor: color.background,
    flex: 1,
    justifyContent: "center",
    padding: spacing.lg,
  },
  card: {
    backgroundColor: color.surface,
    borderColor: color.border,
    borderRadius: 12,
    borderWidth: 1,
    maxWidth: 440,
    padding: spacing.xl,
    width: "100%",
  },
  eyebrow: { color: color.action, fontSize: 13, fontWeight: "700" },
  title: { color: color.text, fontSize: 30, fontWeight: "700", marginTop: spacing.sm },
  subtitle: { color: color.muted, fontSize: 16, marginBottom: spacing.xl, marginTop: spacing.xs },
  label: { color: color.text, fontSize: 14, fontWeight: "600", marginBottom: spacing.xs },
  input: {
    borderColor: color.border,
    borderRadius: 8,
    borderWidth: 1,
    color: color.text,
    marginBottom: spacing.lg,
    minHeight: touchTarget,
    paddingHorizontal: spacing.md,
  },
  error: { color: color.error, marginBottom: spacing.md },
  button: {
    alignItems: "center",
    backgroundColor: color.action,
    borderRadius: 8,
    justifyContent: "center",
    minHeight: touchTarget,
  },
  buttonDisabled: { opacity: 0.5 },
  buttonPressed: { opacity: 0.8 },
  buttonText: { color: color.onAction, fontSize: 16, fontWeight: "700" },
  resetLink: { minHeight: touchTarget, marginTop: spacing.sm, justifyContent: "center" },
  resetLabel: { color: color.action },
});
const lightStyles = createStyles(color);
const darkStyles = createStyles(darkColor);
