import { useEffect, useState } from "react";
import { FlatList, Pressable, ScrollView, StyleSheet, View } from "react-native";
import { authenticatedFetch } from "@/features/auth/data/authenticated-fetch";
import { readJson } from "@/shared/api/client";
import type { EnrollmentStudentOption, EnrollmentStudentOptionPage, HistorySemester, StudentHistoryPage } from "@/shared/api/generated";
import { Icon } from "@/shared/components/icon";
import { PageNavigation } from "@/shared/components/page-navigation";
import { Text, TextInput } from "@/shared/i18n/localized-text";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { spacing } from "@/shared/theme/tokens";

async function get<T>(path: string): Promise<T> { return readJson<T>(await authenticatedFetch(path)); }
function studentLabel(student: EnrollmentStudentOption) { return student.name ? `${student.name} (${student.username})` : student.username; }

export function StudentHistoryScreen() {
  const { palette } = useAppTheme();
  const [input, setInput] = useState(""); const [query, setQuery] = useState("");
  const [matches, setMatches] = useState<EnrollmentStudentOptionPage>(); const [matchPage, setMatchPage] = useState(1);
  const [selected, setSelected] = useState<EnrollmentStudentOption>(); const [history, setHistory] = useState<StudentHistoryPage>();
  const [historyPage, setHistoryPage] = useState(1); const [error, setError] = useState("");
  useEffect(() => {
    if (!query) return;
    let active = true;
    const params = new URLSearchParams({ search: query, page: String(matchPage) });
    void get<EnrollmentStudentOptionPage>(`/students/history-options/?${params}`)
      .then((data) => { if (active) setMatches(data); })
      .catch((caught: unknown) => { if (active) setError(caught instanceof Error ? caught.message : "Could not search students."); });
    return () => { active = false; };
  }, [query, matchPage]);
  useEffect(() => {
    if (!selected) return;
    let active = true;
    void get<StudentHistoryPage>(`/students/${selected.id}/academic-history/?page=${historyPage}`)
      .then((data) => { if (active) setHistory(data); })
      .catch((caught: unknown) => { if (active) setError(caught instanceof Error ? caught.message : "Could not load history."); });
    return () => { active = false; };
  }, [selected, historyPage]);
  const s = makeStyles(palette);
  function search() { const value = input.trim(); if (!value) return; setSelected(undefined); setHistory(undefined); setQuery(value); setMatchPage(1); setError(""); }
  return <ScrollView style={s.page} contentContainerStyle={s.content} keyboardShouldPersistTaps="handled">
    <View style={s.heading}><View style={s.headingIcon}><Icon name="history" size={22} color={palette.action} /></View>
      <View><Text style={s.title}>Student history</Text><Text style={s.muted}>Review recorded semester placements and released marks</Text></View></View>
    <View style={s.card}><Text style={s.label}>Student username or full name</Text>
      <TextInput style={s.input} value={input} onChangeText={setInput} placeholder="Search students" maxLength={301} onSubmitEditing={search} returnKeyType="search" />
      <Pressable accessibilityRole="button" disabled={!input.trim()} onPress={search} style={[s.primary, !input.trim() && s.disabled]}>
        <Icon name="search" color={palette.onAction} /><Text style={s.primaryText}>Search</Text></Pressable>
    </View>
    {!!error && <View style={s.errorBox}><Text style={s.error}>{error}</Text></View>}
    {query && !matches && !error && <Text style={s.muted}>Searching…</Text>}
    {!!matches && <>
      <Text style={s.sectionTitle}>Matching students ({matches.count})</Text>
      {!matches.results.length ? <Text style={s.muted}>No students found.</Text> : <FlatList scrollEnabled={false} data={matches.results} keyExtractor={(item) => item.id}
          contentContainerStyle={{ gap: spacing.sm }} renderItem={({ item }) => <Pressable accessibilityRole="button" onPress={() => { setError(""); setHistory(undefined); setSelected(item); setHistoryPage(1); }} style={[s.studentOption, selected?.id === item.id && s.selected]}>
          <Icon name="students" color={palette.action} /><Text style={s.body}>{studentLabel(item)}</Text><Icon name="chevron" color={palette.muted} /></Pressable>} />}
      {(matches.previous || matches.next) && <PageNavigation page={matchPage} previous={!!matches.previous} next={!!matches.next}
        onChange={(value) => { setMatches(undefined); setMatchPage(value); }} />}
    </>}
    {selected && <>
      <Text style={s.sectionTitle}>{studentLabel(selected)}</Text>
      {!history && !error && <Text style={s.muted}>Loading history…</Text>}
      {history && (history.results.length
        ? history.results.map((semester) => <SemesterCard key={semester.id} semester={semester} palette={palette} styles={s} />)
        : <Text style={s.muted}>No semester placements recorded.</Text>)}
      {history && (history.previous || history.next) && <PageNavigation page={historyPage} previous={!!history.previous} next={!!history.next}
        onChange={(value) => { setHistory(undefined); setHistoryPage(value); }} />}
    </>}
  </ScrollView>;
}

function SemesterCard({ semester, palette, styles: s }: { semester: HistorySemester; palette: ReturnType<typeof useAppTheme>["palette"]; styles: ReturnType<typeof makeStyles> }) {
  return <View style={s.card}>
    <Text style={s.sectionTitle}>{semester.academic_year} · Term {semester.term}</Text>
    <Text style={s.muted}>{semester.program} {semester.section} Semester {semester.semester} · Roll {semester.roll_number}</Text>
    {!semester.modules.length ? <Text style={s.muted}>No module enrollments recorded.</Text> : semester.modules.map((module) => <View key={module.code} style={s.moduleCard}>
      <View style={s.moduleHeading}><Icon name="modules" color={palette.action} /><Text style={s.bodyStrong}>{module.code} · {module.title}</Text></View>
      {module.marks.map((mark, index) => <View key={`${mark.title}-${index}`} style={s.markRow}>
        <Text style={s.body}>{mark.title}</Text><Text style={s.muted}>{mark.raw_mark === null ? mark.status : `${mark.raw_mark} / ${mark.maximum_mark}`}</Text>
        {!!mark.feedback && <Text style={s.muted}>{mark.feedback}</Text>}
      </View>)}
      {!!module.marks.length && <View style={s.resultRow}><Text style={s.muted}>Released marks</Text></View>}
      <View style={s.resultRow}><Text style={s.muted}>Module result</Text><Text style={s.bodyStrong}>{module.total !== null ? `${module.total} / ${module.allocation} · Locked` : module.result_status ?? "Pending"}</Text></View>
    </View>)}
  </View>;
}

function makeStyles(p: ReturnType<typeof useAppTheme>["palette"]) { return StyleSheet.create({ page: { flex: 1, backgroundColor: p.background }, content: { gap: spacing.md, paddingBottom: spacing.xl }, heading: { flexDirection: "row", alignItems: "center", gap: spacing.md }, headingIcon: { width: 44, height: 44, borderRadius: 14, backgroundColor: p.brandTint, alignItems: "center", justifyContent: "center" }, title: { color: p.text, fontSize: 23, fontWeight: "800" }, sectionTitle: { color: p.text, fontSize: 17, fontWeight: "700" }, muted: { color: p.muted, fontSize: 14, lineHeight: 20 }, body: { color: p.text, flex: 1 }, bodyStrong: { color: p.text, flex: 1, fontWeight: "700" }, label: { color: p.text, fontWeight: "600" }, input: { minHeight: 46, borderWidth: 1, borderColor: p.border, borderRadius: 10, paddingHorizontal: spacing.md, color: p.text, backgroundColor: p.background }, card: { padding: spacing.md, gap: spacing.sm, backgroundColor: p.surface, borderWidth: 1, borderColor: p.border, borderRadius: 16 }, primary: { minHeight: 44, flexDirection: "row", gap: spacing.xs, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md, borderRadius: 10, backgroundColor: p.action }, primaryText: { color: p.onAction, fontWeight: "700" }, secondary: { minHeight: 42, justifyContent: "center", paddingHorizontal: spacing.md, borderRadius: 10, borderWidth: 1, borderColor: p.border, backgroundColor: p.surface }, paging: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" }, studentOption: { minHeight: 48, paddingHorizontal: spacing.md, flexDirection: "row", gap: spacing.sm, alignItems: "center", borderRadius: 12, borderWidth: 1, borderColor: p.border, backgroundColor: p.surface }, selected: { borderColor: p.action, backgroundColor: p.brandTint }, moduleCard: { gap: spacing.xs, padding: spacing.sm, borderRadius: 12, borderWidth: 1, borderColor: p.border, backgroundColor: p.background }, moduleHeading: { flexDirection: "row", alignItems: "center", gap: spacing.sm }, markRow: { paddingLeft: spacing.md, paddingVertical: spacing.xs, borderTopWidth: StyleSheet.hairlineWidth, borderTopColor: p.border, gap: 2 }, resultRow: { flexDirection: "row", justifyContent: "space-between", gap: spacing.sm, borderTopWidth: StyleSheet.hairlineWidth, borderTopColor: p.border, paddingTop: spacing.xs }, errorBox: { padding: spacing.md, borderRadius: 12, borderWidth: 1, borderColor: p.error }, error: { color: p.error }, disabled: { opacity: 0.45 } }); }
