import { useState } from "react";
import { View } from "react-native";

import type { AcademicImportCount, AcademicImportPreview } from "@/shared/api/generated/types.gen";
import { PageNavigation } from "@/shared/components/page-navigation";
import { useI18n } from "@/shared/i18n/i18n-provider";
import { Text } from "@/shared/i18n/localized-text";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { spacing } from "@/shared/theme/tokens";

import { resourceLabels, totals } from "../domain/workbook";

export function Summary({ rows }: { rows: AcademicImportCount[] }) {
  const { palette } = useAppTheme();
  const { t } = useI18n();
  const total = totals(rows);
  const row = (key: string, name: string, values: (string | number)[], strong = false) => {
    const style = { fontWeight: strong ? "700" as const : "400" as const, fontSize: 13 };
    return <View key={key} style={{ flexDirection: "row", alignItems: "center", gap: 4, paddingVertical: 8,
      borderBottomWidth: 1, borderColor: palette.border }}>
      <Text style={[style, { flex: 1.7 }]}>{name}</Text>
      {values.map((value, index) => <Text key={index} style={[style, { flex: 1, textAlign: "right",
        fontVariant: ["tabular-nums"] }]}>{value}</Text>)}
    </View>;
  };
  return <View>
    {row("heading", "Records", [t("New"), t("Updated"), t("Skipped")], true)}
    {rows.map((item) => row(item.resource, resourceLabels[item.resource] ?? item.resource,
      [item.created, item.updated, item.skipped]))}
    {row("total", "Total", [total.created, total.updated, total.skipped], true)}
  </View>;
}

export function WorkbookReview({ preview }: { preview: AcademicImportPreview }) {
  const { palette } = useAppTheme();
  const { t } = useI18n();
  const [page, setPage] = useState(1);
  const hasIssues = preview.issues.length > 0;
  const items = hasIssues ? preview.issues : preview.changes;
  const limit = 10;
  return <View style={{ gap: spacing.md }}>
    {hasIssues ? <Text accessibilityRole="alert" style={{ color: palette.error, fontWeight: "700", lineHeight: 22 }}>
      {t("Fix {count} issues in Excel and choose the corrected file. Nothing was saved.", { count: items.length })}
    </Text> : <Summary rows={preview.summary} />}
    {!hasIssues && items.length > 0 && <Text style={{ fontWeight: "700" }}>Review changes</Text>}
    {items.slice((page - 1) * limit, page * limit).map((item, index) => (
      <View key={index} style={{ gap: 4, paddingLeft: spacing.md, borderLeftWidth: 3,
        borderColor: hasIssues ? palette.error : palette.action }}>
        <Text selectable style={{ fontWeight: "600", fontSize: 13 }}>
          {t("{sheet} · Row {row} · {field}", item)}
        </Text>
        {"message" in item ? <Text selectable style={{ lineHeight: 21 }}>{item.message}</Text>
          : <Text selectable style={{ lineHeight: 21 }}>
            {t("{key} · {before} → {after}", { key: item.key, before: item.before || "—", after: item.after })}
          </Text>}
      </View>
    ))}
    {items.length > limit && <PageNavigation page={page} previous={page > 1}
      next={page * limit < items.length} onChange={setPage} />}
  </View>;
}
