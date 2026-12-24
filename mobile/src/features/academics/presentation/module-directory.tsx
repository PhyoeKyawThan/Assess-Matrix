import { LocaleText, Text } from "@/shared/i18n/localized-text";
import { Platform, View } from "react-native";

import { IconButton } from "@/shared/components/icon-button";
import { useI18n } from "@/shared/i18n/i18n-provider";
import { spacing, type Palette } from "@/shared/theme/tokens";

import type { CatalogRow } from "../data/catalog-api";

export function ModuleDirectory({ rows, palette, edit, remove }: {
  rows: CatalogRow[]; palette: Palette; edit?: (row: CatalogRow) => void; remove?: (row: CatalogRow) => void;
}) {
  const { t } = useI18n();
  const actions = edit || remove;
  const programs = (row: CatalogRow) => Array.isArray(row.program_codes) ? row.program_codes.join(", ") : row.program_codes || "—";
  if (Platform.OS === "web") return <div className="am-table-wrap">
    <table className="am-table" role="table" aria-label={t("Modules")}>
      <thead role="rowgroup"><tr role="row">
        <th scope="col" role="columnheader"><LocaleText>Module code</LocaleText></th><th scope="col" role="columnheader"><LocaleText>Module name</LocaleText></th>
        <th scope="col" role="columnheader"><LocaleText>Semester</LocaleText></th>
        <th scope="col" role="columnheader"><LocaleText>Programs</LocaleText></th>
        {actions && <th scope="col" role="columnheader"><LocaleText>Actions</LocaleText></th>}
      </tr></thead>
      <tbody role="rowgroup">{rows.map((row) => <tr key={row.id} role="row">
        <th scope="row" role="rowheader">{row.code}</th>
        <td role="cell" data-label={t("Module name")}>{row.title}</td>
        <td role="cell" data-label={t("Semester")}>{row.semester}</td>
        <td role="cell" data-label={t("Programs")}>{programs(row)}</td>
        {actions && <td role="cell" data-label="Actions"><div className="am-icon-actions">
          {edit && <IconButton name="edit" label={t("Edit {name}", { name: String(row.code ?? "") })} palette={palette} onPress={() => edit(row)} />}
          {remove && <IconButton name="delete" label={t("Delete {name}", { name: String(row.code ?? "") })} palette={palette} danger onPress={() => remove(row)} />}
        </div></td>}
      </tr>)}</tbody>
    </table>
  </div>;

  return <View style={{ gap: spacing.md }}>
    {rows.map((row) => <View key={row.id} style={{
      gap: spacing.sm, backgroundColor: palette.surface, borderColor: palette.border,
      borderWidth: 1, borderRadius: 14, padding: spacing.lg,
    }}>
      <View style={{ flexDirection: "row", alignItems: "flex-start", justifyContent: "space-between", gap: spacing.sm }}>
        <View style={{ flex: 1, gap: spacing.xs }}>
          <Text style={{ color: palette.text, fontSize: 17, fontWeight: "700" }}>{row.title}</Text>
          <Text style={{ color: palette.muted, fontWeight: "600" }}>{row.code}</Text>
        </View>
        <Text style={{ color: palette.onBrandTint, backgroundColor: palette.brandTint, overflow: "hidden", paddingHorizontal: 10,
          paddingVertical: 5, borderRadius: 20, fontSize: 12, fontWeight: "700" }}>Semester {row.semester}</Text>
      </View>
      <View style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between", paddingTop: spacing.sm,
        borderTopWidth: 1, borderColor: palette.border }}>
        <Text style={{ color: palette.muted }}>{programs(row)}</Text>
        <View style={{ flexDirection: "row", gap: spacing.xs }}>
          {edit && <IconButton name="edit" label={`Edit ${row.code}`} palette={palette} onPress={() => edit(row)} />}
          {remove && <IconButton name="delete" label={`Delete ${row.code}`} palette={palette} danger onPress={() => remove(row)} />}
        </View>
      </View>
    </View>)}
  </View>;
}
