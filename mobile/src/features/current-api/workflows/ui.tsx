import { useCallback, useEffect, useState, type PropsWithChildren, type ReactNode } from "react";
import { ActivityIndicator, Pressable, Text, TextInput, View, useWindowDimensions } from "react-native";
import { Picker } from "@react-native-picker/picker";
import { AlertCircle, CheckCircle, RefreshCw } from "@/shared/components/app-icons";

import { useCurrentAuth } from "../auth";
import { apiBaseForDisplay } from "../client";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { loadWorkflow, peekWorkflow } from "./data";

export type Choice = { value: string; label: string };
export const textDate = (value: string | null | undefined) => value ? new Date(value).toLocaleString() : "Not specified";
export const words = (value: string) => value.replaceAll("_", " ");
export const errorText = (error: unknown) => error instanceof Error ? error.message : "The request could not be completed.";

export function useWorkflowResource<T>(key: string | null, loader: () => Promise<T>) {
  const { user } = useCurrentAuth();
  const cacheKey = key && user ? `${apiBaseForDisplay()}/${user.id}/${user.role}/${key}` : null;
  const [state, setState] = useState<{ key: string | null; value?: T; busy: boolean; error: string }>({ key: null, busy: false, error: "" });
  const [version, setVersion] = useState(0);
  const refresh = useCallback(() => setVersion(v => v + 1), []);
  useEffect(() => {
    let active = true;
    if (!cacheKey) return;
    const cached = peekWorkflow<T>(cacheKey);
    // The callback is keyed by the explicit scoped resource key, not render identity.
    Promise.resolve().then(() => {
      if (!active) return;
      setState({ key: cacheKey, value: cached, busy: cached === undefined, error: "" });
      return loadWorkflow(cacheKey, loader, version > 0).then(value => {
        if (active) setState({ key: cacheKey, value, busy: false, error: "" });
      }).catch(error => {
        if (active) setState({ key: cacheKey, value: cached, busy: false, error: errorText(error) });
      });
    });
    return () => { active = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cacheKey, version]);
  const current = state.key === cacheKey;
  return { data: current ? state.value : undefined, loading: !!cacheKey && (!current || state.busy), error: current ? state.error : "", refresh };
}

export function useAction(onSuccess?: () => void) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  async function run<T>(task: () => Promise<T>, success = "Saved successfully."): Promise<T | undefined> {
    setBusy(true); setError(""); setMessage("");
    try {
      const result = await task();
      if (result !== undefined) setMessage(success);
      onSuccess?.();
      return result;
    } catch (caught) {
      setError(errorText(caught));
      return undefined;
    } finally { setBusy(false); }
  }
  return { busy, error, message, run };
}

export function Section({ title, description, action, children }: PropsWithChildren<{ title: string; description?: string; action?: ReactNode }>) {
  const { palette } = useAppTheme();
  return <View style={{ gap: 18 }}>
    <View style={{ flexDirection: "row", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", gap: 12 }}>
      <View style={{ flex: 1, minWidth: 180 }}><Text accessibilityRole="header" style={{ color: palette.text, fontWeight: "800", fontSize: 26 }}>{title}</Text>
        {description ? <Text style={{ marginTop: 5, color: palette.muted, lineHeight: 20 }}>{description}</Text> : null}</View>{action}
    </View>{children}
  </View>;
}

export function Card({ title, subtitle, children }: PropsWithChildren<{ title?: string; subtitle?: string }>) {
  const { palette } = useAppTheme();
  return <View style={{ padding: 16, gap: 12, borderWidth: 1, borderColor: palette.border, backgroundColor: palette.surface, borderRadius: 13 }}>
    {title ? <Text style={{ fontSize: 17, fontWeight: "700", color: palette.text }}>{title}</Text> : null}
    {subtitle ? <Text style={{ color: palette.muted, lineHeight: 18, fontSize: 13 }}>{subtitle}</Text> : null}
    {children}
  </View>;
}

export function Body({ children, muted = false }: PropsWithChildren<{ muted?: boolean }>) {
  const { palette } = useAppTheme();
  return <Text style={{ color: muted ? palette.muted : palette.text, lineHeight: 20 }}>{children}</Text>;
}

export function Badge({ value }: { value: string }) {
  const { palette } = useAppTheme();
  const good = ["active", "published", "locked", "verified", "graded", "confirmed", "read"].includes(value);
  return <View style={{ alignSelf: "flex-start", backgroundColor: good ? palette.brandTint : palette.background, borderRadius: 20, paddingVertical: 5, paddingHorizontal: 10 }}>
    <Text style={{ color: good ? palette.success : palette.muted, fontSize: 12, fontWeight: "700" }}>{words(value)}</Text>
  </View>;
}

export function Button({ label, onPress, disabled, secondary = false }: { label: string; onPress: () => void; disabled?: boolean; secondary?: boolean }) {
  const { palette } = useAppTheme();
  return <Pressable accessibilityRole="button" accessibilityState={{ disabled: !!disabled }} disabled={disabled} onPress={onPress}
    style={{ minHeight: 44, paddingVertical: 10, paddingHorizontal: 15, borderWidth: 1, borderColor: secondary ? palette.border : palette.action, backgroundColor: secondary ? palette.surface : palette.action, opacity: disabled ? 0.5 : 1, borderRadius: 9, justifyContent: "center", alignItems: "center" }}>
    <Text style={{ fontWeight: "700", color: secondary ? palette.text : palette.onAction, textAlign: "center" }}>{label}</Text>
  </Pressable>;
}

export function Refresh({ onPress }: { onPress: () => void }) {
  const { palette } = useAppTheme();
  return <Pressable accessibilityRole="button" accessibilityLabel="Refresh" onPress={onPress} style={{ minHeight: 44, minWidth: 44, justifyContent: "center", alignItems: "center", borderWidth: 1, borderColor: palette.border, borderRadius: 9 }}><RefreshCw size={19} color={palette.action} /></Pressable>;
}

export function Field({ label, value, onChange, placeholder, numeric = false, multiline = false }: { label: string; value: string; onChange: (text: string) => void; placeholder?: string; numeric?: boolean; multiline?: boolean }) {
  const { palette } = useAppTheme();
  return <View style={{ gap: 5 }}>
    <Text style={{ color: palette.text, fontWeight: "600" }}>{label}</Text>
    <TextInput accessibilityLabel={label} value={value} onChangeText={onChange} placeholder={placeholder} placeholderTextColor={palette.muted} keyboardType={numeric ? "decimal-pad" : "default"} multiline={multiline} style={{ minHeight: multiline ? 96 : 46, paddingHorizontal: 12, paddingVertical: 10, borderWidth: 1, borderColor: palette.border, borderRadius: 9, color: palette.text, backgroundColor: palette.background, textAlignVertical: multiline ? "top" : "center" }} />
  </View>;
}

export function Select({ label, value, onChange, options }: { label: string; value: string; onChange: (value: string) => void; options: Choice[] }) {
  const { palette } = useAppTheme();
  return <View style={{ gap: 5 }}>
    <Text style={{ color: palette.text, fontWeight: "600" }}>{label}</Text>
    <View style={{ minHeight: 46, justifyContent: "center", borderWidth: 1, borderColor: palette.border, borderRadius: 9, paddingHorizontal: 10, backgroundColor: palette.background, overflow: "hidden" }}>
      <Picker accessibilityLabel={label} selectedValue={value} onValueChange={v => onChange(String(v))} style={{ minHeight: 44, color: palette.text, backgroundColor: palette.background }}>
        <Picker.Item label={`Select ${label.toLowerCase()}`} value="" />
        {options.map(option => <Picker.Item key={option.value} value={option.value} label={option.label} />)}
      </Picker>
    </View>
  </View>;
}

export function Actions({ children }: PropsWithChildren) {
  return <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 9, alignItems: "center" }}>{children}</View>;
}

export function Grid({ children }: PropsWithChildren) {
  const { width } = useWindowDimensions();
  return <View style={{ flexDirection: width >= 850 ? "row" : "column", flexWrap: "wrap", gap: 12 }}>{children}</View>;
}

export function Status({ loading, error, message }: { loading?: boolean; error?: string; message?: string }) {
  const { palette } = useAppTheme();
  if (loading) return <View style={{ flexDirection: "row", gap: 9, alignItems: "center", paddingVertical: 12 }}><ActivityIndicator color={palette.action} /><Text style={{ color: palette.muted }}>Loading…</Text></View>;
  if (!error && !message) return null;
  return <View accessibilityRole="alert" style={{ gap: 8, flexDirection: "row", padding: 11, borderRadius: 9, borderWidth: 1, borderColor: error ? palette.error : palette.success }}>
    {error ? <AlertCircle size={20} color={palette.error} /> : <CheckCircle size={20} color={palette.success} />}
    <Text style={{ flex: 1, color: error ? palette.error : palette.success }}>{error || message}</Text>
  </View>;
}

export function Empty({ children }: PropsWithChildren) {
  return <Card><Body muted>{children}</Body></Card>;
}
