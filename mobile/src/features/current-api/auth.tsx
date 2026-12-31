import { createContext, useContext, useEffect, useMemo, useState, type PropsWithChildren } from "react";
import { Platform } from "react-native";

import { apiData, clearSession, initializeCsrf, restoreStoredSession, saveSession } from "./client";
import type { Account, Role, SessionUser } from "./types";
import { clearWorkflowCache } from "./workflows/data";

type LoginReply = {
  account: Account;
  active_role: Role;
  access_token: string | null;
  refresh_token: string | null;
  expires_in: number | null;
  password_change_required: boolean;
};

type AuthState = {
  user: SessionUser | null;
  loading: boolean;
  login(email: string, password: string, role: Role): Promise<void>;
  logout(): Promise<void>;
  changePassword(currentPassword: string, newPassword: string): Promise<void>;
};

const AuthContext = createContext<AuthState | null>(null);

export function CurrentAuthProvider({ children }: PropsWithChildren) {
  const [user, setUser] = useState<SessionUser | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let mounted = true;
    void (async () => {
      try {
        const role = await restoreStoredSession();
        if (!role) return;
        const account = await apiData<Account>("/me");
        if (mounted) setUser({ ...account, role, password_change_required: false });
      } catch {
        await clearSession();
      } finally {
        if (mounted) setLoading(false);
      }
    })();
    return () => { mounted = false; };
  }, []);

  const value = useMemo<AuthState>(() => ({
    user,
    loading,
    async login(email, password, role) {
      await initializeCsrf();
      const result = await apiData<LoginReply>("/auth/login", {
        method: "POST",
        body: JSON.stringify({ login_id: email.trim(), password, client_kind: Platform.OS === "web" ? "browser" : "native", role_context: role }),
      });
      clearWorkflowCache();
      await saveSession(result.active_role, result);
      setUser({ ...result.account, role: result.active_role, password_change_required: result.password_change_required });
    },
    async logout() {
      try {
        await initializeCsrf();
        await apiData("/auth/logout", { method: "POST", body: JSON.stringify({}) });
      } finally {
        clearWorkflowCache();
        await clearSession();
        setUser(null);
      }
    },
    async changePassword(currentPassword, newPassword) {
      await apiData("/me/password", { method: "POST", body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }) });
      setUser((current) => current ? { ...current, password_change_required: false } : current);
    },
  }), [loading, user]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useCurrentAuth(): AuthState {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useCurrentAuth must be used within CurrentAuthProvider");
  return value;
}
