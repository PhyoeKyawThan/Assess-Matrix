import { LocaleText, Text, TextInput } from "@/shared/i18n/localized-text";
import { useEffect, useState } from "react";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { Pressable, View } from "react-native";

import type { MarkInput, MarkbookRow } from "@/shared/api/generated";
import { spacing, type Palette } from "@/shared/theme/tokens";
import { PageNavigation } from "@/shared/components/page-navigation";

import { loadFeedback, markbook, saveFeedback, saveMarks, transition } from "../data/marking-api";

const statuses: MarkInput["status"][] = ["GRADED", "MISSING", "ABSENT", "EXCUSED"];
const message = (error: unknown) => error instanceof Error ? error.message : "The request failed.";

function Button({ label, palette, onPress, disabled = false, selected = false }: {
  label: string; palette: Palette; onPress: () => void; disabled?: boolean; selected?: boolean;
}) {
  return <Pressable accessibilityRole="button" accessibilityState={{ disabled, selected }} disabled={disabled}
    onPress={onPress} style={{ minHeight: 44, paddingHorizontal: spacing.sm, justifyContent: "center", borderWidth: 1,
      borderColor: palette.border, borderRadius: 6, backgroundColor: selected ? palette.brand : palette.surface, opacity: disabled ? 0.5 : 1 }}>
    <Text style={{ color: selected ? palette.onBrand : palette.text }}>{label}</Text>
  </Pressable>;
}

function MarkEditor({ row, itemId, etag, palette, saved, cancel }: {
  row: MarkbookRow; itemId: string; etag: string; palette: Palette; saved: () => void; cancel: () => void;
}) {
  const [status, setStatus] = useState<MarkInput["status"]>(row.mark?.status ?? "GRADED");
  const [raw, setRaw] = useState(row.mark?.raw_mark ?? "");
  const [reason, setReason] = useState("");
  const [feedback, setFeedback] = useState<string>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const markId = row.mark?.id;
  useEffect(() => {
    if (!markId) return;
    let current = true;
    void loadFeedback(markId).then(({ data }) => { if (current) setFeedback(data.comment); })
      .catch((caught: unknown) => { if (current) setError(message(caught)); });
    return () => { current = false; };
  }, [markId]);
  async function save(kind: "grade" | "feedback") {
    setBusy(true);
    setError("");
    const explanation = reason.trim() || undefined;
    try {
      if (kind === "feedback" && markId && feedback !== undefined) {
        await saveFeedback(markId, etag, { comment: feedback, reason: explanation });
      } else {
        await saveMarks(itemId, etag, { marks: [{
          module_enrollment_id: row.module_enrollment_id, status,
          raw_mark: status === "GRADED" ? raw.trim() : null, reason: explanation,
        }] });
      }
      saved();
    } catch (caught) {
      setError(message(caught));
    } finally {
      setBusy(false);
    }
  }
  const fieldStyle = { minHeight: 44, borderWidth: 1, borderColor: palette.border, padding: spacing.sm, color: palette.text };
  return <View style={{ gap: spacing.sm }}>
    <Text style={{ color: palette.text, fontWeight: "700" }}>{row.roll_number} · {row.student_name}</Text>
    <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm }}>
      {statuses.map((option) => <Button key={option} label={option[0] + option.slice(1).toLowerCase()}
        palette={palette} onPress={() => setStatus(option)} selected={option === status} disabled={busy} />)}
    </View>
    {status === "GRADED" && <TextInput accessibilityLabel="Raw mark" placeholder="Raw mark"
      placeholderTextColor={palette.muted} keyboardType="decimal-pad" value={raw} onChangeText={setRaw} style={fieldStyle} editable={!busy} />}
    <TextInput accessibilityLabel="Correction reason" placeholder="Reason for correcting a released entry"
      placeholderTextColor={palette.muted} value={reason} onChangeText={setReason} maxLength={500} style={fieldStyle} editable={!busy} />
    <Button label="Save mark" palette={palette} onPress={() => void save("grade")} disabled={busy || (status === "GRADED" && !raw.trim())} />
    {feedback !== undefined && <>
      <TextInput accessibilityLabel="Student feedback" placeholder="Student feedback" placeholderTextColor={palette.muted}
        value={feedback} onChangeText={setFeedback} multiline maxLength={10000} style={fieldStyle} editable={!busy} />
      <Button label="Save feedback" palette={palette} onPress={() => void save("feedback")} disabled={busy} />
    </>}
    {error && <Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text>}
    <Button label="Close edit" palette={palette} onPress={cancel} disabled={busy} />
  </View>;
}

export function Markbook({ itemId, itemState }: { itemId: string; itemState: string }) {
  const palette = useAppTheme().palette;
  const [page, setPage] = useState(1);
  const [refresh, setRefresh] = useState(0);
  const [data, setData] = useState<Awaited<ReturnType<typeof markbook>>>();
  const [selected, setSelected] = useState<MarkbookRow>();
  const [state, setState] = useState(itemState);
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  useEffect(() => {
    let current = true;
    void markbook(itemId, page).then((loaded) => { if (current) setData(loaded); })
      .catch((caught: unknown) => { if (current) setError(message(caught)); });
    return () => { current = false; };
  }, [itemId, page, refresh]);
  function reload() {
    setSelected(undefined);
    setData(undefined);
    setError("");
    setRefresh((previous) => previous + 1);
  }
  async function advance() {
    if (!data) return;
    setBusy(true);
    setError("");
    try {
      await transition(itemId, data.etag, state === "CLOSED" ? "complete" : "release-marks");
      setStatus(state === "CLOSED" ? "Assessment completed." : "Marks and feedback released.");
      setState("COMPLETED");
      setConfirm(false);
      reload();
    } catch (caught) {
      setError(message(caught));
    } finally {
      setBusy(false);
    }
  }
  const actionLabel = state === "CLOSED" ? "Complete assessment" : "Release marks and feedback";
  return <View style={{ gap: spacing.sm }}>
    <Text accessibilityRole="header" style={{ color: palette.text, fontSize: 20, fontWeight: "700" }}><LocaleText>Markbook</LocaleText></Text>
    {data && (state === "CLOSED" || state === "COMPLETED") && <>
      {confirm && <Text style={{ color: palette.text }}>{state === "CLOSED"
        ? "Completion closes student submissions for this assessment."
        : "Students will see the current marks and feedback for this assessment."}</Text>}
      <Button label={confirm ? `Confirm: ${actionLabel}` : actionLabel} palette={palette} disabled={busy}
        onPress={() => confirm ? void advance() : setConfirm(true)} />
    </>}
    {status && <Text accessibilityLiveRegion="polite" style={{ color: palette.text }}>{status}</Text>}
    {error && <Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text>}
    <Button label="Reload markbook" palette={palette} onPress={reload} disabled={busy} />
    {selected && data && <MarkEditor key={selected.module_enrollment_id} row={selected} itemId={itemId}
      etag={data.etag} palette={palette} saved={reload} cancel={() => setSelected(undefined)} />}
    {!data && !error && <Text style={{ color: palette.muted }}><LocaleText>Loading roster…</LocaleText></Text>}
    {data && <Text accessibilityLiveRegion="polite"><LocaleText>Graded</LocaleText> {data.data.graded_count} / {data.data.count} · <LocaleText>Outstanding</LocaleText> {data.data.count - data.data.graded_count}</Text>}
    {data?.data.results.map((row) => <Button key={row.module_enrollment_id} palette={palette}
      disabled={busy || !["OPEN", "CLOSED", "COMPLETED"].includes(state)}
      selected={selected?.module_enrollment_id === row.module_enrollment_id}
      label={`${row.roll_number} · ${row.student_name} · ${row.mark?.raw_mark ?? row.mark?.status ?? "Unrecorded"}${row.mark?.awaiting_release ? " · Draft" : ""}`}
      onPress={() => setSelected(row)} />)}
    {data?.data.results.length === 0 && <Text style={{ color: palette.muted }}><LocaleText>This offering has no roster entries.</LocaleText></Text>}
    {data && (data.data.next || data.data.previous) && <PageNavigation page={page} previous={!!data.data.previous} next={!!data.data.next}
      onChange={(value) => { reload(); setPage(value); }} />}
  </View>;
}
