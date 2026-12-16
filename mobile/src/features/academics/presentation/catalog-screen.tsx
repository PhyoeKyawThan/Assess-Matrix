import { LocaleText, Text, TextInput, LocalizedInput, LocalizedTextarea } from "@/shared/i18n/localized-text";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { Picker } from "@react-native-picker/picker";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Modal, Platform, Pressable, View } from "react-native";

import { DatePickerField } from "@/shared/components/date-picker-field";
import { Icon } from "@/shared/components/icon";
import type { IconName } from "@/shared/components/icon";
import type { EnrollmentStudentOption, EnrollmentStudentOptionPage } from "@/shared/api/generated";
import { spacing, type Palette } from "@/shared/theme/tokens";

import { applyDecision, deleteSemesterModule, importPlacements, listCatalog, listChoices, saveCatalog, searchEnrollmentStudents, transitionAssessment, type CatalogPayload, type CatalogRow } from "../data/catalog-api";
import { catalog, moduleProgramsForSemester, resources, type CatalogResource } from "../domain/catalog";
import { ModuleDirectory } from "./module-directory";
import { CatalogDirectory } from "./catalog-directory";

const message = (error: unknown) => error instanceof Error ? error.message : "Request failed.";

function label(resource: CatalogResource, row: CatalogRow) {
  if (resource === "curriculum-semesters") {
    const semester = (Number(row.study_year) - 1) * 2 + Number(row.term);
    return `${row.program_code} · ${row.curriculum_version} · Semester ${semester}`;
  }
  const values = catalog[resource].display.map((key) => {
    if (key === "semester") return `Semester ${row[key]}`;
    if (key === "program_name") return String(row[key] ?? "Program unassigned");
    return String(row[key] ?? "");
  });
  if (resource === "curricula") values.push(row.is_frozen ? "Frozen" : "Editable");
  if (resource === "progression-decisions") values.unshift(row.eligible ? "Eligible" : "Ineligible");
  return values.join(" · ");
}

function Button({ text, onPress, palette, selected = false, disabled = false, icon }: {
  text: string; onPress: () => void; palette: Palette; selected?: boolean; disabled?: boolean; icon?: IconName;
}) {
  return (
    <Pressable
      accessibilityRole="button" accessibilityState={{ selected, disabled }}
      disabled={disabled} onPress={onPress}
      style={{
        minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.md,
        borderWidth: 1, borderColor: palette.border, borderRadius: 6,
        backgroundColor: selected ? palette.brand : palette.surface,
        opacity: disabled ? 0.5 : 1,
      }}
    >
      <View style={{ flexDirection: "row", alignItems: "center", justifyContent: "center", gap: spacing.xs }}>
        {icon && <Icon name={icon} size={17} color={selected ? palette.onBrand : palette.action} />}
        <Text style={{ color: selected ? palette.onBrand : palette.text }}>{text}</Text>
      </View>
    </Pressable>
  );
}

function ThemedDialogPanel({ children, palette, colorScheme, maxWidth }: {
  children: ReactNode; palette: Palette; colorScheme: "light" | "dark"; maxWidth: number;
}) {
  const commonStyle = {
    width: "100%" as const, maxWidth, maxHeight: "90%" as const,
    padding: spacing.xl, borderWidth: 1, borderColor: palette.border, borderRadius: 12,
    backgroundColor: palette.surface,
  };
  return Platform.OS === "web"
    ? <div className="am-dialog-panel" data-theme={colorScheme} role="document"
      style={{ ...commonStyle, overflow: "auto", color: palette.text, boxShadow: "0 18px 50px #102d4033" }}>{children}</div>
    : <View accessibilityViewIsModal style={{ ...commonStyle, overflow: "scroll" }}>{children}</View>;
}

function RelatedField({ resource, value, onChange, palette, sectionScope }: {
  resource: CatalogResource; value: string; onChange: (value: string) => void; palette: Palette;
  sectionScope?: { period: string | undefined; stage: string | undefined };
}) {
  const [rows, setRows] = useState<CatalogRow[]>([]);
  const [search, setSearch] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    let ignore = false;
    void listChoices(resource).then((items) => {
      if (!ignore) setRows(items);
    }).catch((caught: unknown) => {
      if (!ignore) setError(message(caught));
    }).finally(() => {
      if (!ignore) setLoading(false);
    });
    return () => { ignore = true; };
  }, [resource]);
  const choices = sectionScope ? rows.filter((row) =>
    row.academic_period_id === sectionScope.period && row.curriculum_semester_id === sectionScope.stage) : rows;
  const visible = choices.filter((row) => label(resource, row).toLowerCase().includes(search.toLowerCase()));
  const chosen = choices.find((row) => row.id === value);
  return (
    <View style={{ gap: spacing.xs }}>
      {chosen && <Text style={{ color: palette.text }}>Selected: {label(resource, chosen)}</Text>}
      {loading ? <Text style={{ color: palette.muted }}><LocaleText>Loading choices…</LocaleText></Text> : error ? (
        <Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text>
      ) : sectionScope && (!sectionScope.period || !sectionScope.stage) ? (
        <Text style={{ color: palette.muted }}><LocaleText>Select a period and curriculum semester first.</LocaleText></Text>
      ) : sectionScope && choices.length === 0 ? (
        <Text style={{ color: palette.muted }}><LocaleText>No sections are set up for this period and semester.</LocaleText></Text>
      ) : choices.length === 0 ? (
        <Text style={{ color: palette.muted }}>Create a record in {catalog[resource].label} first.</Text>
      ) : (
        <>
          <TextInput aria-label={`Filter ${catalog[resource].label}`} value={search} onChangeText={setSearch}
            placeholder="Filter choices" placeholderTextColor={palette.muted}
            style={{ minHeight: 44, color: palette.text, padding: spacing.sm, borderWidth: 1, borderColor: palette.border }} />
          {visible.slice(0, 8).map((row) => (
            <Button key={row.id} palette={palette} text={label(resource, row)} selected={row.id === value} onPress={() => onChange(row.id)} />
          ))}
          {visible.length > 8 && <Text style={{ color: palette.muted }}><LocaleText>Type to narrow the choices.</LocaleText></Text>}
        </>
      )}
    </View>
  );
}

const studentLabel = (student: EnrollmentStudentOption) =>
  student.name ? `${student.name} (${student.username})` : student.username;

function StudentPicker({ onChange, palette, disabled }: {
  onChange: (id: string) => void; palette: Palette; disabled: boolean;
}) {
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState<EnrollmentStudentOption>();
  const [result, setResult] = useState<
    { query: string; data: EnrollmentStudentOptionPage } | { query: string; error: string }
  >();
  const query = search.trim();

  useEffect(() => {
    if (!query || selected) return;
    let ignore = false;
    const timer = setTimeout(() => {
      void searchEnrollmentStudents(query).then((data) => {
        if (!ignore) setResult({ query, data });
      }).catch((caught: unknown) => {
        if (!ignore) setResult({ query, error: message(caught) });
      });
    }, 250);
    return () => { ignore = true; clearTimeout(timer); };
  }, [query, selected]);

  if (selected) return (
    <View style={{ gap: spacing.xs }}>
      <Text accessibilityLiveRegion="polite" style={{ color: palette.text }}>Selected: {studentLabel(selected)}</Text>
      <Button palette={palette} text="Change student" disabled={disabled} onPress={() => {
        setSelected(undefined);
        setSearch("");
        setResult(undefined);
        onChange("");
      }} />
    </View>
  );

  const current = query && result?.query === query ? result : undefined;
  return (
    <View style={{ gap: spacing.xs }}>
      <TextInput accessibilityLabel="Search students" value={search} editable={!disabled} maxLength={301}
        placeholder="Username or full name" placeholderTextColor={palette.muted}
        onChangeText={(text) => {
          if (text.trim() !== query) setResult(undefined);
          setSearch(text);
        }} style={{ minHeight: 44, color: palette.text, padding: spacing.sm, borderWidth: 1, borderColor: palette.border }} />
      {!!query && !current && <Text accessibilityLiveRegion="polite" style={{ color: palette.muted }}><LocaleText>Searching…</LocaleText></Text>}
      {current && ("error" in current ? (
        <Text accessibilityRole="alert" style={{ color: palette.error }}>{current.error}</Text>
      ) : (
        <>
          {current.data.results.map((student) => (
            <Button key={student.id} palette={palette} text={studentLabel(student)} disabled={disabled}
              onPress={() => { setSelected(student); onChange(student.id); }} />
          ))}
          <Text accessibilityLiveRegion="polite" style={{ color: palette.muted }}>
            {current.data.results.length === 0 ? "No active students match this search." :
              current.data.next ? "Type to narrow the choices." : `${current.data.count} matching ${current.data.count === 1 ? "student" : "students"}`}
          </Text>
        </>
      ))}
    </View>
  );
}

const isStudentPicker = (resource: CatalogResource, field: string) =>
  Platform.OS === "web" && resource === "semester-enrollments" && field === "student_id";

export function CatalogEditor({ resource, item, palette, close, saved, web }: {
  resource: CatalogResource; item: CatalogRow | null; palette: Palette; close: () => void; saved: () => void;
  web?: {
    heading: string;
    options: Partial<Record<CatalogResource, { id: string; label: string }[]>>;
    readOnly?: boolean;
    publishBlocked?: boolean;
  };
}) {
  const isApply = item !== null && resource === "progression-decisions" && item.eligible;
  const assessment = resource === "assessment-plans" || resource === "assessment-items" ? resource : undefined;
  const action = assessment && item ? (
    item.state === "DRAFT" ? "publish" :
      assessment === "assessment-plans" && item.state === "PUBLISHED" ? "revise" :
        assessment === "assessment-items" && item.state === "OPEN" ? "close" : undefined
  ) : undefined;
  const readOnlyItem = web?.readOnly || (assessment && item && item.state !== "DRAFT");
  const formFields = isApply ? [
    { key: "target_period_id", label: "Target period", related: "academic-periods" },
    { key: "target_stage_id", label: "Target stage", related: "curriculum-semesters" },
    { key: "target_section_id", label: "Target section", related: "sections" },
    { key: "roll_number", label: "New roll number" },
  ] as const : catalog[resource].fields.filter((field) => !item || (field.edit && !readOnlyItem));
  const [values, setValues] = useState<Record<string, string>>(
    () => Object.fromEntries(formFields.map(({ key }) => [key, String(item?.[key] ?? "")])),
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [confirmFreeze, setConfirmFreeze] = useState(false);
  const [confirmAction, setConfirmAction] = useState(false);
  const [reason, setReason] = useState("");
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => heading.current?.focus(), []);
  async function runAction() {
    if (!action || !assessment || !item) return;
    setBusy(true);
    setError("");
    try {
      await transitionAssessment(assessment, item.id, action, action === "revise" ? reason.trim() : undefined);
      saved();
    } catch (caught) {
      setError(message(caught));
    } finally {
      setBusy(false);
    }
  }
  async function submit(freeze: boolean) {
    setBusy(true);
    setError("");
    try {
      const payload: CatalogPayload = {};
      if (freeze) payload.is_frozen = true;
      else for (const field of formFields) {
        const entered = values[field.key]?.trim() ?? "";
        if (resource === "semester-modules" && item && entered === String(item[field.key] ?? "")) continue;
        const value = resource === "semester-modules" && field.key === "code" ? entered.toUpperCase() : entered;
        if (!value && !("optional" in field && field.optional)) {
          throw new Error(isStudentPicker(resource, field.key) ? "Select a student." : `${field.label} is required.`);
        }
        const kind = "kind" in field ? field.kind : undefined;
        if (kind === "integer" && !/^\d+$/.test(value)) throw new Error(`${field.label} must be a whole number.`);
        if (kind === "datetime" && !/(Z|[+-]\d\d:\d\d)$/.test(value)) {
          throw new Error(`${field.label} requires a time-zone offset.`);
        }
        payload[field.key] = kind === "integer" ? Number(value) : kind === "boolean" ? value === "true"
          : kind === "one-id-array" ? [value] : "multiple" in field && field.multiple ? value.split(",").filter(Boolean) : value;
      }
      if (resource === "semester-modules" && item && !Object.keys(payload).length) {
        close();
        return;
      }
      if (isApply && item) await applyDecision(item.id, payload);
      else await saveCatalog(resource, payload, item?.id);
      saved();
    } catch (caught) {
      setError(message(caught));
    } finally {
      setBusy(false);
    }
  }
  const fields = formFields.map((field) => {
    const value = values[field.key] ?? "";
    const kind = "kind" in field ? field.kind : undefined;
    const studentPicker = isStudentPicker(resource, field.key);
    const related = "related" in field ? field.related : undefined;
    const sectionScope = resource === "semester-enrollments" && field.key === "section_id"
      ? { period: values.academic_period_id, stage: values.curriculum_semester_id }
      : isApply && field.key === "target_section_id"
        ? { period: values.target_period_id, stage: values.target_stage_id }
        : undefined;
    const choices = resource === "semester-modules" && field.key === "program_name"
      ? moduleProgramsForSemester(Number(values.semester))
      : "choices" in field ? field.choices : undefined;
    const webOptions = related && web?.options[related];
    const multiple = "multiple" in field && field.multiple;
    const selected = multiple ? value.split(",").filter(Boolean) : [value];
    const onChange = (next: string) => setValues((previous) => {
      const updated = { ...previous, [field.key]: next };
      if (resource === "semester-enrollments" &&
        (field.key === "academic_period_id" || field.key === "curriculum_semester_id") &&
        previous[field.key] !== next) updated.section_id = "";
      if (isApply && (field.key === "target_period_id" || field.key === "target_stage_id") &&
        previous[field.key] !== next) updated.target_section_id = "";
      if (resource === "semester-modules" && field.key === "semester" &&
        !moduleProgramsForSemester(Number(next)).some((program) => program === previous.program_name)) {
        updated.program_name = "";
      }
      return updated;
    });
    if (web && (webOptions || !related)) {
      const id = `assessment-editor-${field.key}`;
      if (choices && multiple) return <fieldset key={field.key} className="am-assessment-options">
        <legend>{field.label}</legend>
        <div className="am-actions">{choices.map((choice) => <label key={choice}>
          <LocalizedInput type="checkbox" checked={selected.includes(choice)} disabled={busy}
            onChange={(event) => onChange((event.target.checked
              ? [...selected, choice] : selected.filter((entry) => entry !== choice)).join(","))} />
          {choice.charAt(0) + choice.slice(1).toLowerCase()}
        </label>)}</div>
      </fieldset>;
      const options = webOptions ?? choices?.map((choice) => ({ id: choice, label: choice.replaceAll("_", " ") }));
      const caption = kind === "datetime" ? `${field.label} (Myanmar time)` : field.label;
      return <div key={field.key} className="am-field">
        <label htmlFor={id}>{caption}</label>
        {options ? <select id={id} value={value} disabled={busy} onChange={(event) => onChange(event.target.value)}>
          <option value="">{options.length ? `Select ${field.label.toLowerCase()}` : "No eligible records"}</option>
          {options.map((row) => <option key={row.id} value={row.id}>{row.label}</option>)}
        </select> : kind === "datetime" ? <DatePickerField id={id} label={caption} value={value}
          onChange={onChange} kind={kind} palette={palette} disabled={busy} />
          : ["description", "instructions"].includes(field.key)
            ? <LocalizedTextarea id={id} value={value} rows={3} disabled={busy} onChange={(event) => onChange(event.target.value)} />
            : <LocalizedInput id={id} value={value} disabled={busy} onChange={(event) => onChange(event.target.value)} />}
      </div>;
    }
    return (
      <View key={field.key} style={{ gap: spacing.xs }}>
        <Text style={{ color: palette.text }}>{studentPicker ? "Student" : field.label}{kind === "datetime" ? " (Myanmar time)" : ""}</Text>
        {studentPicker ? <StudentPicker palette={palette} onChange={onChange} disabled={busy} />
          : related ? <RelatedField key={related} resource={related} value={value} onChange={onChange}
            palette={palette} sectionScope={sectionScope} />
          : kind === "select" && choices ? (
            <Picker accessibilityLabel={field.label} prompt={field.label} mode="dropdown" enabled={!busy && choices.length > 0}
              selectedValue={value} onValueChange={onChange} dropdownIconColor={palette.text}
              style={{ minHeight: 44, width: "100%", color: palette.text, backgroundColor: palette.surface }}>
              <Picker.Item label={choices.length ? "Select program" : "Select a semester first"} value="" enabled={false} />
              {choices.map((choice) => (
                <Picker.Item key={choice} value={choice}
                  label={choice === "CST" ? "CST — common first year" : choice} />
              ))}
            </Picker>
          ) : choices ? (
          <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm }}>
            {choices.map((choice) => <Button key={choice} palette={palette}
              text={field.key === "semester" ? `Semester ${choice}` : choice.replaceAll("_", " ")}
              selected={selected.includes(choice)} onPress={() => onChange(multiple
                ? (selected.includes(choice) ? selected.filter((entry) => entry !== choice) : [...selected, choice]).join(",")
                : choice)} />)}
          </View>
        ) : kind === "boolean" ? (
          <View style={{ flexDirection: "row", gap: spacing.sm }}>
            <Button palette={palette} text="Eligible" selected={value === "true"} onPress={() => onChange("true")} />
            <Button palette={palette} text="Ineligible" selected={value === "false"} onPress={() => onChange("false")} />
          </View>
        ) : kind === "date" || kind === "datetime" ? (
          <DatePickerField label={kind === "datetime" ? `${field.label} (Myanmar time)` : field.label}
            value={value} onChange={onChange} kind={kind} palette={palette} disabled={busy} />
        ) : (
          <TextInput accessibilityLabel={field.label} value={value} onChangeText={onChange}
            multiline={field.key === "instructions"}
            keyboardType={kind === "integer" ? "number-pad" : "default"}
            placeholderTextColor={palette.muted}
            style={{ minHeight: 44, borderWidth: 1, borderColor: palette.border, padding: spacing.sm, color: palette.text }} />
        )}
      </View>
    );
  });
  function editorAction(text: string, run: () => void, disabled: boolean, primary = false) {
    return web ? <button type="button" className={primary ? "am-button am-primary" : "am-button"}
      disabled={disabled} onClick={run}><Icon name={primary ? "check" : "close"} size={16} /> {text}</button>
      : <Button palette={palette} text={text} icon={primary ? "check" : "close"} disabled={disabled} onPress={run} />;
  }

  return (
    <View style={{ gap: spacing.md, padding: web ? 0 : spacing.lg, borderWidth: web ? 0 : 1, borderColor: palette.border }}>
      {web ? <h2 ref={heading} tabIndex={-1}>{web.heading}</h2> : (
        <Text accessibilityRole="header" style={{ color: palette.text, fontWeight: "700" }}>
          {item ? label(resource, item) : resource === "semester-modules" ? "New module" : `New entry · ${catalog[resource].label}`}
        </Text>
      )}
      {web && fields.length > 0 ? <div className="am-form-grid am-assessment-fields">{fields}</div> : fields}
      {error.length > 0 && <Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text>}
      {web?.publishBlocked && <p className="am-meta"><LocaleText>Publish the assessment plan before publishing this item.</LocaleText></p>}
      {web && confirmAction && action === "publish" && <p className="am-message">
        {resource === "assessment-plans" ? "Publishing freezes the allocation and plan structure." : "Students can see the assessment after publication."}
      </p>}
      {web && confirmAction && action === "close" && <p className="am-message"><LocaleText>Closing early ends student submissions for this item.</LocaleText></p>}
      {confirmAction && action === "revise" && (
        <TextInput accessibilityLabel="Reason for revision" value={reason} onChangeText={setReason} maxLength={500}
          placeholder="Reason for revision" placeholderTextColor={palette.muted}
          style={{ minHeight: 44, borderWidth: 1, borderColor: palette.border, padding: spacing.sm, color: palette.text }} />
      )}
      {confirmFreeze && <Text style={{ color: palette.text }}><LocaleText>Freezing preserves all stages and module mappings. Future changes require a new version.</LocaleText></Text>}
      <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm }}>
        {formFields.length > 0 && editorAction(isApply ? "Apply external decision" : "Save", () => void submit(false), busy, true)}
        {action && editorAction(confirmAction ? `Confirm ${action}` : { publish: "Publish", revise: "Create revision", close: "Close item early" }[action],
          () => confirmAction ? void runAction() : setConfirmAction(true),
          busy || !!web?.publishBlocked || (confirmAction && action === "revise" && !reason.trim()), confirmAction)}
        {web && confirmAction && editorAction("Cancel action", () => setConfirmAction(false), busy)}
        {item && resource === "curricula" && !item.is_frozen && (
          <Button palette={palette} text={confirmFreeze ? "Confirm freeze" : "Freeze version"} disabled={busy}
            onPress={() => confirmFreeze ? void submit(true) : setConfirmFreeze(true)} />
        )}
        {editorAction("Close", close, busy)}
      </View>
    </View>
  );
}

export function ImportEditor({ palette, close, saved }: { palette: Palette; close: () => void; saved: () => void }) {
  const [text, setText] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit() {
    setBusy(true);
    setError("");
    try {
      const entries: unknown = JSON.parse(text);
      if (!Array.isArray(entries)) throw new Error("Paste a JSON array of enrollment rows.");
      await importPlacements(entries as CatalogPayload[]);
      saved();
    } catch (caught) {
      setError(message(caught));
    } finally {
      setBusy(false);
    }
  }
  return (
    <View style={{ gap: spacing.sm }}>
      <Text style={{ color: palette.text }}>
        Paste 1–100 rows as a JSON array. Include student_id, academic_period_id,
        curriculum_semester_id, section_id and roll_number in each row.
      </Text>
      <TextInput accessibilityLabel="Enrollment rows as JSON" value={text} onChangeText={setText}
        multiline autoCorrect={false} autoCapitalize="none"
        style={{ minHeight: 100, color: palette.text, borderColor: palette.border, borderWidth: 1, padding: spacing.sm }} />
      {error && <Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text>}
      <Button palette={palette} text="Import placements" onPress={() => void submit()} disabled={busy} />
      <Button palette={palette} text="Cancel" onPress={close} disabled={busy} />
    </View>
  );
}

export function CatalogScreen({ sections = resources, title = "Academic management", readOnly = false, embedded = false, recordDetails }: {
  sections?: readonly CatalogResource[]; title?: string; readOnly?: boolean; embedded?: boolean;
  recordDetails?: (resource: CatalogResource, row: CatalogRow) => ReactNode;
} = {}) {
  const { palette, colorScheme } = useAppTheme();
  const [resource, setResource] = useState<CatalogResource>(sections[0] ?? "academic-years");
  const [page, setPage] = useState(1);
  const [version, setVersion] = useState(0);
  const [result, setResult] = useState<Awaited<ReturnType<typeof listCatalog>>>();
  const [editing, setEditing] = useState<CatalogRow | null>();
  const [deleting, setDeleting] = useState<CatalogRow>();
  const [deleteBusy, setDeleteBusy] = useState(false);
  const [deleteError, setDeleteError] = useState("");
  const [importing, setImporting] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    let ignore = false;
    void listCatalog(resource, page).then((data) => {
      if (!ignore) setResult(data);
    }).catch((caught: unknown) => {
      if (!ignore) setError(message(caught));
    });
    return () => { ignore = true; };
  }, [resource, page, version]);
  function changePage(next: number) {
    setResult(undefined);
    setError("");
    setPage(next);
  }
  async function confirmModuleDelete() {
    if (!deleting) return;
    setDeleteBusy(true);
    setDeleteError("");
    try {
      await deleteSemesterModule(deleting.id);
      setDeleting(undefined);
      setVersion((before) => before + 1);
      if (result && result.results.length === 1 && page > 1) changePage(page - 1);
    } catch (caught) {
      setDeleteError(message(caught));
    } finally {
      setDeleteBusy(false);
    }
  }
  return (
    <View style={{ gap: spacing.lg }}>
      {!embedded && <Text accessibilityRole="header" style={{ color: palette.text, fontSize: 26, fontWeight: "700" }}>{title}</Text>}
      {sections.length > 1 && <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm }}>
        {sections.map((key) => (
          <Button key={key} palette={palette} text={catalog[key].label} icon={key === resource ? "check" : "chevron"} selected={key === resource} onPress={() => {
            if (key === resource) return;
            setEditing(undefined);
            setImporting(false);
            changePage(1);
            setResource(key);
          }} />
        ))}
      </View>}
      <Modal visible={resource === "semester-modules" && editing !== undefined} transparent
        animationType="fade" onRequestClose={() => setEditing(undefined)}>
        <View style={Platform.OS === "web" ? { flex: 1, justifyContent: "center", alignItems: "center", padding: 18, backgroundColor: "#102d40a8" } : {
          flex: 1, justifyContent: "center", padding: spacing.lg, backgroundColor: "#102d40a8",
        }}>
          <ThemedDialogPanel palette={palette} colorScheme={colorScheme} maxWidth={680}>
            {editing !== undefined && <CatalogEditor key={editing?.id ?? resource} palette={palette} resource={resource} item={editing}
              web={Platform.OS === "web" ? { heading: editing ? `Edit ${editing.code}` : "Add module", options: {} } : undefined}
              close={() => setEditing(undefined)} saved={() => {
                setEditing(undefined);
                setError("");
                setVersion((before) => before + 1);
              }} />}
          </ThemedDialogPanel>
        </View>
      </Modal>
      <Modal visible={resource === "semester-modules" && !!deleting} transparent
        animationType="fade" onRequestClose={() => { if (!deleteBusy) { setDeleting(undefined); setDeleteError(""); } }}>
        <View style={Platform.OS === "web" ? { flex: 1, justifyContent: "center", alignItems: "center", padding: 18, backgroundColor: "#102d40a8" } : {
          flex: 1, justifyContent: "center", padding: spacing.lg, backgroundColor: "#102d40a8",
        }}>
          <ThemedDialogPanel palette={palette} colorScheme={colorScheme} maxWidth={480}>
            <View style={{ gap: spacing.md }}>
              <Text accessibilityRole="header" style={{ color: palette.text, fontSize: 20, fontWeight: "700" }}><LocaleText>Delete module?</LocaleText></Text>
              {deleting && <Text style={{ color: palette.text }}>{deleting.code} · {deleting.title}. This cannot be undone.</Text>}
              {deleteError && <Text accessibilityRole="alert" style={{ color: palette.error }}>{deleteError}</Text>}
              <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm }}>
                <Button palette={palette} text="Delete module" disabled={deleteBusy} onPress={() => void confirmModuleDelete()} />
                <Button palette={palette} text="Cancel" disabled={deleteBusy} onPress={() => { setDeleting(undefined); setDeleteError(""); }} />
              </View>
            </View>
          </ThemedDialogPanel>
        </View>
      </Modal>
      {importing ? <ImportEditor palette={palette} close={() => setImporting(false)} saved={() => {
        setImporting(false);
        setVersion((before) => before + 1);
      }} /> : editing !== undefined ? (
        <CatalogEditor key={editing?.id ?? resource} palette={palette} resource={resource} item={editing}
          web={Platform.OS === "web" && resource === "semester-modules"
            ? { heading: editing ? `Edit ${editing.code}` : "New module", options: {} } : undefined}
          close={() => setEditing(undefined)} saved={() => {
            setEditing(undefined);
            setError("");
            setVersion((before) => before + 1);
          }} />
      ) : !readOnly && catalog[resource].fields.length > 0 ? (
        <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm }}>
          <Button palette={palette} text={resource === "semester-modules" ? "Add module" : "Add record"}
            icon="add" onPress={() => setEditing(null)} />
          {resource === "semester-enrollments" && <Button palette={palette} text="Bulk import" icon="upload" onPress={() => setImporting(true)} />}
        </View>
      ) : null}
      {editing && recordDetails?.(resource, editing)}
      {error ? (
        <>
          <Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text>
          <Button palette={palette} text="Retry" icon="retry" onPress={() => { setError(""); setVersion((before) => before + 1); }} />
        </>
      ) : !result ? <Text style={{ color: palette.muted }}><LocaleText>Loading records…</LocaleText></Text> : (
        <View style={{ gap: spacing.sm }}>
          {result.results.length === 0 && <Text style={{ color: palette.muted }}><LocaleText>No records yet.</LocaleText></Text>}
          {resource === "semester-modules" ? (
            <ModuleDirectory rows={result.results} palette={palette} edit={readOnly ? undefined : setEditing}
              remove={readOnly ? undefined : (row) => { setDeleteError(""); setDeleting(row); }} />
          ) : <CatalogDirectory resource={resource} rows={result.results} palette={palette} readOnly={readOnly}
            onEdit={setEditing} />}
          <View style={{ flexDirection: "row", gap: spacing.sm, alignItems: "center" }}>
            <Button palette={palette} text="Previous" disabled={!result.previous} onPress={() => changePage(page - 1)} />
            <Text style={{ color: palette.text }}>Page {page}</Text>
            <Button palette={palette} text="Next" disabled={!result.next} onPress={() => changePage(page + 1)} />
          </View>
        </View>
      )}
    </View>
  );
}
