import { Stack, usePathname } from "expo-router";
import Head from "expo-router/head";
import { StatusBar } from "expo-status-bar";
import { SafeAreaProvider } from "react-native-safe-area-context";

import { AuthProvider } from "@/features/auth/application/auth-context";
import { NAV_BY_ROLE } from "@/features/shell/domain/navigation";

const pageTitles = new Map(Object.values(NAV_BY_ROLE).flat().map(({ href, label }) => [href, label]));
pageTitles.set("/sign-in", "Sign in");
pageTitles.set("/reset-password", "Reset password");

export default function RootLayout() {
  const pathname = usePathname();
  const pageTitle = pathname.endsWith("/inbox") ? "Inbox" : pageTitles.get(pathname);
  const title = pageTitle ? `${pageTitle} | Assess-Matrix` : "Assess-Matrix";

  return (
    <SafeAreaProvider>
      <Head>
        <title>{title}</title>
      </Head>
      <AuthProvider>
        <StatusBar style="auto" />
        <Stack screenOptions={{ headerShown: false }} />
      </AuthProvider>
    </SafeAreaProvider>
  );
}
