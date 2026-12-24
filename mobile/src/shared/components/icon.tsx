import { Platform, Text, View } from "react-native";

export type IconName =
  | "menu" | "overview" | "users" | "students" | "academics" | "modules" | "teaching"
  | "assessments" | "results" | "analytics" | "tasks" | "progress" | "inbox"
  | "reports" | "verification" | "enrollment" | "history" | "prepare" | "more"
  | "search" | "filter" | "add" | "edit" | "delete" | "save" | "close"
  | "check" | "alert" | "clock" | "calendar" | "upload" | "download" | "retry"
  | "signOut" | "sun" | "moon" | "back" | "next" | "chevron";

const paths: Record<IconName, string[]> = {
  menu: ["M3 6h18M3 12h18M3 18h18"],
  overview: ["M3 3h8v8H3z", "M13 3h8v5h-8z", "M13 10h8v11h-8z", "M3 13h8v8H3z"],
  users: ["M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2", "M10 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8", "M20 21v-2a4 4 0 0 0-3-3.87", "M16 3.13a4 4 0 0 1 0 7.75"],
  students: ["M22 10 12 5 2 10l10 5 10-5Z", "M6 12v5c3.3 2.7 8.7 2.7 12 0v-5", "M22 10v6"],
  academics: ["m12 3 9 5-9 5-9-5 9-5Z", "m3 12 9 5 9-5", "m3 16 9 5 9-5"],
  modules: ["M4 4h7v7H4z", "M13 4h7v7h-7z", "M4 13h7v7H4z", "M13 13h7v7h-7z"],
  teaching: ["M4 19.5A2.5 2.5 0 0 1 6.5 17H20", "M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2Z", "M8 7h8", "M8 11h7"],
  assessments: ["M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z", "M14 2v6h6", "M8 13h8", "M8 17h6"],
  results: ["M9 12l2 2 4-4", "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20Z"],
  analytics: ["M3 3v18h18", "M18 17V9", "M13 17V5", "M8 17v-3"],
  tasks: ["M9 11l3 3L22 4", "M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"],
  progress: ["M12 8v4l3 2", "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0Z"],
  inbox: ["M4 4h16v16H4z", "M4 13h4l2 3h4l2-3h4"],
  reports: ["M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z", "M14 2v6h6", "M8 13h8", "M8 17h8"],
  verification: ["M9 12l2 2 4-4", "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20Z"],
  enrollment: ["M8 2v4", "M16 2v4", "M3 10h18", "M5 4h14a2 2 0 0 1 2 2v14H3V6a2 2 0 0 1 2-2Z", "m9 16 2 2 4-4"],
  history: ["M3 12a9 9 0 1 0 2.6-6.4L3 8", "M3 3v5h5", "M12 7v5l3 2"],
  prepare: ["M12 3v18", "m5 10 7-7 7 7", "M5 14v5a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-5"],
  more: ["M5 12h.01", "M12 12h.01", "M19 12h.01"],
  search: ["M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16Z", "m21 21-4.3-4.3"],
  filter: ["M4 7h16", "M7 12h10", "M10 17h4"],
  add: ["M12 5v14", "M5 12h14"],
  edit: ["M12 20h9", "M16.5 3.5a2.1 2.1 0 0 1 3 3L8 18l-4 1 1-4Z"],
  delete: ["M3 6h18", "M8 6V4h8v2", "m19 6-1 14H6L5 6", "M10 11v5", "M14 11v5"],
  save: ["M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2Z", "M17 21v-8H7v8", "M7 3v5h8"],
  close: ["m18 6-12 12", "m6 6 12 12"],
  check: ["m5 12 4 4L19 6"],
  alert: ["M10.3 3.9 2.4 17.5A2 2 0 0 0 4.1 20h15.8a2 2 0 0 0 1.7-2.5L13.7 3.9a2 2 0 0 0-3.4 0Z", "M12 9v4", "M12 17h.01"],
  clock: ["M12 8v4l3 2", "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0Z"],
  calendar: ["M8 2v4", "M16 2v4", "M3 10h18", "M5 4h14a2 2 0 0 1 2 2v14H3V6a2 2 0 0 1 2-2Z"],
  upload: ["M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4", "m17 8-5-5-5 5", "M12 3v12"],
  download: ["M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4", "m7 10 5 5 5-5", "M12 15V3"],
  retry: ["M20 7v5h-5", "M4 17v-5h5", "M5.6 9A7 7 0 0 1 18 6l2 6", "M4 12l2 6a7 7 0 0 0 12.4-3"],
  signOut: ["M10 17l5-5-5-5", "M15 12H3", "M12 3h6a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-6"],
  sun: ["M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8Z", "M12 2v2", "M12 20v2", "m4.93 4.93 1.42 1.42", "m17.65 17.65 1.42 1.42", "M2 12h2", "M20 12h2", "m6.35 17.65-1.42 1.42", "m19.07 4.93-1.42 1.42"],
  moon: ["M20.9 13A9 9 0 0 1 11 3.1 9 9 0 1 0 20.9 13Z"],
  back: ["M19 12H5", "m12 19-7-7 7-7"],
  next: ["M5 12h14", "m12 5 7 7-7 7"],
  chevron: ["m9 18 6-6-6-6"],
};

const glyphs: Record<IconName, string> = {
  menu: "☰", overview: "▦", users: "♙", students: "♟", academics: "▤", modules: "▦", teaching: "▣",
  assessments: "▤", results: "✓", analytics: "▥", tasks: "☷", progress: "◷", inbox: "▱",
  reports: "▧", verification: "✓", enrollment: "▦", history: "◴", prepare: "↗", more: "···",
  search: "⌕", filter: "☷", add: "+", edit: "✎", delete: "▤", save: "▣", close: "×",
  check: "✓", alert: "!", clock: "◷", calendar: "▦", upload: "↑", download: "↓", retry: "↻",
  signOut: "↪", sun: "☼", moon: "☾", back: "←", next: "→", chevron: "›",
};

export function Icon({ name, size = 18, color = "currentColor" }: {
  name: IconName; size?: number; color?: string;
}) {
  if (Platform.OS === "web") return <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24"
    fill="none" stroke={color} strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" focusable="false">
    {paths[name].map((d, index) => <path key={index} d={d} />)}
  </svg>;
  if (name === "edit") return <View accessibilityElementsHidden importantForAccessibility="no-hide-descendants"
    style={{ width: size, height: size, alignItems: "center", justifyContent: "center" }}>
    <View style={{ width: 4, height: size * .76, borderWidth: 1.5, borderColor: color, borderRadius: 1,
      transform: [{ rotate: "42deg" }] }} />
  </View>;
  if (name === "delete") return <View accessibilityElementsHidden importantForAccessibility="no-hide-descendants"
    style={{ width: size, height: size, alignItems: "center", justifyContent: "flex-end", paddingBottom: 2 }}>
    <View style={{ width: size * .78, height: 2, borderRadius: 1, backgroundColor: color, position: "absolute", top: 2 }} />
    <View style={{ width: size * .34, height: 2, borderRadius: 1, backgroundColor: color, position: "absolute", top: 0 }} />
    <View style={{ width: size * .64, height: size * .7, borderWidth: 1.5, borderColor: color, borderBottomLeftRadius: 3,
      borderBottomRightRadius: 3, flexDirection: "row", justifyContent: "space-evenly", alignItems: "center" }}>
      <View style={{ width: 1, height: size * .34, backgroundColor: color }} />
      <View style={{ width: 1, height: size * .34, backgroundColor: color }} />
    </View>
  </View>;
  return <Text accessibilityElementsHidden importantForAccessibility="no-hide-descendants"
    style={{ width: size + 3, textAlign: "center", fontSize: size, lineHeight: size + 2, color }}>{glyphs[name]}</Text>;
}
