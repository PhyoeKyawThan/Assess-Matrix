import { Pressable, View } from "react-native";
import { Text } from "@/shared/i18n/localized-text";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { spacing } from "@/shared/theme/tokens";
import { useI18n } from "@/shared/i18n/i18n-provider";
import { PageNavigation } from "@/shared/components/page-navigation";
import { useOfficialResults } from "../application/use-publication";

export function OfficialResults() {
  const { palette } = useAppTheme(); const { t } = useI18n();
  const { data, page, error, changePage, retry } = useOfficialResults();
  const card = { padding: spacing.md, borderWidth: 1, borderColor: palette.border, backgroundColor: palette.surface, borderRadius: 12, gap: spacing.sm };
  const text = { color: palette.text }; const label = { color: palette.muted };
  function button(title: string, run: () => void, disabled = false) { return <Pressable accessibilityRole="button" disabled={disabled} accessibilityState={{ disabled }} onPress={run} style={{ ...card, minHeight: 44, opacity: disabled ? 0.5 : 1 }}><Text style={text}>{title}</Text></Pressable>; }
  return <View style={{ gap: spacing.md }}><Text accessibilityRole="header" style={{ ...text, fontSize: 26, fontWeight: "700" }}>Official results</Text>
    <Text style={label}>View your published assessment results.</Text>
    {!!error && <><Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text>{button("Retry", retry)}</>}
    {!data && !error && <Text style={label}>Loading…</Text>}
    {data?.results.length === 0 && <Text style={label}>No official results have been published yet.</Text>}
    {data?.results.map((row) => <View key={`${row.announcement_id}-${row.module_offering_id}`} style={card}><Text style={{ ...text, fontSize: 18, fontWeight: "600" }}>{row.module_code} · {row.module_title} · {row.program_code} {row.section}</Text><Text style={label}>{row.period_label} · {t("Semester")} {row.semester}</Text><Text style={text}>{t("Total")}: {row.total} / {row.allocation}</Text><Text style={label}>{t("Exact total")}: {row.exact_total}</Text></View>)}
    {data && (data.next || data.previous) && <PageNavigation page={page} previous={!!data.previous} next={!!data.next} onChange={changePage} />}
  </View>;
}
