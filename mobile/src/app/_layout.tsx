import { Stack, usePathname } from "expo-router";
import Head from "expo-router/head";
import { StatusBar } from "expo-status-bar";
import { SafeAreaProvider } from "react-native-safe-area-context";

import { AuthProvider } from "@/features/auth/application/auth-context";
import { NAV_BY_ROLE } from "@/features/shell/domain/navigation";
import { I18nProvider, useI18n } from "@/shared/i18n/i18n-provider";
import { ThemeProvider, useAppTheme } from "@/shared/theme/theme-provider";

const pageTitles = new Map(Object.values(NAV_BY_ROLE).flat().map(({ href, label }) => [href, label]));
pageTitles.set("/sign-in", "Sign in");
pageTitles.set("/reset-password", "Reset password");

function ThemedStatusBar() {
  const { colorScheme } = useAppTheme();
  return <StatusBar style={colorScheme === "dark" ? "light" : "dark"} />;
}

function LocalizedStack() {
  const { t } = useI18n();
  const pathname = usePathname();
  const pageTitle = pathname.endsWith("/inbox") ? t("Inbox") :
    [...pageTitles].find(([href]) => href === pathname)?.[1];
  const title = pageTitle ? `${t(pageTitle)} | Assess-Matrix` : "Assess-Matrix";
  return <>
    <Head><title>{title}</title></Head>
    <AuthProvider>
      <ThemedStatusBar />
      <Stack screenOptions={{ headerShown: false }} />
    </AuthProvider>
  </>;
}

export default function RootLayout() {
  return (
    <SafeAreaProvider>
      <ThemeProvider>
        <I18nProvider><LocalizedStack /></I18nProvider>
      </ThemeProvider>
    </SafeAreaProvider>
  );
}
