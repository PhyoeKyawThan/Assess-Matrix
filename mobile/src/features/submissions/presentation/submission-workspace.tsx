import { LocaleText, Text, TextInput } from "@/shared/i18n/localized-text";
import { useLocalSearchParams, useRouter } from "expo-router";
import { PageHeading, Panel } from "@/shared/components/workspace";
import { getDocumentAsync } from "expo-document-picker";
import { useEffect, useState } from "react";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { PageNavigation } from "@/shared/components/page-navigation";
import { Pressable, View } from "react-native";

import type { FileRecord, StudentItem, SubmissionRecord } from "@/shared/api/generated";
import { usePage } from "@/shared/api/use-page";
import { spacing, type Palette } from "@/shared/theme/tokens";

import { download } from "../data/download";
import { allStudentItems, attachments, isDraftAssessmentPlan, submissions, uploadAttachment, versions } from "../data/submission-api";

import { useWorkDraft } from "./use-work-draft";

const types = ["application/pdf", "image/jpeg", "image/png"];
const showError = (error: unknown) => error instanceof Error ? error.message : "The request could not be completed.";
const formatDate = (date: string) => new Date(date).toLocaleString(undefined, { timeZone: "Asia/Yangon", timeZoneName: "short" });


function Action({ label, palette, run, disabled = false }: {
  label: string; palette: Palette; run: () => void; disabled?: boolean;
}) {
  return <Pressable accessibilityRole="button" accessibilityState={{ disabled }} onPress={run} disabled={disabled}
    style={{ minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.md, borderWidth: 1,
      borderColor: palette.border, borderRadius: 6, opacity: disabled ? 0.45 : 1, backgroundColor: palette.surface }}>
    <Text style={{ color: palette.text }}>{label}</Text>
  </Pressable>;
}

function PageControls<T>({ state, palette }: { state: ReturnType<typeof usePage<T>>; palette: Palette }) {
  if (state.error) return <View style={{ gap: spacing.sm }}>
    <Text accessibilityRole="alert" style={{ color: palette.error }}>{state.error}</Text>
    <Action label="Retry" palette={palette} run={state.reload} />
  </View>;
  if (!state.data) return <Text style={{ color: palette.muted }}><LocaleText>Loading…</LocaleText></Text>;
  if (!state.data.previous && !state.data.next) return null;
  return <PageNavigation page={state.page} previous={!!state.data.previous} next={!!state.data.next}
    onChange={state.changePage} />;
}

function FileList({ files, palette }: { files: FileRecord[]; palette: Palette }) {
  const [error, setError] = useState("");
  return <View style={{ gap: spacing.xs }}>
    {files.map((file) => <Action key={file.id} label={`Download ${file.name}`} palette={palette}
      run={() => { setError(""); void download(file).catch((caught: unknown) => setError(showError(caught))); }} />)}
    {!!error && <Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text>}
  </View>;
}

function Materials({ itemId, palette, editable }: { itemId: string; palette: Palette; editable?: boolean }) {
  const [load] = useState(() => (page: number) => attachments(itemId, page));
  const listing = usePage(load);
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  async function addFile() {
    setBusy(true);
    setStatus("");
    try {
      const picked = await getDocumentAsync({ type: types, copyToCacheDirectory: true });
      if (picked.canceled || !picked.assets[0]) return;
      setStatus("Uploading and screening file…");
      await uploadAttachment(itemId, picked.assets[0]);
      setStatus("Material uploaded.");
      listing.reload();
    } catch (error) {
      setStatus(showError(error));
    } finally {
      setBusy(false);
    }
  }
  return <View style={{ gap: spacing.sm }}>
    <Text accessibilityRole="header" style={{ color: palette.text, fontWeight: "700" }}><LocaleText>Materials</LocaleText></Text>
    {listing.data?.results.length === 0 && <Text style={{ color: palette.muted }}><LocaleText>No materials attached.</LocaleText></Text>}
    <FileList files={listing.data?.results ?? []} palette={palette} />
    <PageControls state={listing} palette={palette} />
    {editable && <Action label="Attach PDF, JPEG or PNG (up to 10 MiB)" palette={palette} run={() => void addFile()} disabled={busy} />}
    {!!status && <Text accessibilityLiveRegion="polite" style={{ color: palette.text }}>{status}</Text>}
  </View>;
}

function VersionHistory({ record, palette }: { record: SubmissionRecord; palette: Palette }) {
  const [load] = useState(() => (page: number) => versions(record.id, page));
  const listing = usePage(load);
  return <View style={{ gap: spacing.md }}>
    {listing.data?.results.map((version) => <View key={version.id} style={{ gap: spacing.xs }}>
      <Text style={{ color: palette.text, fontWeight: "700" }}>Version {version.sequence} · {formatDate(version.submitted_at)}</Text>
      {!!version.text && <Text selectable style={{ color: palette.text }}>{version.text}</Text>}
      {version.links.map((link, index) => <Text key={`${index}-${link}`} selectable style={{ color: palette.text }}>{link}</Text>)}
      <FileList files={version.files} palette={palette} />
    </View>)}
    <PageControls state={listing} palette={palette} />
  </View>;
}

function WorkEditor({ item, current, palette, saved }: {
  item: StudentItem; current?: SubmissionRecord; palette: Palette; saved: () => void;
}) {
  const { text, link, files, status, busy, send, pickFiles, updateText, updateLink, clearFiles } =
    useWorkDraft(item, current, saved);
  const inputStyle = { minHeight: 44, padding: spacing.sm, borderWidth: 1, borderColor: palette.border, color: palette.text };
  return <View style={{ gap: spacing.sm }}>
    {item.submission_types.includes("TEXT") && <TextInput style={inputStyle} multiline maxLength={10000} editable={!busy}
      accessibilityLabel="Submission text" placeholder="Submission text" placeholderTextColor={palette.muted}
      value={text} onChangeText={updateText} />}
    {item.submission_types.includes("LINK") && <TextInput style={inputStyle} keyboardType="url" autoCapitalize="none" editable={!busy}
      accessibilityLabel="Submission link" placeholder="Submission link" placeholderTextColor={palette.muted}
      value={link} onChangeText={updateLink} />}
    {item.submission_types.includes("FILE") && <Action label="Choose up to three PDF, JPEG or PNG files" palette={palette}
      run={() => void pickFiles()} disabled={busy} />}
    {files.length > 0 && <>
      <Text style={{ color: palette.text }}>{files.map((file) => file.name).join(", ")}</Text>
      <Action label="Remove selected files" palette={palette} disabled={busy} run={clearFiles} />
    </>}
    <Action label={current ? "Submit new version" : "Submit work"} palette={palette} run={() => void send()}
      disabled={busy || !(text.trim() || link.trim() || files.length)} />
    {!!status && <Text accessibilityLiveRegion="polite" style={{ color: palette.text }}>{status}</Text>}
  </View>;
}

function StudentItemDetails({ item, palette }: { item: StudentItem; palette: Palette }) {
  const [load] = useState(() => (page: number) => submissions(item.id, page));
  const listing = usePage(load);
  const current = listing.data?.results[0];
  return <View style={{ gap: spacing.md }}>
    <Text accessibilityRole="header" style={{ color: palette.text, fontSize: 20, fontWeight: "700" }}>{item.title}</Text>
    <Text style={{ color: palette.text }}>{item.state} · Due {formatDate(item.effective_ends_at)}</Text>
    {!!item.description && <Text style={{ color: palette.text }}>{item.description}</Text>}
    {!!item.instructions && <Text style={{ color: palette.text }}>{item.instructions}</Text>}
    {item.released_mark && <View style={{ gap: spacing.xs }}>
      <Text accessibilityRole="header" style={{ color: palette.text, fontWeight: "700" }}><LocaleText>Released mark</LocaleText></Text>
      <Text style={{ color: palette.text }}>{item.released_mark.raw_mark !== null
        ? `${item.released_mark.raw_mark} / ${item.raw_max_mark}` : item.released_mark.status}</Text>
      {item.released_mark.comment && <Text style={{ color: palette.text }}>{item.released_mark.comment}</Text>}
    </View>}
    <Materials itemId={item.id} palette={palette} />
    {listing.data && item.state === "OPEN" && item.submission_types.length > 0 &&
      <WorkEditor item={item} current={current} palette={palette} saved={listing.reload} />}
    {current && <VersionHistory key={current.submitted_at} record={current} palette={palette} />}
    <PageControls state={listing} palette={palette} />
  </View>;
}

export function StudentTasks() {
  const palette = useAppTheme().palette;
  const router = useRouter();
  const { item: requested } = useLocalSearchParams<{ item?: string }>();
  const [load] = useState(() => async () => ({ results: await allStudentItems(), next: null, previous: null }));
  const list = usePage(load);
  const item = list.data?.results.find((row) => row.id === requested);
  const [search, setSearch] = useState("");
  const matches = list.data?.results.filter((row) => row.title.toLowerCase().includes(search.trim().toLowerCase()));
  return <View style={{ gap: spacing.lg }}>
    <PageHeading title="Tasks" subtitle="Check deadlines, submit coursework, and read released feedback." />
    {item ? <>
      <Action label="Back to assessments" palette={palette} run={() => { router.setParams({ item: "" }); list.reload(); }} />
      <StudentItemDetails key={item.id} item={item} palette={palette} />
    </> : <>
      <Panel title="Assigned assessments">
        <TextInput accessibilityLabel="Assessment title" placeholder="Assessment title" value={search} onChangeText={setSearch} />
        {!!requested && !!list.data && <Text accessibilityRole="alert">This task is unavailable.</Text>}
        {matches?.map((row) => <Pressable key={row.id} accessibilityRole="button" onPress={() => router.setParams({ item: row.id })}
          style={{ paddingVertical: 14, gap: 6, borderTopWidth: 1, borderColor: palette.border }}>
          <Text style={{ fontWeight: "700" }}>{row.title}</Text>
          <Text style={{ color: palette.muted }}>{formatDate(row.effective_ends_at)} · {row.state}</Text>
        </Pressable>)}
        {search.length > 0 && matches?.length === 0 && <Text>No records match these filters.</Text>}
      </Panel>
      {list.data?.results.length === 0 && <Text style={{ color: palette.muted }}><LocaleText>No assessments have been published for your modules.</LocaleText></Text>}
      <PageControls state={list} palette={palette} />
    </>}
  </View>;
}

export function LecturerItemWorkspace({ itemId, draftCategoryId }: { itemId: string; draftCategoryId?: string }) {
  const palette = useAppTheme().palette;
  const [load] = useState(() => (page: number) => submissions(itemId, page));
  const listing = usePage(load);
  const [viewing, setViewing] = useState<SubmissionRecord>();
  const [verifiedDraftCategory, setVerifiedDraftCategory] = useState<string>();

  useEffect(() => {
    if (!draftCategoryId) return;
    let active = true;
    void isDraftAssessmentPlan(draftCategoryId).then((draft) => {
      if (active) setVerifiedDraftCategory(draft ? draftCategoryId : undefined);
    }).catch(() => {
      if (active) setVerifiedDraftCategory(undefined);
    });
    return () => { active = false; };
  }, [draftCategoryId]);

  return <View style={{ gap: spacing.md }}>
    <Materials itemId={itemId} editable={!!draftCategoryId && draftCategoryId === verifiedDraftCategory} palette={palette} />
    <Text accessibilityRole="header" style={{ color: palette.text, fontWeight: "700" }}><LocaleText>Submissions</LocaleText></Text>
    {viewing ? <>
      <Action label="Back to submissions" palette={palette} run={() => setViewing(undefined)} />
      <VersionHistory key={viewing.id} record={viewing} palette={palette} />
    </> : <>
      {listing.data?.results.map((record) => <Action key={record.id} palette={palette}
        label={`Roster entry ${record.module_enrollment_id} · ${formatDate(record.submitted_at)}`} run={() => setViewing(record)} />)}
      {listing.data?.results.length === 0 && <Text style={{ color: palette.muted }}><LocaleText>No work has been submitted.</LocaleText></Text>}
      <PageControls state={listing} palette={palette} />
    </>}
  </View>;
}
