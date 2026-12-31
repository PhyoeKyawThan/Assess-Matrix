import Feather from "@expo/vector-icons/Feather";
import type { ComponentProps } from "react";

type Props = { size: number; color: string };
export type AppIcon = (props: Props) => React.JSX.Element;
type Name = ComponentProps<typeof Feather>["name"];
const icon = (name: Name): AppIcon => function Icon({size, color}) {
  return <Feather name={name} size={size} color={color} accessibilityElementsHidden importantForAccessibility="no" />;
};

export const ArrowLeftRight = icon("repeat");
export const Bell = icon("bell");
export const BookOpen = icon("book-open");
export const CalendarDays = icon("calendar");
export const ChartColumn = icon("bar-chart-2");
export const CircleUser = icon("user");
export const ClipboardCheck = icon("check-square");
export const ClipboardList = icon("clipboard");
export const FileCheck = icon("file-text");
export const FileSpreadsheet = icon("grid");
export const GraduationCap = icon("award");
export const History = icon("clock");
export const LayoutDashboard = icon("layout");
export const ListTodo = icon("list");
export const LogOut = icon("log-out");
export const Menu = icon("menu");
export const MoreHorizontal = icon("more-horizontal");
export const Upload = icon("upload");
export const Users = icon("users");
export const Eye = icon("eye");
export const EyeOff = icon("eye-off");
export const AlertCircle = icon("alert-circle");
export const CheckCircle = icon("check-circle");
export const RefreshCw = icon("refresh-cw");
