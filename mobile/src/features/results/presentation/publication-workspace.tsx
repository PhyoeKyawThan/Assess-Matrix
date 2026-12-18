import { Picker } from "@react-native-picker/picker";
import { Pressable, View } from "react-native";

import { Icon } from "@/shared/components/icon";
import { PageNavigation } from "@/shared/components/page-navigation";
import { useI18n } from "@/shared/i18n/i18n-provider";
import { Text } from "@/shared/i18n/localized-text";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { spacing } from "@/shared/theme/tokens";
import type { AnnouncementsInput } from "@/shared/api/generated";
import { usePublication } from "../application/use-publication";

export function PublicationWorkspace() {
  const state = usePublication();
  const { palette } = useAppTheme();
  const { t } = useI18n();
  const card = { backgroundColor: palette.surface, borderColor: palette.border, borderWidth: 1, borderRadius: 12, padding: spacing.md, gap: spacing.sm };
  const text = { color: palette.text };
  const label = { color: palette.muted };
  const heading = { ...text, fontWeight: "700" as const, fontSize: 19 };
  const picker = { color: palette.text, backgroundColor: palette.background };
  const row = state.active;
  function action(title: string, run: () => void, disabled = false) {
    return <Pressable accessibilityRole="button" accessibilityState={{ disabled }} disabled={disabled} onPress={run} style={{ minHeight: 44, borderColor: palette.border, borderWidth: 1, borderRadius: 8, padding: spacing.sm, justifyContent: "center", opacity: disabled ? 0.5 : 1 }}><Text style={text}>{title}</Text></Pressable>;
  }
  return <View style={{ gap: spacing.md }}>
    <Text accessibilityRole="header" style={{ ...heading, fontSize: 26 }}>Result publication</Text>
    <Text style={label}>Prepare official assessment results from locked module sheets.</Text>
    {!!state.error && <Text accessibilityRole="alert" style={{ color: palette.error }}>{state.error}</Text>}
    {row ? <View style={card}>
      <Text accessibilityRole="header" style={heading}>Review publication</Text>
      <Text style={text}>{row.period_label} · {t("Semester")} {row.semester} · {row.program_code ?? t("All programs")}</Text>
      <Text style={label}>{t("Enrolled students")}: {row.student_count} · {t(row.status === "PUBLISHED" ? "Published" : "Draft")}</Text>
      <Text style={heading}>Selected modules</Text>{row.modules.map((module) => <Text key={module.result_sheet_id} style={text}>{module.code} · {module.title} ({module.allocation})</Text>)}
      {row.status === "DRAFT" ? <><Text style={label}>Publishing makes the selected official results visible to their students.</Text>{action("Confirm publication", () => void state.publish(), state.busy)}</> : <View style={{ gap: spacing.sm }}>{action("Download Excel", () => void state.exportReport("xlsx"), state.busy)}{action("Download PDF", () => void state.exportReport("pdf"), state.busy)}</View>}
      {action("Back", state.close, state.busy)}
    </View> : <>
      <View style={card}><Text accessibilityRole="header" style={heading}>Prepare publication</Text>
        {!!state.termsError && <Text accessibilityRole="alert" style={{ color: palette.error }}>{state.termsError}</Text>}
        <Text style={label}>Academic term</Text><Picker accessibilityLabel={t("Academic term")} enabled={!!state.periods && !state.busy} style={picker} selectedValue={state.period} onValueChange={state.choosePeriod}><Picker.Item label={t("Select term")} value="" />{state.periods?.map((period) => <Picker.Item key={period.id} value={period.id} label={period.label} />)}</Picker>
        <Text style={label}>Semester</Text><Picker accessibilityLabel={t("Semester")} enabled={!state.busy} style={picker} selectedValue={state.semester} onValueChange={state.chooseSemester}>{Array.from({ length: 10 }, (_, i) => <Picker.Item key={i + 1} value={i + 1} label={String(i + 1)} />)}</Picker>
        <Text style={label}>Program</Text><Picker accessibilityLabel={t("Program")} enabled={!state.busy} style={picker} selectedValue={state.program === null ? "ALL" : state.program ?? ""} onValueChange={(value) => state.chooseProgram(value === "ALL" ? null : (value || undefined) as AnnouncementsInput["program_code"] | undefined)}><Picker.Item label={t("Select program")} value="" /><Picker.Item label={t("All programs")} value="ALL" />{state.programOptions.map((program) => <Picker.Item key={program} value={program} label={program} />)}</Picker>
        <Text style={heading}>Locked result sheets</Text>
        {!!state.sheetError && <><Text accessibilityRole="alert" style={{ color: palette.error }}>{state.sheetError}</Text>{action("Retry", state.retrySheets)}</>}
        {state.period && !state.sheets && !state.sheetError && <Text style={label}>Loading…</Text>}
        {state.sheets?.length === 0 && <Text style={label}>No locked result sheets for this term and semester.</Text>}
        {state.sheets?.map((sheet) => <Pressable key={sheet.id} accessibilityRole="checkbox" accessibilityState={{ checked: state.selected.includes(sheet.id), disabled: state.busy }} disabled={state.busy} onPress={() => state.toggle(sheet.id)} style={{ ...card, flexDirection: "row", alignItems: "center", minHeight: 44 }}><Icon name={state.selected.includes(sheet.id) ? "check" : "modules"} color={palette.action} /><Text style={{ ...text, flex: 1 }}>{sheet.offering_label}</Text></Pressable>)}
        {action("Review publication", () => void state.prepare(), state.busy || !state.period || state.program === undefined || !state.selected.length)}
      </View>
      <Text accessibilityRole="header" style={heading}>Publication history</Text>
      {!state.data && !state.error && <Text style={label}>Loading…</Text>}
      {!!state.error && action("Retry", state.retry)}
      {state.data?.results.length === 0 && <Text style={label}>No result publications yet.</Text>}
      {state.data?.results.map((item) => <View key={item.id} style={card}><Text style={heading}>{item.period_label}</Text><Text style={text}>{t("Semester")} {item.semester} · {item.program_code ?? t("All programs")} · {t(item.status === "PUBLISHED" ? "Published" : "Draft")}</Text><Text style={label}>{t("Enrolled students")}: {item.student_count}</Text>{action("View publication", () => state.review(item))}</View>)}
      {state.data && (state.data.next || state.data.previous) && <PageNavigation page={state.page} previous={!!state.data.previous}
        next={!!state.data.next} onChange={state.changePage} disabled={state.busy} />}
    </>}
  </View>;
}
