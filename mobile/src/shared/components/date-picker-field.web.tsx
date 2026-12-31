import type { ChangeEvent } from "react";
import { useAppTheme } from "@/shared/theme/theme-provider";

import { spacing, touchTarget } from "../theme/tokens";
import { fromPickerValue, toPickerValue, type DatePickerFieldProps } from "./date-picker-value";

export function DatePickerField({ id, label, kind, value, onChange, palette, disabled }: DatePickerFieldProps) {
  const { colorScheme } = useAppTheme();
  return (
    <input
      type={kind === "date" ? "date" : "datetime-local"}
      id={id}
      aria-label={label}
      value={toPickerValue(kind, value)}
      disabled={disabled}
      onChange={(event: ChangeEvent<HTMLInputElement>) => onChange(fromPickerValue(kind, event.currentTarget.value))}
      style={{
        colorScheme,
        backgroundColor: palette.surface,
        border: `1px solid ${palette.border}`,
        borderRadius: 6,
        boxSizing: "border-box",
        color: palette.text,
        font: "inherit",
        minHeight: touchTarget,
        minWidth: 0,
        paddingInline: spacing.sm,
        width: "100%",
      }}
    />
  );
}
