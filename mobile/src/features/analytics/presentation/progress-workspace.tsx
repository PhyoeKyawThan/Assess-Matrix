import { useEffect, useState } from "react";
import { Pressable, Text, TextInput, useColorScheme, View } from "react-native";

import { listCatalog } from "@/features/academics/data/catalog-api";
import type { ClassAnalytics, HistoryPage, Progress } from "@/shared/api/generated";
import { color, darkColor, spacing, type Palette } from "@/shared/theme/tokens";

import { history, offeringAnalytics, progress, sectionAnalytics, setTarget } from "../data/analytics-api";

const percent = (value: string | null) => value === null ? "Unavailable" : `${value}%`;
const failure = (error: unknown) => error instanceof Error ? error.message : "The request failed.";

function Button({ label, palette, run, disabled = false }: {
  label: string; palette: Palette; run: () => void; disabled?: boolean;
}) {
  return <Pressable accessibilityRole="button" accessibilityState={{ disabled }} onPress={run} disabled={disabled}
    style={{ minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.sm, borderWidth: 1,
      borderColor: palette.border, borderRadius: 6, opacity: disabled ? 0.5 : 1 }}>
    <Text style={{ color: palette.text }}>{label}</Text>
  </Pressable>;
}

function Metric({ label, value, description, palette }: {
  label: string; value: string; description?: string; palette: Palette;
}) {
  return <View style={{ minWidth: 180, flexBasis: 200, flexGrow: 1, gap: spacing.xs,
    padding: spacing.md, borderColor: palette.border, borderWidth: 1, backgroundColor: palette.surface }}>
    <Text style={{ color: palette.muted }}>{label}</Text>
    <Text style={{ color: palette.text, fontSize: 22, fontWeight: "700" }}>{value}</Text>
    {description && <Text style={{ color: palette.muted }}>{description}</Text>}
  </View>;
}

function OfferingProgress({ initial, palette }: { initial: Progress; palette: Palette }) {
  const [data, setData] = useState(initial);
  const [target, setValue] = useState(initial.target_percentage ?? "");
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  async function save() {
    setBusy(true);
    setStatus("");
    try {
      await setTarget(data.module_offering_id, target.trim());
      setData(await progress(data.module_offering_id));
      setStatus("Target saved.");
    } catch (caught) {
      setStatus(failure(caught));
    } finally {
      setBusy(false);
    }
  }
  return <View style={{ gap: spacing.md }}>
    <Text accessibilityRole="header" style={{ color: palette.text, fontSize: 20, fontWeight: "700" }}>{data.offering_label}</Text>
    <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm }}>
      <Metric palette={palette} label="Current achievement" value={percent(data.current_achievement)}
        description="Earned marks as a share of graded allocation" />
      <Metric palette={palette} label="Earned progress" value={percent(data.earned_progress)}
        description="Earned marks as a share of planned allocation" />
      <Metric palette={palette} label="Completed assessments" value={`${data.completed_items} / ${data.planned_items}`} />
      <Metric palette={palette} label="Online submissions" value={`${data.submitted_items} / ${data.online_items}`} />
    </View>
    <Text accessibilityRole="header" style={{ color: palette.text, fontWeight: "700" }}>Personal target</Text>
    <Text style={{ color: palette.muted }}>Target minus current achievement: {data.target_gap === null ? "Unavailable" : `${data.target_gap} percentage points`}</Text>
    <TextInput accessibilityLabel="Target percentage" keyboardType="decimal-pad" placeholder="0–100" placeholderTextColor={palette.muted}
      value={target} onChangeText={setValue} editable={!busy}
      style={{ padding: spacing.sm, borderWidth: 1, borderColor: palette.border, color: palette.text, minHeight: 44 }} />
    <Button label="Save target" palette={palette} run={() => void save()} disabled={busy || !target.trim()} />
    {status && <Text accessibilityLiveRegion="polite" style={{ color: palette.text }}>{status}</Text>}
    <Text accessibilityRole="header" style={{ color: palette.text, fontWeight: "700" }}>Released contributions</Text>
    {!data.trend.length && <Text style={{ color: palette.muted }}>No graded marks have been released.</Text>}
    {data.trend.map((entry) => <View key={entry.item_id} style={{ gap: spacing.xs }}>
      <Text style={{ color: palette.text }}>{entry.title}</Text>
      <Text style={{ color: palette.muted }}>{entry.contribution} / {entry.allocated_mark}</Text>
    </View>)}
  </View>;
}

export function StudentProgress() {
  const palette = useColorScheme() === "dark" ? darkColor : color;
  const [page, setPage] = useState(1);
  const [revision, setRevision] = useState(0);
  const [data, setData] = useState<HistoryPage>();
  const [selected, setSelected] = useState<Progress>();
  const [error, setError] = useState("");
  useEffect(() => {
    let current = true;
    void history(page).then((loaded) => { if (current) setData(loaded); })
      .catch((caught: unknown) => { if (current) setError(failure(caught)); });
    return () => { current = false; };
  }, [page, revision]);
  function reload(next = page) {
    setPage(next);
    setData(undefined);
    setError("");
    setRevision((before) => before + 1);
  }
  return <View style={{ gap: spacing.md }}>
    <Text accessibilityRole="header" style={{ color: palette.text, fontSize: 26, fontWeight: "700" }}>Academic progress</Text>
    {selected ? <>
      <Button label="Back to module history" palette={palette} run={() => { setSelected(undefined); reload(); }} />
      <OfferingProgress key={selected.module_offering_id} initial={selected} palette={palette} />
    </> : <>
      {error && <><Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text>
        <Button label="Retry" palette={palette} run={() => reload()} /></>}
      {!data && !error && <Text style={{ color: palette.muted }}>Loading module history…</Text>}
      {data?.results.map((entry) => <Button key={entry.module_offering_id} palette={palette}
        label={`${entry.offering_label} · ${entry.period_label}`} run={() => setSelected(entry.progress)} />)}
      {data?.results.length === 0 && <Text style={{ color: palette.muted }}>No module enrollments yet.</Text>}
      {data && (data.previous || data.next) && <View style={{ flexDirection: "row", gap: spacing.sm }}>
        <Button label="Previous" palette={palette} run={() => reload(page - 1)} disabled={!data.previous} />
        <Button label="Next" palette={palette} run={() => reload(page + 1)} disabled={!data.next} />
      </View>}
    </>}
  </View>;
}

export function CohortAnalytics({ lecturer = false }: { lecturer?: boolean } = {}) {
  const palette = useColorScheme() === "dark" ? darkColor : color;
  const [page, setPage] = useState(1);
  const [data, setData] = useState<Awaited<ReturnType<typeof listCatalog>>>();
  const [selected, setSelected] = useState<string>();
  const [reports, setReports] = useState<ClassAnalytics[]>();
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    let active = true;
    if (selected) {
      const command = lecturer ? offeringAnalytics(selected).then((row) => [row])
        : sectionAnalytics(selected).then((row) => row.offerings);
      void command.then((loaded) => { if (active) setReports(loaded); })
        .catch((caught: unknown) => { if (active) setError(failure(caught)); });
    } else {
      void listCatalog(lecturer ? "module-offerings" : "sections", page)
        .then((loaded) => { if (active) setData(loaded); })
        .catch((caught: unknown) => { if (active) setError(failure(caught)); });
    }
    return () => { active = false; };
  }, [lecturer, page, revision, selected]);
  const clear = () => { setReports(undefined); setError(""); };
  return <View style={{ gap: spacing.md }}>
    <Text accessibilityRole="header" style={{ fontSize: 26, fontWeight: "700", color: palette.text }}>Cohort analytics</Text>
    {error && <><Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text>
      <Button label="Retry" palette={palette} run={() => { clear(); setRevision((before) => before + 1); }} /></>}
    {selected ? <>
      <Button label={lecturer ? "Back to modules" : "Back to sections"} palette={palette}
        run={() => { clear(); setSelected(undefined); }} />
      {!reports && !error && <Text style={{ color: palette.muted }}>Loading…</Text>}
      {reports?.length === 0 && <Text style={{ color: palette.muted }}>This section has no module offerings.</Text>}
      {reports?.map((entry) => <View key={entry.scope_id} style={{ gap: spacing.sm }}>
        <Text accessibilityRole="header" style={{ color: palette.text, fontWeight: "700" }}>{entry.offering_label}</Text>
        <Text style={{ color: palette.muted }}>{entry.graded_count} of {entry.student_count} students have comparable released marks across {entry.comparable_item_count} items.</Text>
        <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm }}>
          <Metric label="Mean" value={percent(entry.mean)} palette={palette} />
          <Metric label="Median" value={percent(entry.median)} palette={palette} />
        </View>
      </View>)}
    </> : <>
      {!data && !error && <Text style={{ color: palette.muted }}>Loading…</Text>}
      {data?.results.map((row) => <Button key={row.id} palette={palette}
        label={String(lecturer ? row.label : row.name)} run={() => { clear(); setSelected(row.id); }} />)}
      {data?.results.length === 0 && <Text style={{ color: palette.muted }}>No records available.</Text>}
      {data && (data.previous || data.next) && <View style={{ flexDirection: "row", gap: spacing.sm }}>
        <Button label="Previous" palette={palette} run={() => { setData(undefined); setPage(page - 1); }} disabled={!data.previous} />
        <Button label="Next" palette={palette} run={() => { setData(undefined); setPage(page + 1); }} disabled={!data.next} />
      </View>}
    </>}
  </View>;
}
