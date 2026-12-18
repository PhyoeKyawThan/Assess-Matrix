import { getDocumentAsync } from "expo-document-picker";
import { Picker } from "@react-native-picker/picker";
import { useState, type ChangeEvent } from "react";
import { Platform, Pressable, View } from "react-native";

import { authenticatedFetch } from "@/features/auth/data/authenticated-fetch";
import { Icon } from "@/shared/components/icon";
import { LocaleText, LocalizedInput, Text } from "@/shared/i18n/localized-text";
import { useI18n } from "@/shared/i18n/i18n-provider";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { spacing } from "@/shared/theme/tokens";

import { useAcademicTerms } from "../application/use-academic-terms";

type SelectedWorkbook = { name: string; webFile?: File; uri?: string; mimeType?: string };
type ImportResponse = { count: number };
type ApiError = { detail?: string; fields?: Record<string, unknown> };

function errorText(data: ApiError | null): string {
  if (!data) return "The workbook could not be imported.";
  const flatten = (value: unknown): string[] => {
    if (Array.isArray(value)) return value.flatMap(flatten);
    if (value && typeof value === "object") {
      return Object.values(value).flatMap(flatten);
    }
    return value == null ? [] : [String(value)];
  };
  const fields = Object.entries(data.fields ?? {}).flatMap(([field, value]) => {
    if (field === "rows" && value && typeof value === "object") {
      return Object.entries(value).flatMap(([row, problem]) =>
        flatten(problem).map((message) => `Row ${row}: ${message}`));
    }
    return flatten(value).map((message) => `${field}: ${message}`);
  });
  return fields.join("\n") || data.detail || "The workbook could not be imported.";
}

export function EnrollmentExcelImport({ onClose, onSaved }: {
  onClose: () => void;
  onSaved: (count: number) => void;
}) {
  const { palette } = useAppTheme();
  const { t } = useI18n();
  const { periods, error: periodsError } = useAcademicTerms();
  const [period, setPeriod] = useState("");
  const [workbook, setWorkbook] = useState<SelectedWorkbook>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function chooseNativeFile() {
    setError("");
    const result = await getDocumentAsync({
      type: ["application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "application/vnd.ms-excel"],
      copyToCacheDirectory: true,
      multiple: false,
    });
    if (result.canceled || !result.assets[0]) return;
    const asset = result.assets[0];
    setWorkbook({ name: asset.name, uri: asset.uri, mimeType: asset.mimeType ?? undefined });
  }

  function chooseWebFile(event: ChangeEvent<HTMLInputElement>) {
    const selected = event.currentTarget.files?.[0];
    if (selected) {
      setError("");
      setWorkbook({ name: selected.name, webFile: selected, mimeType: selected.type });
    }
  }

  async function importWorkbook() {
    if (!period || !workbook || busy) return;
    setBusy(true);
    setError("");
    try {
      const body = new FormData();
      body.append("academic_period_id", period);
      if (Platform.OS === "web") {
        if (!workbook.webFile) throw new Error("Choose an Excel workbook first.");
        body.append("file", workbook.webFile);
      } else {
        if (!workbook.uri) throw new Error("Choose an Excel workbook first.");
        body.append("file", {
          uri: workbook.uri,
          name: workbook.name,
          type: workbook.mimeType ?? "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        } as unknown as Blob);
      }
      const response = await authenticatedFetch("/semester-enrollments/import/", { method: "POST", body });
      const result = await response.json().catch(() => null) as (ImportResponse & ApiError) | null;
      if (!response.ok) throw new Error(errorText(result));
      onSaved(result?.count ?? 0);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "The workbook could not be imported.");
    } finally {
      setBusy(false);
    }
  }

  const primaryStyle = { minHeight: 44, flexDirection: "row" as const, alignItems: "center" as const,
    justifyContent: "center" as const, gap: spacing.xs, paddingHorizontal: spacing.md, borderRadius: 10,
    backgroundColor: palette.brand, opacity: busy || !period || !workbook ? 0.58 : 1 };
  const secondaryStyle = { minHeight: 44, flexDirection: "row" as const, alignItems: "center" as const,
    justifyContent: "center" as const, gap: spacing.xs, paddingHorizontal: spacing.md,
    borderWidth: 1, borderColor: palette.border, borderRadius: 10, backgroundColor: palette.surface };

  return <View style={{ gap: spacing.md }}>
    <Text accessibilityRole="header" style={{ color: palette.text, fontSize: 19, fontWeight: "700" }}>
      <LocaleText>Import placements from Excel</LocaleText>
    </Text>
    <Text style={{ color: palette.muted, lineHeight: 21 }}>
      <LocaleText>Choose one academic period and an .xlsx or .xls workbook. The first worksheet must contain username, program_code, semester, and roll_number columns. Use text cells for usernames and roll numbers.</LocaleText> <LocaleText>Add a section column for split classes.</LocaleText>
    </Text>
    {Platform.OS === "web" ? <>
      <div className="am-field">
        <label htmlFor="enrollment-import-period"><LocaleText>Academic term</LocaleText></label>
        <select id="enrollment-import-period" value={period} disabled={!periods || busy}
          onChange={(event) => setPeriod(event.target.value)}>
          <option value="">{t("Select term")}</option>
          {periods?.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}
        </select>
      </div>
      <div className="am-field">
        <label htmlFor="enrollment-import-file"><LocaleText>Excel workbook</LocaleText></label>
        <LocalizedInput id="enrollment-import-file" type="file" accept=".xlsx,.xls" disabled={busy}
          aria-label="Excel workbook" onChange={chooseWebFile} />
      </div>
    </> : <>
      <Text style={{ color: palette.text, fontWeight: "600" }}><LocaleText>Academic term</LocaleText></Text>
      <View style={{ borderWidth: 1, borderColor: palette.border, borderRadius: 10, backgroundColor: palette.surface }}>
        <Picker accessibilityLabel={t("Academic term")} enabled={!!periods && !busy} selectedValue={period}
          onValueChange={(value) => setPeriod(value)} style={{ color: palette.text }}>
          <Picker.Item label={t("Select term")} value="" />
          {periods?.map((item) => <Picker.Item key={item.id} label={item.label} value={item.id} />)}
        </Picker>
      </View>
      <Pressable accessibilityRole="button" disabled={busy} onPress={() => void chooseNativeFile()} style={secondaryStyle}>
        <Icon name="upload" color={palette.action} /><Text style={{ color: palette.text, fontWeight: "700" }}><LocaleText>Choose Excel workbook</LocaleText></Text>
      </Pressable>
    </>}
    {workbook && <Text style={{ color: palette.muted }}>{workbook.name}</Text>}
    {!!(periodsError || error) && <Text accessibilityRole="alert" style={{ color: palette.error }}>{error || periodsError}</Text>}
    <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm }}>
      <Pressable accessibilityRole="button" disabled={busy || !period || !workbook} onPress={() => void importWorkbook()} style={primaryStyle}>
        <Icon name="upload" color={palette.onBrand} /><Text style={{ color: palette.onBrand, fontWeight: "700" }}>
          {busy ? t("Importing workbook…") : t("Import placements")}
        </Text>
      </Pressable>
      <Pressable accessibilityRole="button" disabled={busy} onPress={onClose} style={secondaryStyle}>
        <Text style={{ color: palette.text, fontWeight: "600" }}><LocaleText>Cancel</LocaleText></Text>
      </Pressable>
    </View>
  </View>;
}
