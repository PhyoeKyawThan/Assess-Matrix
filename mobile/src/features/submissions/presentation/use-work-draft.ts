import { randomUUID } from "expo-crypto";
import { getDocumentAsync, type DocumentPickerAsset } from "expo-document-picker";
import { useState } from "react";

import type { StudentItem, SubmissionRecord } from "@/shared/api/generated";

import { submitWork } from "../data/submission-api";

const types = ["application/pdf", "image/jpeg", "image/png"];
const showError = (error: unknown) => error instanceof Error ? error.message : "The request could not be completed.";

export function useWorkDraft(item: StudentItem, current: SubmissionRecord | undefined, saved: () => void) {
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
    if (busy) return;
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

  function updateText(value: string) {
    setText(value);
    setKey(randomUUID());
  }

  function updateLink(value: string) {
    setLink(value);
    setKey(randomUUID());
  }

  function clearFiles() {
    setFiles([]);
    setKey(randomUUID());
  }

  return { text, link, files, status, busy, send, pickFiles, updateText, updateLink, clearFiles };
}
