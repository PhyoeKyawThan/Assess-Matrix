import { getDocumentAsync } from "expo-document-picker";
import { useEffect, useRef, useState } from "react";
import { Platform, Pressable, View } from "react-native";

import type { AcademicImportPreview, AcademicImportReceipt } from "@/shared/api/generated/types.gen";
import { Icon, type IconName } from "@/shared/components/icon";
import { useI18n } from "@/shared/i18n/i18n-provider";
import { Text } from "@/shared/i18n/localized-text";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { spacing } from "@/shared/theme/tokens";

import { getImports, uploadWorkbook, type WorkbookFile } from "../data/workbook-api";
import { downloadTemplate } from "../data/workbook-download";
import { canConfirm, totals, workbookMime, type Term } from "../domain/workbook";
import { Summary, WorkbookReview } from "./workbook-review";

function Action({ label, icon, onPress, disabled, primary = false }: {
  label: string; icon: IconName; onPress: () => void; disabled: boolean; primary?: boolean;
}) {
  const { palette } = useAppTheme();
  const color = primary ? palette.onAction : palette.action;
  return <Pressable accessibilityRole="button" accessibilityState={{ disabled }} disabled={disabled}
    onPress={onPress} style={({ pressed }) => ({ flexDirection: "row", alignItems: "center",
      justifyContent: "center", gap: spacing.sm, paddingHorizontal: spacing.lg, paddingVertical: spacing.sm,
      borderWidth: 1, borderColor: primary ? palette.action : palette.border,
      backgroundColor: primary ? palette.action : palette.surface, opacity: disabled ? 0.5 : pressed ? 0.75 : 1,
      minHeight: 44, borderRadius: 10, maxWidth: "100%" })}>
    <Icon name={icon} size={18} color={color} />
    <Text style={{ fontWeight: "700", flexShrink: 1, color }}>{label}</Text>
  </Pressable>;
}

export function AcademicSetup() {
  const { palette } = useAppTheme();
  const { t, locale } = useI18n();
  const input = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<WorkbookFile>();
  const [term, setTerm] = useState<Term>(1);
  const [preview, setPreview] = useState<AcademicImportPreview>();
  const [receipt, setReceipt] = useState<AcademicImportReceipt>();
  const [imports, setImports] = useState<AcademicImportReceipt[]>([]);
  const [historyError, setHistoryError] = useState(false);
  const [loading, setLoading] = useState(true);
  const [pending, setPending] = useState("");
  const [error, setError] = useState("");
  const busy = !!pending;
  const title = (year: string, value: Term) => t("{year} · Term {term}", { year, term: value });

  useEffect(() => {
    let active = true;
    getImports().then((rows) => { if (active) setImports(rows); })
      .catch(() => { if (active) setHistoryError(true); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  function reset() {
    setPreview(undefined);
    setReceipt(undefined);
    setError("");
  }

  async function run(action: string, task: () => Promise<void>) {
    if (busy) return;
    setError("");
    setPending(action);
    try {
      await task();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "The request could not be completed.");
    } finally {
      setPending("");
    }
  }

  function choose() {
    if (Platform.OS === "web") {
      input.current?.click();
      return;
    }
    void run("choose", async () => {
      const selection = await getDocumentAsync({ type: workbookMime, copyToCacheDirectory: true });
      if (!selection.canceled && selection.assets[0]) {
        reset();
        const { name, uri } = selection.assets[0];
        setFile({ name, uri });
      }
    });
  }

  function review() {
    if (!file) return;
    reset();
    void run("preview", async () => setPreview(await uploadWorkbook(file, term)));
  }

  function confirm() {
    const token = preview?.preview_token;
    if (!file || !preview || !token || !canConfirm(preview, term)) return;
    void run("commit", async () => {
      try {
        const saved = await uploadWorkbook(file, term, token);
        setReceipt(saved);
        setImports((rows) => [saved, ...rows.filter((row) => row.id !== saved.id)].slice(0, 20));
      } finally {
        setPreview(undefined);
      }
    });
  }

  const muted = { color: palette.muted, lineHeight: 21 };
  const heading = { fontSize: 18, fontWeight: "700" as const };
  const panel = { gap: spacing.lg, borderWidth: 1, borderColor: palette.border, borderRadius: 18,
    padding: 20, backgroundColor: palette.surface };
  const row = { flexDirection: "row" as const, flexWrap: "wrap" as const, gap: spacing.md,
    alignItems: "center" as const };

  const stage = receipt ? 3 : pending === "commit" ? 2 : preview ? 1 : 0;
  return <View style={{ gap: spacing.xl }}>
    <View style={[row, { justifyContent: "space-between" }]}>
      <View style={{ flexBasis: 380, flexGrow: 1, flexShrink: 1, gap: spacing.xs }}>
        <Text accessibilityRole="header" style={{ fontSize: 30, fontWeight: "800" }}>Academic setup</Text>
        <Text style={muted}>Use one Excel workbook for the academic year. Import one term at a time.</Text>
      </View>
      <Action label="Download template" icon="download" disabled={busy}
        onPress={() => void run("download", downloadTemplate)} />
    </View>

    <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 6 }}>
      {["Workbook", "Review", "Confirm"].map((label, index) => <View key={label} style={{
        flexGrow: 1, flexBasis: 88, alignItems: "center", justifyContent: "center", flexDirection: "row", gap: 6,
        minHeight: 46, padding: 6, borderRadius: 12, backgroundColor: index <= stage ? palette.brandTint : palette.surface,
        borderColor: index === stage ? palette.action : palette.border, borderWidth: 1 }}>
        <Text style={{ fontWeight: "800", color: palette.action }}>{index < stage ? "✓" : index + 1}</Text>
        <Text style={{ fontWeight: "600", flexShrink: 1, fontSize: 13 }}>{label}</Text>
      </View>)}
    </View>
    <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.lg, alignItems: "flex-start" }}>
      <View style={{ flexBasis: 480, flexGrow: 2, flexShrink: 1, minWidth: 0, gap: spacing.lg }}>
        <View style={panel}>
          <Text accessibilityRole="header" style={heading}>Import a workbook</Text>
          <View style={{ gap: spacing.sm }}>
            <Text style={{ fontWeight: "600" }}>Academic term</Text>
            <View accessibilityRole="radiogroup" accessibilityLabel={t("Academic term")} style={row}>
              {([1, 2] as const).map((value) => {
                const selected = value === term;
                return <Pressable accessibilityRole="radio" key={value}
                  accessibilityState={{ checked: selected, disabled: busy }} disabled={busy}
                  onPress={() => { if (!selected) { reset(); setTerm(value); } }}
                  style={{ flex: 1, minHeight: 46, flexDirection: "row", gap: spacing.sm,
                    alignItems: "center", justifyContent: "center", borderWidth: 1, borderRadius: 10,
                    backgroundColor: selected ? palette.brandTint : palette.surface,
                    borderColor: selected ? palette.action : palette.border }}>
                  {selected && <Icon name="check" size={17} color={palette.action} />}
                  <Text style={{ fontWeight: "700" }}>{t("Term {term}", { term: value })}</Text>
                </Pressable>;
              })}
            </View>
            <Text style={muted}>{t("Includes shared sheets, T{term} Enrollments and T{term} Assignments.", { term })}</Text>
          </View>

          <View style={{ gap: spacing.md, padding: spacing.lg, alignItems: "center", borderRadius: 12,
            borderWidth: 1, borderStyle: "dashed", borderColor: palette.border, backgroundColor: palette.background }}>
            {Platform.OS === "web" && <input ref={input} type="file" accept=".xlsx" style={{ display: "none" }}
              aria-label={t("Excel workbook")} disabled={busy} onChange={(event) => {
                const chosen = event.currentTarget.files?.[0];
                if (chosen) { reset(); setFile({ name: chosen.name, file: chosen }); }
                event.currentTarget.value = "";
              }} />}
            <View style={{ width: 48, height: 48, backgroundColor: palette.brandTint, borderRadius: 16,
              alignItems: "center", justifyContent: "center" }}>
              <Icon name={file ? "check" : "upload"} size={23} color={palette.action} />
            </View>
            {file && <Text style={{ fontWeight: "700", maxWidth: "100%" }}>{file.name}</Text>}
            <Action label={file ? "Change workbook" : "Choose Excel workbook"} icon="upload"
              onPress={choose} disabled={busy} />
            <Text style={{ ...muted, fontSize: 13, textAlign: "center" }}>.xlsx · 5 MiB max · 2,000 rows per sheet</Text>
          </View>
          <Action label={pending === "preview" ? "Checking workbook…" : "Preview import"} icon="search"
            primary disabled={busy || !file} onPress={review} />
          {!!error && <Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text>}
        </View>

        {preview && <View style={panel}>
          <Text accessibilityRole="header" style={heading}>
            {preview.academic_year ? title(preview.academic_year, preview.term) : t("Workbook preview")}
          </Text>
          <WorkbookReview preview={preview} />
          {canConfirm(preview, term) ? <>
            <Text style={muted}>Review the changes before saving. This preview expires in 15 minutes.</Text>
            <Action label={pending === "commit" ? "Saving…" : t("Confirm Term {term} import", { term })}
              primary icon="check" disabled={busy} onPress={confirm} />
          </> : preview.issues.length === 0 && <Text style={muted}>Everything is up to date.</Text>}
        </View>}

        {receipt && <View style={panel}>
          <Text accessibilityLiveRegion="polite" style={[heading, { color: palette.success }]}>
            {t("Import complete")} · {title(receipt.academic_year, receipt.term)}
          </Text>
          <Summary rows={receipt.summary} />
          <Text style={muted}>Set initial passwords for new accounts in Users.</Text>
        </View>}
      </View>

      <View style={{ flexBasis: 300, flexGrow: 1, flexShrink: 1, minWidth: 0, gap: spacing.lg }}>
        <View style={[panel, { backgroundColor: palette.brandTint }]}>
          <Text accessibilityRole="header" style={heading}>Workbook guide</Text>
          {["Fill in the calendar and shared lists below their headers. Use plain values for import.",
            "Use permanent login IDs. Enter roll numbers on the term enrollment sheets.",
            "Use a separate assignment row for each program and section.",
            "Enter placements explicitly. Missing rows never delete records."].map((step, index) =>
            <View key={step} style={{ flexDirection: "row", gap: spacing.md }}>
              <Text style={{ fontWeight: "800", color: palette.action, lineHeight: 21 }}>{index + 1}</Text>
              <Text style={{ flex: 1, lineHeight: 21 }}>{step}</Text>
            </View>)}
        </View>
        <View style={panel}>
          <View style={row}>
            <Icon name="history" size={20} color={palette.action} />
            <Text accessibilityRole="header" style={heading}>Recent imports</Text>
          </View>
          {loading ? <Text style={muted}>Loading…</Text>
            : historyError ? <Text style={{ color: palette.error }}>Could not load import history.</Text>
              : !imports.length && <Text style={muted}>Confirmed imports will appear here.</Text>}
          {imports.map((entry) => <View key={entry.id} style={{ gap: spacing.xs,
            borderTopWidth: 1, borderColor: palette.border, paddingTop: spacing.md }}>
            <Text style={{ fontWeight: "700" }}>{title(entry.academic_year, entry.term)}</Text>
            <Text style={muted}>{entry.actor} · {new Date(entry.created_at).toLocaleString(
              locale === "my" ? "my-MM" : "en-GB", { timeZone: "Asia/Yangon", dateStyle: "medium", timeStyle: "short" })}</Text>
            <Text style={muted}>{t("{created} new · {updated} updated · {skipped} skipped", totals(entry.summary))}</Text>
          </View>)}
        </View>
      </View>
    </View>
  </View>;
}
