import { ReviewFilters, type Filters } from "./review-filters";
import { LocaleText, Text, TextInput } from "@/shared/i18n/localized-text";
import { useEffect, useState } from "react";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { Pressable, View } from "react-native";

import { listCatalog } from "@/features/academics/data/catalog-api";
import { PageNavigation } from "@/shared/components/page-navigation";
import type { ResultSheet } from "@/shared/api/generated";
import { spacing, type Palette } from "@/shared/theme/tokens";

import { changeSheet, offeringSheet, reviewQueue, type ReviewAction } from "../data/results-api";

const titles: Record<ReviewAction, string> = {
  submit: "Mark ready", return: "Return for correction", verify: "Verify evidence", lock: "Lock evidence",
};
const message = (error: unknown) => error instanceof Error ? error.message : "The request could not be completed.";

function Button({ label, palette, onPress, disabled = false }: {
  label: string; palette: Palette; onPress: () => void; disabled?: boolean;
}) {
  return <Pressable accessibilityRole="button" accessibilityState={{ disabled }} disabled={disabled} onPress={onPress}
    style={{ minHeight: 44, paddingHorizontal: spacing.sm, justifyContent: "center", borderWidth: 1,
      borderColor: palette.border, borderRadius: 6, opacity: disabled ? 0.5 : 1 }}>
    <Text style={{ color: palette.text }}>{label}</Text>
  </Pressable>;
}

function SheetDetail({ id, lecturer, palette }: { id: string; lecturer: boolean; palette: Palette }) {
  const [sheet, setSheet] = useState<ResultSheet>();
  const [error, setError] = useState("");
  const [load, setLoad] = useState(0);
  const [pending, setPending] = useState<ReviewAction>();
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let active = true;
    void offeringSheet(id, lecturer).then((current) => { if (active) setSheet(current); })
      .catch((caught: unknown) => { if (active) setError(message(caught)); });
    return () => { active = false; };
  }, [id, lecturer, load]);
  async function confirm() {
    if (!sheet || !pending) return;
    setBusy(true);
    setError("");
    try {
      setSheet(await changeSheet(sheet, pending, pending === "return" ? reason.trim() : undefined));
      setPending(undefined);
      setReason("");
    } catch (caught) {
      setError(message(caught));
    } finally {
      setBusy(false);
    }
  }
  const actionLabel=(a:ReviewAction)=>a==="submit"&&sheet?.my_ready?"Withdraw readiness":titles[a];
  const actions: ReviewAction[] = lecturer
    ? sheet?.status === "DRAFT" || sheet?.status === "RETURNED" ? ["submit"] : []
    : sheet?.status === "SUBMITTED" ? ["return", "verify"] : sheet?.status === "VERIFIED" ? ["lock"] : [];
  return <View style={{ gap: spacing.md }}>
    {error && <Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text>}
    {error && <Button label="Reload result sheet" palette={palette}
      onPress={() => { setError(""); setLoad((before) => before + 1); }} />}
    {!sheet && !error && <Text style={{ color: palette.muted }}><LocaleText>Loading result sheet…</LocaleText></Text>}
    {sheet && <>
      <Text accessibilityRole="header" style={{ color: palette.text, fontSize: 20, fontWeight: "700" }}>{sheet.offering_label}</Text>
      <Text accessibilityLiveRegion="polite" style={{ color: palette.text }}>{sheet.status} · Revision {sheet.revision}</Text>
      <Text style={{color:palette.text}}>{sheet.lecturers?.join(", ")}</Text>
      <Text style={{color:palette.text}}>{sheet.ready_by?.length} / {sheet.lecturers?.length} <LocaleText>Ready</LocaleText> · {sheet.ready_by?.join(", ")}</Text>
      {sheet.history?.map((line,i)=><Text key={i} style={{color:palette.muted}}>{line}</Text>)}
      <Button label="Reload result sheet" palette={palette} onPress={()=>setLoad(n=>n+1)} disabled={busy}/>
      {!!sheet.return_reason && <Text style={{ color: palette.text }}>Return reason: {sheet.return_reason}</Text>}
      {!!sheet.records.length && <Text style={{ color: palette.muted }}><LocaleText>Review totals before official rounding</LocaleText></Text>}
      {sheet.records.map((record) => <View key={record.module_enrollment_id} style={{ gap: spacing.xs, paddingVertical: spacing.sm,
        borderBottomWidth: 1, borderColor: palette.border }}>
        <Text style={{ color: palette.text, fontWeight: "700" }}>{record.roll_number} · {record.student_name}</Text>
        <Text selectable style={{ color: palette.text }}>{record.total} / {record.allocation}</Text>
        {record.evidence?.map((e,i)=><Text key={i} style={{color:palette.muted}}>{e.title || i+1} · {e.raw_mark} / {e.raw_max_mark} · {e.allocation} → {e.exact_contribution}</Text>)}
      </View>)}
      {pending === "return" && <TextInput accessibilityLabel="Return reason" placeholder="Return reason"
        placeholderTextColor={palette.muted} style={{ borderWidth: 1, borderColor: palette.border, color: palette.text, minHeight: 44, padding: spacing.sm }}
        value={reason} onChangeText={setReason} maxLength={500} multiline editable={!busy} />}
      {pending === "lock" && <Text style={{ color: palette.text }}><LocaleText>Locking makes this evidence revision immutable.</LocaleText></Text>}
      {pending === "submit" && <Text style={{ color: palette.text }}><LocaleText>The final approval submits this section for review.</LocaleText></Text>}
      <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm }}>
        {pending ? <>
          <Button label={`Confirm: ${actionLabel(pending)}`} palette={palette} onPress={() => void confirm()}
            disabled={busy || (pending === "return" && !reason.trim())} />
          <Button label="Cancel" palette={palette} onPress={() => setPending(undefined)} disabled={busy} />
        </> : actions.map((action) => <Button key={action} label={actionLabel(action)} palette={palette} onPress={() => setPending(action)} />)}
      </View>
    </>}
  </View>;
}

export function ReviewWorkspace({ lecturer = false }: { lecturer?: boolean } = {}) {
  const palette = useAppTheme().palette;
  const [filters, setFilters] = useState<Filters>({});
  const [page, setPage] = useState(1);
  const [load, setLoad] = useState(0);
  const [selected, setSelected] = useState<string>();
  const [listing, setListing] = useState<{ rows: { id: string; label: string }[]; previous: boolean; next: boolean }>();
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    const fetch = lecturer ? listCatalog("module-offerings", page).then((data) => ({
      rows: data.results.map((row) => ({ id: row.id, label: String(row.label) })), previous: !!data.previous, next: !!data.next,
    })) : reviewQueue(page, 20, filters).then((data) => ({
      rows: data.results.map((sheet) => ({ id: sheet.module_offering_id, label: `${sheet.offering_label} · ${sheet.status}` })),
      previous: !!data.previous, next: !!data.next,
    }));
    void fetch.then((rows) => { if (active) setListing(rows); })
      .catch((caught: unknown) => { if (active) setError(message(caught)); });
    return () => { active = false; };
  }, [lecturer, page, load, filters]);
  function refresh(next = page) {
    setListing(undefined);
    setError("");
    setPage(next);
    setLoad((count) => count + 1);
  }
  return <View style={{ gap: spacing.md }}>
    <Text accessibilityRole="header" style={{ color: palette.text, fontSize: 26, fontWeight: "700" }}>
      {lecturer ? "Result sheets" : "Result verification"}
    </Text>
    {selected ? <>
      <Button label="Back to result sheets" palette={palette} onPress={() => { setSelected(undefined); refresh(); }} />
      <SheetDetail key={selected} id={selected} lecturer={lecturer} palette={palette} />
    </> : <>
      {!lecturer && <ReviewFilters initial={filters} apply={values => { setFilters(values); refresh(1); }} />}
      {error && <>
        <Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text>
        <Button label="Retry" palette={palette} onPress={() => refresh()} />
      </>}
      {!listing && !error && <Text style={{ color: palette.muted }}><LocaleText>Loading…</LocaleText></Text>}
      {listing?.rows.map((row) => <Button key={row.id} label={row.label} palette={palette} onPress={() => setSelected(row.id)} />)}
      {listing?.rows.length === 0 && <Text style={{ color: palette.muted }}>
        {lecturer ? "No assigned offerings." : "No result sheets awaiting review."}
      </Text>}
      {listing && (listing.previous || listing.next) && <PageNavigation page={page} previous={!!listing.previous} next={!!listing.next} onChange={refresh} />}
    </>}
  </View>;
}
