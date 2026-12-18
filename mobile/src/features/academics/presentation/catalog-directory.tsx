import { LocaleText, Text } from "@/shared/i18n/localized-text";
import { Platform, View } from "react-native";

import { IconButton } from "@/shared/components/icon-button";
import { useI18n } from "@/shared/i18n/i18n-provider";
import { spacing, type Palette } from "@/shared/theme/tokens";

import type { CatalogRow } from "../data/catalog-api";
import { catalog, type CatalogResource } from "../domain/catalog";

const names: Record<string, string> = {
  username: "Username", academic_year: "Academic year", section: "Section",
  name: "Name", code: "Code", title: "Name", version: "Version", term: "Term",
  starts_on: "Start date", ends_on: "End date", starts_at: "Starts", ends_at: "Ends",
  program_code: "Program", semester: "Semester", program_name: "Program", state: "Status",
  label: "Details", roll_number: "Roll number", student_name: "Student", reason: "Reason",
  revision: "Revision", allocated_mark: "Allocated marks", module_offering_id: "Module offering",
};

function columnName(resource: CatalogResource, key: string, t: (key: string, params?: Record<string, string | number>) => string) {
  return t(catalog[resource].fields.find((field) => field.key === key)?.label ?? names[key] ??
    key.replaceAll("_", " ").replace(/^./, (letter) => letter.toUpperCase()));
}

function value(row: CatalogRow, key: string, t: (key: string, params?: Record<string, string | number>) => string) {
  const raw = row[key];
  if (key === "section" && raw === "") return t("Unsplit");
  if (key === "term") return t("Term {number}", { number: String(raw) });
  if (raw === null || raw === undefined || raw === "") return "—";
  if (typeof raw === "boolean") return raw ? "Yes" : "No";
  if (Array.isArray(raw)) return raw.join(", ");
  if ((key.endsWith("_at") || key.endsWith("_on")) && typeof raw === "string") {
    const date = new Date(raw);
    if (!Number.isNaN(date.getTime())) return date.toLocaleString(undefined, { timeZone: "Asia/Yangon", dateStyle: "medium" });
  }
  return String(raw);
}

export function CatalogDirectory({ resource, rows, palette, readOnly, onEdit }: {
  resource: CatalogResource; rows: CatalogRow[]; palette: Palette; readOnly: boolean; onEdit: (row: CatalogRow) => void;
}) {
  const { t } = useI18n();
  const fields = catalog[resource].display;
  const actions = !readOnly && catalog[resource].fields.some((field) => field.edit);
  if (Platform.OS === "web") return <div className="am-table-wrap">
    <table className="am-table" role="table" aria-label={t(catalog[resource].label)}>
      <thead role="rowgroup"><tr role="row">
        {fields.map((key) => <th key={key} scope="col" role="columnheader">{columnName(resource, key, t)}</th>)}
        {actions && <th scope="col" role="columnheader"><LocaleText>Actions</LocaleText></th>}
      </tr></thead>
      <tbody role="rowgroup">{rows.map((row) => <tr key={row.id} role="row">
        {fields.map((key) => <td key={key} role="cell" data-label={columnName(resource, key, t)}>{value(row, key, t)}</td>)}
        {actions && <td role="cell" data-label={t("Actions")}><IconButton name="edit" label={t("Edit {name}", { name: labelFor(resource, row, t) })}
          palette={palette} onPress={() => onEdit(row)} /></td>}
      </tr>)}</tbody>
    </table>
  </div>;
  return <View style={{ gap: spacing.md }}>
    {rows.map((row) => <View key={row.id} style={{ gap: spacing.md, padding: spacing.lg, borderRadius: 14,
      borderWidth: 1, borderColor: palette.border, backgroundColor: palette.surface }}>
      <View style={{ flexDirection: "row", alignItems: "flex-start", justifyContent: "space-between", gap: spacing.sm }}>
        <Text style={{ flex: 1, color: palette.text, fontSize: 16, fontWeight: "700" }}>{labelFor(resource, row, t)}</Text>
        {actions && <IconButton name="edit" label={t("Edit {name}", { name: labelFor(resource, row, t) })} palette={palette} onPress={() => onEdit(row)} />}
      </View>
      {fields.slice(1).map((key) => <View key={key} style={{ flexDirection: "row", justifyContent: "space-between", gap: spacing.md }}>
        <Text style={{ color: palette.muted, flex: 1 }}>{columnName(resource, key, t)}</Text>
        <Text style={{ color: palette.text, flex: 1, textAlign: "right" }}>{value(row, key, t)}</Text>
      </View>)}
    </View>)}
  </View>;
}

function labelFor(resource: CatalogResource, row: CatalogRow, t: (key: string, params?: Record<string, string | number>) => string) {
  const first = catalog[resource].display[0];
  if (!first) return t(catalog[resource].label);
  return value(row, first, t);
}
