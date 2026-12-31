import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { SafeAreaProvider } from "react-native-safe-area-context";

import { CurrentAuthProvider } from "@/features/current-api/auth";
import { ThemeProvider, useAppTheme } from "@/shared/theme/theme-provider";

function AppStack() {
  const { colorScheme } = useAppTheme();
  return <CurrentAuthProvider><StatusBar style={colorScheme === "dark" ? "light" : "dark"} /><Stack screenOptions={{ headerShown: false }} /></CurrentAuthProvider>;
}

export default function RootLayout() {
  return <SafeAreaProvider><ThemeProvider><AppStack /></ThemeProvider></SafeAreaProvider>;
}
