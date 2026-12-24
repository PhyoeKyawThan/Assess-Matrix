import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { SafeAreaProvider } from "react-native-safe-area-context";

import { CurrentAuthProvider } from "@/features/current-api/auth";
import { I18nProvider } from "@/shared/i18n/i18n-provider";
import { ThemeProvider, useAppTheme } from "@/shared/theme/theme-provider";

function AppStack() {
  const { colorScheme } = useAppTheme();
  return <CurrentAuthProvider><StatusBar style={colorScheme === "dark" ? "light" : "dark"} /><Stack screenOptions={{ headerShown: false }} /></CurrentAuthProvider>;
}

export default function RootLayout() {
  return <SafeAreaProvider><ThemeProvider><I18nProvider><AppStack /></I18nProvider></ThemeProvider></SafeAreaProvider>;
}
