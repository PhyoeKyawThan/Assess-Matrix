import { Picker } from "@react-native-picker/picker";
import { useState } from "react";
import { Pressable, View } from "react-native";

import { Icon } from "@/shared/components/icon";
import { PageNavigation } from "@/shared/components/page-navigation";
import { Text, TextInput } from "@/shared/i18n/localized-text";
import { useI18n } from "@/shared/i18n/i18n-provider";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { spacing } from "@/shared/theme/tokens";

import { percent, resultStatusLabel, usePeriodReport } from "../application/use-period-report";

export function ReportsNative() {
  const { palette } = useAppTheme();
  const { t } = useI18n();
  const { periods, termsError, term, page, report, error, chooseTerm, applySearch, changePage, retry } = usePeriodReport();
  const [draft, setDraft] = useState("");
  const card = { backgroundColor: palette.surface, borderColor: palette.border, borderWidth: 1, borderRadius: 12, padding: spacing.md, gap: spacing.sm };
  const button = { minHeight: 44, borderWidth: 1, borderColor: palette.border, borderRadius: 8, padding: spacing.sm, alignItems: "center" as const, justifyContent: "center" as const };
  const label = { color: palette.muted };
  const value = { color: palette.text, fontWeight: "600" as const };
  function action(name: string, run: () => void, disabled = false) {
    return <Pressable accessibilityRole="button" accessibilityState={{ disabled }} disabled={disabled} onPress={run} style={[button, { opacity: disabled ? 0.5 : 1 }]}><Text style={value}>{name}</Text></Pressable>;
  }
  function metric(name: string, amount: string | number) {
    return <View style={{ flexGrow: 1, minWidth: 130, padding: spacing.sm }}><Text style={label}>{name}</Text><Text style={[value, { fontSize: 20 }]}>{amount}</Text></View>;
  }
  return <View style={{ gap: spacing.md }}>
    <Text accessibilityRole="header" style={[value, { fontSize: 26 }]}>Academic term report</Text>
    <Text style={label}>Review enrollment, verification and released assessment marks for an academic term.</Text>
    <View style={card}>
      <Text style={value}>Academic term</Text>
      <Picker accessibilityLabel={t("Academic term")} enabled={!!periods} selectedValue={term} onValueChange={chooseTerm} style={{ color: palette.text, backgroundColor: palette.background }}>
        <Picker.Item label={t("Select term")} value="" />
        {periods?.map((row) => <Picker.Item key={row.id} value={row.id} label={row.label} />)}
      </Picker>
      <TextInput accessibilityLabel="Module code or title" placeholder="Module code or title" placeholderTextColor={palette.muted} editable={!!term} value={draft} maxLength={150} onChangeText={setDraft} onSubmitEditing={() => applySearch(draft)} style={{ ...button, color: palette.text }} />
      <View style={{ flexDirection: "row", gap: spacing.sm }}>
        {action("Apply filters", () => applySearch(draft), !term)}{action("Clear", () => { setDraft(""); applySearch(""); }, !term)}
      </View>
    </View>
    {!!termsError && <Text accessibilityRole="alert" style={{ color: palette.error }}>{termsError}</Text>}
    {!!error && <><Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text>{action("Retry", retry)}</>}
    {periods?.length === 0 && <Text style={label}>No academic terms are available.</Text>}
    {term && !report && !error && <Text style={label}>Loading report…</Text>}
    {report && <>
      <Text accessibilityRole="header" style={value}>{report.period_label}</Text>
      <View style={[card, { flexDirection: "row", flexWrap: "wrap" }]}>
        {metric("Enrolled students", report.enrolled_student_count)}
        {metric("Module offerings", report.offering_count)}
        {metric("Assigned offerings", `${report.assigned_offering_count} / ${report.offering_count}`)}
        {metric("Locked result sheets", `${report.locked_offering_count} / ${report.offering_count}`)}
      </View>
      <Text style={label}>Mean and median use students with released graded marks for every published item in the module.</Text>
      {report.results.length === 0 && <Text style={label}>No module offerings are available for these filters.</Text>}
      {report.results.map(({ analytics, lecturer_assigned, result_status }) => <View key={analytics.scope_id} style={card}>
        <View style={{ flexDirection: "row", alignItems: "center", gap: spacing.sm }}><Icon name="modules" color={palette.action} /><Text style={[value, { flex: 1 }]}>{analytics.offering_label}</Text></View>
        <Text style={label}>{t("Lecturer")}: <Text style={value}>{lecturer_assigned ? "Assigned" : "Unassigned"}</Text></Text>
        <Text style={label}>{t("Result status")}: <Text style={value}>{resultStatusLabel(result_status)}</Text></Text>
        <View style={{ flexDirection: "row", flexWrap: "wrap" }}>
          {metric("Comparable students", `${analytics.graded_count} / ${analytics.student_count}`)}{metric("Comparable items", analytics.comparable_item_count)}
          {metric("Mean", percent(analytics.mean))}{metric("Median", percent(analytics.median))}
        </View>
      </View>)}
      {(report.previous || report.next) && <PageNavigation page={page} previous={!!report.previous} next={!!report.next} onChange={changePage} />}
    </>}
  </View>;
}
