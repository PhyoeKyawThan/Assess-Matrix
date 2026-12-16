import { LocaleText, Text } from "@/shared/i18n/localized-text";
import { DateTimePickerAndroid } from "@react-native-community/datetimepicker";
import { useState } from "react";
import { Pressable } from "react-native";
import { useI18n } from "@/shared/i18n/i18n-provider";

import { spacing, touchTarget } from "../theme/tokens";
import { CAMPUS_TIME_ZONE, formatCampusDate, fromPickerValue, toPickerValue, type DatePickerFieldProps } from "./date-picker-value";

export function DatePickerField({ label, kind, value, onChange, palette, disabled }: DatePickerFieldProps) {
  const { t } = useI18n();
  const [error, setError] = useState(false);
  const displayValue = toPickerValue(kind, value).replace("T", " · ");

  function openPicker() {
    setError(false);
    const current = new Date(kind === "date" ? fromPickerValue("datetime", `${value}T12:00`) : value);
    DateTimePickerAndroid.open({
      mode: "date",
      value: Number.isNaN(current.getTime()) ? new Date() : current,
      timeZoneName: CAMPUS_TIME_ZONE,
      onError: () => setError(true),
      onValueChange: (_, date) => {
        if (kind === "date") {
          onChange(formatCampusDate(date).slice(0, 10));
          return;
        }
        DateTimePickerAndroid.open({
          mode: "time",
          value: date,
          timeZoneName: CAMPUS_TIME_ZONE,
          is24Hour: true,
          onError: () => setError(true),
          onValueChange: (_, time) => onChange(fromPickerValue("datetime", formatCampusDate(time))),
        });
      },
    });
  }

  return <>
    <Pressable accessibilityRole="button" accessibilityLabel={t(label)} accessibilityValue={{ text: displayValue }}
      accessibilityState={{ disabled }} disabled={disabled} onPress={openPicker} style={{
        minHeight: touchTarget, justifyContent: "center", borderWidth: 1, borderColor: palette.border,
        borderRadius: 6, backgroundColor: palette.surface, paddingHorizontal: spacing.sm,
      }}>
      <Text style={{ color: displayValue ? palette.text : palette.muted }}>
        {displayValue || (kind === "date" ? t("Select date") : t("Select date and time"))}
      </Text>
    </Pressable>
    {error && <Text accessibilityRole="alert" style={{ color: palette.error }}><LocaleText>Could not open the picker. Try again.</LocaleText></Text>}
  </>;
}
