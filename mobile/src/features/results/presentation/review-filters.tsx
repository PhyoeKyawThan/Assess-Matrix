import { Picker } from "@react-native-picker/picker";
import { useState } from "react";
import { Pressable, View } from "react-native";
import { Text, TextInput } from "@/shared/i18n/localized-text";
import { useI18n } from "@/shared/i18n/i18n-provider";
import { useAppTheme } from "@/shared/theme/theme-provider";

const fields = [
  ["academic_year", "Academic year", []],
  ["term", "Term", ["1", "2"]],
  ["semester", "Semester", Array.from({ length: 10 }, (_, i) => String(i + 1))],
  ["program_code", "Program", ["CST", "CS", "CT"]],
  ["section", "Section", []],
  ["module_code", "Module code", []],
  ["status", "Sheet status", ["SUBMITTED", "RETURNED", "VERIFIED", "LOCKED"]],
] as const;
const labels: Record<string,string> = { SUBMITTED: "Awaiting verification", RETURNED: "Returned", VERIFIED: "Verified", LOCKED: "Locked" };

export type Filters = Record<string, string>;
export function ReviewFilters({ initial, apply }: { initial: Filters; apply: (filters: Filters) => void }) {
  const { palette } = useAppTheme();
  const { t } = useI18n();
  const [values, setValues] = useState(initial);
  return <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 12, alignItems: "flex-end" }}>
    {fields.map(([key, label, options]) => {
      const update = (value: string) => setValues(previous => ({ ...previous, [key]: value }));
      return <View key={key} style={{ flexGrow: 1, flexBasis: 170, gap: 4 }}>
        <Text>{label}</Text>
        {options.length ? <Picker accessibilityLabel={t(label)} selectedValue={values[key] ?? ""}
          style={{ color: palette.text, backgroundColor: palette.surface, minHeight: 46 }}
          dropdownIconColor={palette.text} onValueChange={update}>
          <Picker.Item label={t("All")} value="" />
          {options.map(value => <Picker.Item key={value} label={t(labels[value] ?? value)} value={value} />)}
        </Picker> : <TextInput accessibilityLabel={label} value={values[key] ?? ""} onChangeText={update} />}
      </View>;
    })}
    {["Apply filters", "Clear filters"].map((label, index) =>
      <Pressable key={label} accessibilityRole="button" onPress={() => {
        if (index) setValues({});
        apply(index ? {} : { ...values });
      }} style={{ borderWidth: 1, borderColor: palette.border, borderRadius: 8, padding: 12, minHeight: 46 }}>
        <Text>{label}</Text>
      </Pressable>)}
  </View>;
}

