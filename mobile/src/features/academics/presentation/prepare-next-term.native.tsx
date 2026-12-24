import { useEffect, useMemo, useState } from "react";
import { Pressable, ScrollView, StyleSheet, View } from "react-native";
import { Picker } from "@react-native-picker/picker";
import { authenticatedFetch } from "@/features/auth/data/authenticated-fetch";
import { readJson } from "@/shared/api/client";
import type { TermPreparationChoice, TermPreparationInput, TermPreparationPage, TermPreparationReceipt, TermPreparationRow } from "@/shared/api/generated";
import { Text, TextInput } from "@/shared/i18n/localized-text";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { spacing } from "@/shared/theme/tokens";
import { PageNavigation } from "@/shared/components/page-navigation";
import { problem, useAcademicTerms } from "./web-placement";

type Terms = Pick<TermPreparationInput, "source_period_id" | "target_period_id">;
type Choices = Record<string, TermPreparationChoice>;
const empty = { search: "", status: "" };

function initialize(rows: TermPreparationRow[]): Choices {
  return Object.fromEntries(rows.filter((row) => !row.target_enrollment_id).map((row) => {
    const outcome: TermPreparationChoice["outcome"] = row.saved_outcome
      ? row.saved_outcome === "PROMOTE" && row.target_program_options.length ? "PROMOTE" : "PENDING"
      : row.target_program_options.length ? "PROMOTE" : "PENDING";
    const program = row.target_program_options.length === 1 ? row.target_program_options[0] : undefined;
    return [row.source_enrollment_id, { source_enrollment_id: row.source_enrollment_id, outcome,
      ...(outcome === "PROMOTE" && program && row.program !== program
        ? { target_program_code: program as "CS" | "CT" } : {}) }];
  }));
}

export function PrepareNextTerm() {
  const { palette } = useAppTheme(); const { periods, error: periodsError } = useAcademicTerms();
  const [source, setSource] = useState(""); const [target, setTarget] = useState("");
  const [terms, setTerms] = useState<Terms>(); const [draft, setDraft] = useState(empty);
  const [applied, setApplied] = useState(empty); const [page, setPage] = useState(1);
  const [data, setData] = useState<TermPreparationPage>(); const [edits, setEdits] = useState<Choices>({});
  const [error, setError] = useState(""); const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false); const [revision, setRevision] = useState(0);
  const styles = useMemo(() => makeStyles(palette), [palette]);
  const sourcePeriod = periods?.find((period) => period.id === source);
  const targetPeriods = periods?.filter((period) => sourcePeriod && Date.parse(period.starts_at) >= Date.parse(sourcePeriod.ends_at));

  useEffect(() => {
    if (!terms) return;
    let active = true; const params = new URLSearchParams({ ...terms, page: String(page), page_size: "20" });
    if (applied.search.trim()) params.set("search", applied.search.trim());
    if (applied.status) params.set("status", applied.status);
    void authenticatedFetch(`/term-preparation/?${params}`).then(readJson<TermPreparationPage>)
      .then((result) => { if (active) setData(result); }).catch((caught: unknown) => { if (active) setError(problem(caught)); });
    return () => { active = false; };
  }, [terms, page, applied, revision]);

  const choices = { ...initialize(data?.results ?? []), ...edits };
  const rows = (data?.results ?? []).filter((row) => !row.target_enrollment_id);

  async function save() {
    if (!terms || !rows.length || busy) return;
    if (rows.some((row) => row.target_program_options.length > 1 && choices[row.source_enrollment_id]?.outcome === "PROMOTE" && !choices[row.source_enrollment_id]?.target_program_code)) {
      setError("Choose CS or CT for each CST student moving from semester 2."); return;
    }
    setBusy(true); setError("");
    try {
      const payload: TermPreparationInput = { ...terms, choices: rows.map((row) => {
        const choice = choices[row.source_enrollment_id] ?? {
          source_enrollment_id: row.source_enrollment_id, outcome: "PENDING" as const,
        };
        return { source_enrollment_id: choice.source_enrollment_id, outcome: choice.outcome,
          ...(choice.outcome === "PROMOTE" ? {target_section:choice.target_section?.trim() ?? ""} : {}), ...(choice.target_program_code ? { target_program_code: choice.target_program_code } : {}) };
      }) };
      const response = await authenticatedFetch("/term-preparation/", { method: "POST", body: JSON.stringify(payload) });
      const receipt = await readJson<TermPreparationReceipt>(response);
      const placed = receipt.results.filter((result) => result.enrollment_id).length;
      setNotice(`${placed} placements created; ${receipt.results.length - placed} reviews saved as pending.`);
      setEdits({}); setData(undefined); setPage(1); setRevision((count) => count + 1);
    } catch (caught) { setError(problem(caught)); }
    finally { setBusy(false); }
  }

  return <ScrollView contentContainerStyle={styles.page}>
    <Text style={styles.title}>Prepare Next Term</Text>
    <Text style={styles.muted}>Staff decide term placement manually. Marks do not determine advancement.</Text>
    {(error || periodsError) && <Text accessibilityRole="alert" style={styles.error}>{error || periodsError}</Text>}
    {!!notice && <Text accessibilityRole="alert" style={styles.notice}>{notice}</Text>}
    {!terms ? <View style={styles.card}><Text style={styles.heading}>Choose terms</Text>
      <Text style={styles.label}>Source term</Text><View style={styles.pickerBox}><Picker selectedValue={source} onValueChange={(value) => { setSource(value); setTarget(""); }} style={styles.picker}>
        <Picker.Item label="Select source term" value="" />{periods?.map((period) => <Picker.Item key={period.id} label={period.label} value={period.id} />)}
      </Picker></View>
      <Text style={styles.label}>Target term</Text><View style={styles.pickerBox}><Picker selectedValue={target} enabled={!!source} onValueChange={setTarget} style={styles.picker}>
        <Picker.Item label="Select later term" value="" />{targetPeriods?.map((period) => <Picker.Item key={period.id} label={period.label} value={period.id} />)}
      </Picker></View>
      <Action label="Review students" disabled={!source || !target} onPress={() => { setTerms({ source_period_id: source, target_period_id: target }); setNotice(""); setError(""); }} styles={styles} />
    </View> : <View style={styles.card}><Text style={styles.heading}>{sourcePeriod?.label} → {periods?.find((period) => period.id === target)?.label}</Text>
      <Text style={styles.label}>Search students</Text><TextInput value={draft.search} onChangeText={(search) => setDraft({ ...draft, search })} style={styles.input} />
      <Text style={styles.label}>Review status</Text><View style={styles.pickerBox}><Picker selectedValue={draft.status} onValueChange={(status) => setDraft({ ...draft, status })} style={styles.picker}>
        <Picker.Item label="All students" value="" /><Picker.Item label="Unreviewed" value="UNREVIEWED" /><Picker.Item label="Promoted" value="PROMOTE" /><Picker.Item label="Pending" value="PENDING" /><Picker.Item label="Already enrolled" value="ENROLLED" />
      </Picker></View>
      <View style={styles.actions}><Action label="Apply filters" onPress={() => { setData(undefined); setPage(1); setApplied({ ...draft }); }} styles={styles} /><Action label="Change terms" onPress={() => { setTerms(undefined); setData(undefined); }} styles={styles} /></View>
      {!data && !error && <Text style={styles.muted}>Loading students…</Text>}
      {data?.results.map((row) => <StudentCard key={row.source_enrollment_id} row={row} choice={choices[row.source_enrollment_id]} onChange={(choice) => setEdits((current) => ({ ...current, [row.source_enrollment_id]: choice }))} styles={styles} />)}
      {data && (data.previous || data.next) && <PageNavigation page={page} previous={!!data.previous} next={!!data.next}
        caption={<Text style={styles.muted}>{data.count} students</Text>}
        onChange={(value) => { setPage(value); setData(undefined); }} />}
      {data && <Action label={busy ? "Saving…" : "Save staff decisions"} disabled={busy || !rows.length} onPress={() => void save()} styles={styles} />}
    </View>}
  </ScrollView>;
}

function StudentCard({ row, choice, onChange, styles: s }: { row: TermPreparationRow; choice?: TermPreparationChoice; onChange: (choice: TermPreparationChoice) => void; styles: ReturnType<typeof makeStyles> }) {
  if (row.target_enrollment_id) return <View style={s.student}><Text style={s.name}>{row.student_name || row.username}</Text><Text style={s.success}>Already enrolled</Text></View>;
  if (!choice) return null;
  return <View style={s.student}><Text style={s.name}>{row.student_name || row.username}</Text>
    <Text style={s.muted}>{row.username} · {row.program} {row.section} · Semester {row.semester} · Roll {row.roll_number}</Text>
    <Text style={s.label}>Decision</Text><View style={s.pickerBox}><Picker selectedValue={choice.outcome} onValueChange={(outcome: "PROMOTE" | "PENDING") => onChange({ source_enrollment_id: row.source_enrollment_id, outcome })} enabled={row.target_program_options.length > 0} style={s.picker}>
      <Picker.Item label="Pending" value="PENDING" /><Picker.Item label="Promote" value="PROMOTE" />
    </Picker></View>
    {row.target_program_options.length > 1 && choice.outcome === "PROMOTE" && <><Text style={s.label}>Target program</Text><View style={s.pickerBox}><Picker selectedValue={choice.target_program_code ?? ""} onValueChange={(program) => onChange({ ...choice, target_program_code: program as "CS" | "CT" })} style={s.picker}>
      <Picker.Item label="Select CS or CT" value="" />{row.target_program_options.map((program) => <Picker.Item key={program} label={program} value={program} />)}
    </Picker></View></>}
    {choice.outcome === "PROMOTE" && <>
      <Text style={s.label}>Target section (optional)</Text>
      <TextInput style={s.input} maxLength={12} value={choice.target_section ?? ""}
        onChangeText={target_section=>onChange({...choice,target_section})}/>

    </>}
    {!row.target_program_options.length && <Text style={s.muted}>No next semester is available in the module catalog.</Text>}
  </View>;
}

function Action({ label, onPress, disabled, styles: s }: { label: string; onPress: () => void; disabled?: boolean; styles: ReturnType<typeof makeStyles> }) {
  return <Pressable accessibilityRole="button" disabled={disabled} onPress={onPress} style={[s.button, disabled && s.disabled]}><Text style={s.buttonText}>{label}</Text></Pressable>;
}

function makeStyles(p: ReturnType<typeof useAppTheme>["palette"]) {
  return StyleSheet.create({ page: { gap: spacing.md, padding: spacing.md, backgroundColor: p.background },
    title: { color: p.text, fontSize: 24, fontWeight: "700" }, heading: { color: p.text, fontSize: 18, fontWeight: "700" },
    muted: { color: p.muted }, label: { color: p.text, fontWeight: "600", marginTop: spacing.sm },
    card: { gap: spacing.sm, backgroundColor: p.surface, borderColor: p.border, borderWidth: 1, borderRadius: 14, padding: spacing.md },
    student: { gap: spacing.xs, backgroundColor: p.background, borderColor: p.border, borderWidth: 1, borderRadius: 12, padding: spacing.md },
    name: { color: p.text, fontWeight: "700" }, success: { color: p.success }, error: { color: p.error }, notice: { color: p.success },
    input: { color: p.text, backgroundColor: p.background, borderColor: p.border, borderWidth: 1, borderRadius: 10, minHeight: 44, paddingHorizontal: spacing.sm },
    pickerBox: { backgroundColor: p.background, borderColor: p.border, borderWidth: 1, borderRadius: 10, overflow: "hidden" }, picker: { color: p.text },
    actions: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
    button: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: 10, backgroundColor: p.action, alignItems: "center", justifyContent: "center" },
    buttonText: { color: p.onAction, fontWeight: "700" }, disabled: { opacity: 0.45 },
  });
}
