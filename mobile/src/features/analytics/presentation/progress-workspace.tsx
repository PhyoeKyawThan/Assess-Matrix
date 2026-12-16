import { LocaleText, Text, TextInput } from "@/shared/i18n/localized-text";
import { useEffect, useState } from "react";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { Pressable, View } from "react-native";

import { listCatalog } from "@/features/academics/data/catalog-api";
import { Icon } from "@/shared/components/icon";
import type { ClassAnalytics, HistoryPage, Progress } from "@/shared/api/generated";
import { spacing, type Palette } from "@/shared/theme/tokens";

import { history, offeringAnalytics, progress, sectionAnalytics, setTarget } from "../data/analytics-api";

const percent = (value: string | null) => value === null ? "Unavailable" : `${value}%`;
const failure = (error: unknown) => error instanceof Error ? error.message : "The request failed.";

function Button({ label, palette, run, disabled = false }: {
  label: string; palette: Palette; run: () => void; disabled?: boolean;
}) {
  const icon = label === "Retry" ? "retry" : label.startsWith("Back") ? "back" : label.includes("Save") ? "save" : "chevron";
  return <Pressable accessibilityRole="button" accessibilityState={{ disabled }} onPress={run} disabled={disabled}
    style={{ minHeight: 48, justifyContent: "center", paddingHorizontal: spacing.md, paddingVertical: spacing.sm,
      borderWidth: 1, borderColor: palette.border, borderRadius: 12, backgroundColor: palette.surface,
      opacity: disabled ? 0.5 : 1 }}>
    <View style={{ flexDirection: "row", alignItems: "center", gap: spacing.sm }}>
      <Icon name={icon} color={palette.action} size={17} /><Text style={{ color: palette.text, fontWeight: "600" }}>{label}</Text>
    </View>
  </Pressable>;
}

function Metric({ label, value, description, palette }: {
  label: string; value: string; description?: string; palette: Palette;
}) {
  return <View style={{ minWidth: 180, flexBasis: 200, flexGrow: 1, gap: spacing.xs,
    padding: spacing.lg, borderColor: palette.border, borderWidth: 1, borderRadius: 14, backgroundColor: palette.surface }}>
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
    <Text accessibilityRole="header" style={{ color: palette.text, fontWeight: "700" }}><LocaleText>Personal target</LocaleText></Text>
    <Text style={{ color: palette.muted }}>Target minus current achievement: {data.target_gap === null ? "Unavailable" : `${data.target_gap} percentage points`}</Text>
    <TextInput accessibilityLabel="Target percentage" keyboardType="decimal-pad" placeholder="0–100" placeholderTextColor={palette.muted}
      value={target} onChangeText={setValue} editable={!busy}
      style={{ padding: spacing.sm, borderWidth: 1, borderColor: palette.border, color: palette.text, minHeight: 44 }} />
    <Button label="Save target" palette={palette} run={() => void save()} disabled={busy || !target.trim()} />
    {status && <Text accessibilityLiveRegion="polite" style={{ color: palette.text }}>{status}</Text>}
    <Text accessibilityRole="header" style={{ color: palette.text, fontWeight: "700" }}><LocaleText>Released contributions</LocaleText></Text>
    {!data.trend.length && <Text style={{ color: palette.muted }}><LocaleText>No graded marks have been released.</LocaleText></Text>}
    {data.trend.map((entry) => <View key={entry.item_id} style={{ gap: spacing.xs }}>
      <Text style={{ color: palette.text }}>{entry.title}</Text>
      <Text style={{ color: palette.muted }}>{entry.contribution} / {entry.allocated_mark}</Text>
    </View>)}
  </View>;
}

export function StudentProgress() {
  const palette = useAppTheme().palette;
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
    <Text accessibilityRole="header" style={{ color: palette.text, fontSize: 26, fontWeight: "700" }}><LocaleText>Academic progress</LocaleText></Text>
    {selected ? <>
      <Button label="Back to module history" palette={palette} run={() => { setSelected(undefined); reload(); }} />
      <OfferingProgress key={selected.module_offering_id} initial={selected} palette={palette} />
    </> : <>
      {error && <><Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text>
        <Button label="Retry" palette={palette} run={() => reload()} /></>}
      {!data && !error && <Text style={{ color: palette.muted }}><LocaleText>Loading module history…</LocaleText></Text>}
      {data?.results.map((entry) => <Button key={entry.module_offering_id} palette={palette}
        label={`${entry.offering_label} · ${entry.period_label}`} run={() => setSelected(entry.progress)} />)}
      {data?.results.length === 0 && <Text style={{ color: palette.muted }}><LocaleText>No module enrollments yet.</LocaleText></Text>}
      {data && (data.previous || data.next) && <View style={{ flexDirection: "row", gap: spacing.sm }}>
        <Button label="Previous" palette={palette} run={() => reload(page - 1)} disabled={!data.previous} />
        <Button label="Next" palette={palette} run={() => reload(page + 1)} disabled={!data.next} />
      </View>}
    </>}
  </View>;
}

export function CohortAnalytics({ lecturer = false }: { lecturer?: boolean } = {}) {
  const palette = useAppTheme().palette;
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
    <Text accessibilityRole="header" style={{ fontSize: 26, fontWeight: "700", color: palette.text }}><LocaleText>Cohort analytics</LocaleText></Text>
    {error && <><Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text>
      <Button label="Retry" palette={palette} run={() => { clear(); setRevision((before) => before + 1); }} /></>}
    {selected ? <>
      <Button label={lecturer ? "Back to modules" : "Back to sections"} palette={palette}
        run={() => { clear(); setSelected(undefined); }} />
      {!reports && !error && <Text style={{ color: palette.muted }}><LocaleText>Loading…</LocaleText></Text>}
      {reports?.length === 0 && <Text style={{ color: palette.muted }}><LocaleText>This section has no module offerings.</LocaleText></Text>}
      {reports?.map((entry) => <View key={entry.scope_id} style={{ gap: spacing.sm }}>
        <Text accessibilityRole="header" style={{ color: palette.text, fontWeight: "700" }}>{entry.offering_label}</Text>
        <Text style={{ color: palette.muted }}>{entry.graded_count} of {entry.student_count} students have comparable released marks across {entry.comparable_item_count} items.</Text>
        <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm }}>
          <Metric label="Mean" value={percent(entry.mean)} palette={palette} />
          <Metric label="Median" value={percent(entry.median)} palette={palette} />
        </View>
      </View>)}
    </> : <>
      {!data && !error && <Text style={{ color: palette.muted }}><LocaleText>Loading…</LocaleText></Text>}
      {data?.results.map((row) => <Button key={row.id} palette={palette}
        label={String(lecturer ? row.label : row.name)} run={() => { clear(); setSelected(row.id); }} />)}
      {data?.results.length === 0 && <Text style={{ color: palette.muted }}><LocaleText>No records available.</LocaleText></Text>}
      {data && (data.previous || data.next) && <View style={{ flexDirection: "row", gap: spacing.sm }}>
        <Button label="Previous" palette={palette} run={() => { setData(undefined); setPage(page - 1); }} disabled={!data.previous} />
        <Button label="Next" palette={palette} run={() => { setData(undefined); setPage(page + 1); }} disabled={!data.next} />
      </View>}
    </>}
  </View>;
}
