import type { Palette } from "../theme/tokens";

export const CAMPUS_TIME_ZONE = "Asia/Yangon";
const CAMPUS_OFFSET = "+06:30";

export type DatePickerFieldProps = {
  label: string;
  id?: string;
  kind: "date" | "datetime";
  value: string;
  onChange: (value: string) => void;
  palette: Palette;
  disabled?: boolean;
};

const campusCalendar = new Intl.DateTimeFormat("en-GB", {
  timeZone: CAMPUS_TIME_ZONE,
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});

export function formatCampusDate(date: Date): string {
  const parts = Object.fromEntries(campusCalendar.formatToParts(date).map(({ type, value }) => [type, value]));
  return `${parts.year?.padStart(4, "0")}-${parts.month}-${parts.day}T${parts.hour}:${parts.minute}`;
}

export function toPickerValue(kind: DatePickerFieldProps["kind"], value: string): string {
  if (kind === "date" || !value) return value;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "" : formatCampusDate(date);
}

export function fromPickerValue(kind: DatePickerFieldProps["kind"], value: string): string {
  return kind === "datetime" && value ? `${value}${CAMPUS_OFFSET}` : value;
}
