import { randomUUID } from "expo-crypto";
import { getDocumentAsync, type DocumentPickerAsset } from "expo-document-picker";
import { useEffect, useState } from "react";
import { Pressable, Text, TextInput, useColorScheme, View } from "react-native";

import type { FileRecord, StudentItem, SubmissionRecord } from "@/shared/api/generated";
import { color, darkColor, spacing, type Palette } from "@/shared/theme/tokens";

import { download } from "../data/download";
import { attachments, isDraftAssessmentPlan, studentItems, submissions, submitWork, uploadAttachment, versions } from "../data/submission-api";

const types = ["application/pdf", "image/jpeg", "image/png"];
const showError = (error: unknown) => error instanceof Error ? error.message : "The request could not be completed.";
const formatDate = (date: string) => new Date(date).toLocaleString(undefined, { timeZone: "Asia/Yangon", timeZoneName: "short" });

function usePage<T>(load: (page: number) => Promise<{ results: T[]; next: string | null; previous: string | null }>) {
  const [page, setPage] = useState(1);
  const [data, setData] = useState<Awaited<ReturnType<typeof load>>>();
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    let active = true;
    void load(page).then((next) => {
      if (active) setData(next);
    }).catch((caught: unknown) => {
      if (active) setError(showError(caught));
    });
    return () => { active = false; };
  }, [load, page, revision]);
  function changePage(next: number) {
    setData(undefined);
    setError("");
    setPage(next);
    setRevision((count) => count + 1);
  }
  return { data, error, page, changePage, reload: () => changePage(page) };
}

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
  if (!state.data) return <Text style={{ color: palette.muted }}>Loading…</Text>;
  if (!state.data.previous && !state.data.next) return null;
  return <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm }}>
    <Action label="Previous" palette={palette} disabled={!state.data.previous} run={() => state.changePage(state.page - 1)} />
    <Action label="Next" palette={palette} disabled={!state.data.next} run={() => state.changePage(state.page + 1)} />
  </View>;
}

function FileList({ files, palette }: { files: FileRecord[]; palette: Palette }) {
  const [error, setError] = useState("");
  return <View style={{ gap: spacing.xs }}>
    {files.map((file) => <Action key={file.id} label={`Download ${file.name}`} palette={palette}
      run={() => { setError(""); void download(file).catch((caught: unknown) => setError(showError(caught))); }} />)}
    {error && <Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text>}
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
    <Text accessibilityRole="header" style={{ color: palette.text, fontWeight: "700" }}>Materials</Text>
    {listing.data?.results.length === 0 && <Text style={{ color: palette.muted }}>No materials attached.</Text>}
    <FileList files={listing.data?.results ?? []} palette={palette} />
    <PageControls state={listing} palette={palette} />
    {editable && <Action label="Attach PDF, JPEG or PNG (up to 10 MiB)" palette={palette} run={() => void addFile()} disabled={busy} />}
    {status && <Text accessibilityLiveRegion="polite" style={{ color: palette.text }}>{status}</Text>}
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
  const [text, setText] = useState("");
  const [link, setLink] = useState("");
  const [files, setFiles] = useState<DocumentPickerAsset[]>([]);
  const [key, setKey] = useState(randomUUID);
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  async function pickFiles() {
    try {
      const picked = await getDocumentAsync({ type: types, multiple: true, copyToCacheDirectory: true });
      if (picked.canceled) return;
      if (picked.assets.length > 3 || picked.assets.some((file) => (file.size ?? 0) > 10 * 1024 * 1024)) {
        setStatus("Choose up to three files of 10 MiB or less each.");
        return;
      }
      setFiles(picked.assets);
      setStatus("");
      setKey(randomUUID());
    } catch (error) {
      setStatus(showError(error));
    }
  }
  async function send() {
    setBusy(true);
    setStatus("Submitting…");
    try {
      await submitWork(item.id, current, { text, link, files }, key);
      setStatus("Submission received.");
      setText("");
      setLink("");
      setFiles([]);
      setKey(randomUUID());
      saved();
    } catch (error) {
      setStatus(showError(error));
    } finally {
      setBusy(false);
    }
  }
  const inputStyle = { minHeight: 44, padding: spacing.sm, borderWidth: 1, borderColor: palette.border, color: palette.text };
  return <View style={{ gap: spacing.sm }}>
    {item.submission_types.includes("TEXT") && <TextInput style={inputStyle} multiline maxLength={10000} editable={!busy}
      accessibilityLabel="Submission text" placeholder="Submission text" placeholderTextColor={palette.muted}
      value={text} onChangeText={(value) => { setText(value); setKey(randomUUID()); }} />}
    {item.submission_types.includes("LINK") && <TextInput style={inputStyle} keyboardType="url" autoCapitalize="none" editable={!busy}
      accessibilityLabel="Submission link" placeholder="Submission link" placeholderTextColor={palette.muted}
      value={link} onChangeText={(value) => { setLink(value); setKey(randomUUID()); }} />}
    {item.submission_types.includes("FILE") && <Action label="Choose up to three PDF, JPEG or PNG files" palette={palette}
      run={() => void pickFiles()} disabled={busy} />}
    {files.length > 0 && <>
      <Text style={{ color: palette.text }}>{files.map((file) => file.name).join(", ")}</Text>
      <Action label="Remove selected files" palette={palette} disabled={busy} run={() => { setFiles([]); setKey(randomUUID()); }} />
    </>}
    <Action label={current ? "Submit new version" : "Submit work"} palette={palette} run={() => void send()}
      disabled={busy || !(text.trim() || link.trim() || files.length)} />
    {status && <Text accessibilityLiveRegion="polite" style={{ color: palette.text }}>{status}</Text>}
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
      <Text accessibilityRole="header" style={{ color: palette.text, fontWeight: "700" }}>Released mark</Text>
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
  const palette = useColorScheme() === "dark" ? darkColor : color;
  const list = usePage(studentItems);
  const [item, setItem] = useState<StudentItem>();
  return <View style={{ gap: spacing.lg }}>
    <Text accessibilityRole="header" style={{ color: palette.text, fontSize: 26, fontWeight: "700" }}>Assessments</Text>
    {item ? <>
      <Action label="Back to assessments" palette={palette} run={() => { setItem(undefined); list.reload(); }} />
      <StudentItemDetails key={item.id} item={item} palette={palette} />
    </> : <>
      {list.data?.results.map((row) => <Action key={row.id} label={`${row.title} · ${row.state} · ${formatDate(row.effective_ends_at)}`}
        palette={palette} run={() => setItem(row)} />)}
      {list.data?.results.length === 0 && <Text style={{ color: palette.muted }}>No assessments have been published for your modules.</Text>}
      <PageControls state={list} palette={palette} />
    </>}
  </View>;
}

export function LecturerItemWorkspace({ itemId, draftCategoryId }: { itemId: string; draftCategoryId?: string }) {
  const palette = useColorScheme() === "dark" ? darkColor : color;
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
    <Text accessibilityRole="header" style={{ color: palette.text, fontWeight: "700" }}>Submissions</Text>
    {viewing ? <>
      <Action label="Back to submissions" palette={palette} run={() => setViewing(undefined)} />
      <VersionHistory key={viewing.id} record={viewing} palette={palette} />
    </> : <>
      {listing.data?.results.map((record) => <Action key={record.id} palette={palette}
        label={`Roster entry ${record.module_enrollment_id} · ${formatDate(record.submitted_at)}`} run={() => setViewing(record)} />)}
      {listing.data?.results.length === 0 && <Text style={{ color: palette.muted }}>No work has been submitted.</Text>}
      <PageControls state={listing} palette={palette} />
    </>}
  </View>;
}
