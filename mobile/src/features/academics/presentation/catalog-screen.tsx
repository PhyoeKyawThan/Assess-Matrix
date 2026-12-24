import { LocaleText, Text, TextInput, LocalizedInput, LocalizedTextarea } from "@/shared/i18n/localized-text";
import { useAppTheme } from "@/shared/theme/theme-provider";
import { Link } from "expo-router";
import { loadCatalog } from "@/features/assessments/data/lecturer-catalog";
import { draftPlans, marksFromUnits, markUnits, type DraftPlan } from "@/features/assessments/data/plan-allocations";
import { PageHeading, Panel } from "@/shared/components/workspace";
import { Picker } from "@react-native-picker/picker";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Modal, Platform, Pressable, ScrollView, View } from "react-native";

import { DatePickerField } from "@/shared/components/date-picker-field";
import { Icon } from "@/shared/components/icon";
import { PageNavigation } from "@/shared/components/page-navigation";
import type { IconName } from "@/shared/components/icon";
import type { EnrollmentStudentOption, EnrollmentStudentOptionPage } from "@/shared/api/generated";
import { spacing, type Palette } from "@/shared/theme/tokens";

import { applyDecision, deleteSemesterModule, listCatalog, listChoices, saveCatalog, searchEnrollmentStudents, transitionAssessment, type CatalogPayload, type CatalogRow } from "../data/catalog-api";
import { catalog, resources, type CatalogResource } from "../domain/catalog";
import { ModuleDirectory } from "./module-directory";
import { CatalogDirectory } from "./catalog-directory";
import { EnrollmentExcelImport } from "./enrollment-excel-import";
import { YearlyLecturersPage } from "./yearly-lecturers-page";

const message = (error: unknown) => error instanceof Error ? error.message : "Request failed.";

function label(resource: CatalogResource, row: CatalogRow) {
  const values = catalog[resource].display.map((key) => {
    if (key === "semester") return `Semester ${row[key]}`;
    return String(row[key] ?? "");
  });
  if (resource === "progression-decisions") values.unshift(row.eligible ? "Eligible" : "Ineligible");
  return values.filter(Boolean).join(" · ");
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
        borderWidth: 1, borderColor: palette.border, borderRadius: 11,
        backgroundColor: selected ? palette.brand : palette.surface,
        opacity: disabled ? 0.5 : 1,
      }}
    >
      <View style={{ flexDirection: "row", alignItems: "center", justifyContent: "center", gap: spacing.xs }}>
        {icon && <Icon name={icon} size={17} color={selected ? palette.onBrand : palette.action} />}
        <Text style={{ color: selected ? palette.onBrand : palette.text, fontWeight: "600", fontSize: 13 }}>{text}</Text>
      </View>
    </Pressable>
  );
}

function ThemedDialogPanel({ children, palette, colorScheme, maxWidth }: {
  children: ReactNode; palette: Palette; colorScheme: "light" | "dark"; maxWidth: number;
}) {
  const commonStyle = {
    width: "100%" as const, maxWidth, maxHeight: "90%" as const,
    padding: spacing.xl, borderWidth: 1, borderColor: palette.border, borderRadius: 18,
    backgroundColor: palette.surface,
  };
  return Platform.OS === "web"
    ? <div className="am-dialog-panel" data-theme={colorScheme} role="document"
      style={{ ...commonStyle, overflow: "auto", color: palette.text, boxShadow: "0 18px 50px #1c2c2a33" }}>{children}</div>
    : <ScrollView accessibilityViewIsModal style={commonStyle} keyboardShouldPersistTaps="handled">{children}</ScrollView>;
}

function RelatedField({ resource, value, onChange, palette }: {
  resource: CatalogResource; value: string; onChange: (value: string) => void; palette: Palette;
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
  const choices = rows;
  const visible = choices.filter((row) => label(resource, row).toLowerCase().includes(search.toLowerCase()));
  const chosen = choices.find((row) => row.id === value);
  return (
    <View style={{ gap: spacing.xs }}>
      {chosen && <Text style={{ color: palette.text }}>Selected: {label(resource, chosen)}</Text>}
      {loading ? <Text style={{ color: palette.muted }}><LocaleText>Loading choices…</LocaleText></Text> : error ? (
        <Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text>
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
  resource === "semester-enrollments" && field === "student_id";

export function CatalogEditor({ resource, item, palette, close, saved, web, plans, initialPlanId, initialOfferingId, reservation }: {
  resource: CatalogResource; item: CatalogRow | null; palette: Palette; close: () => void; saved: (record?: CatalogRow) => void;
  plans?: DraftPlan[]; initialPlanId?: string; initialOfferingId?: string; reservation?: DraftPlan["groups"][number];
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
  const [nativePlans, setNativePlans] = useState<DraftPlan[]>();
  const drafts = plans ?? nativePlans;
  const existingPlan = resource === "assessment-items" && item
    ? drafts?.find((plan) => plan.groups.some((group) => group.id === item.category_id)) : undefined;
  const existingGroup = existingPlan?.groups.find((group) => group.id === item?.category_id);
  const publishBlocked = web?.publishBlocked || (resource === "assessment-items" && item?.state === "DRAFT" && (!drafts || !!existingPlan));
  const readOnlyItem = web?.readOnly || (resource === "assessment-items" && item && !existingPlan) || (assessment && item && item.state !== "DRAFT");
  const formFields = isApply ? [
    { key: "target_period_id", label: "Target period", related: "academic-periods" },
    { key: "target_program_code", label: "Target program", choices: ["CS", "CT"], optional: true },
    { key: "roll_number", label: "New roll number" },
    { key: "target_section", label: "Target section (optional)", optional: true },
  ] as const : resource === "assessment-items" && !item
    ? [
      { key: "assessment_plan_id", label: "Draft plan", related: "assessment-plans" as CatalogResource,
        choices: undefined, kind: undefined, multiple: false, optional: false, edit: false },
      ...catalog[resource].fields.filter((field) => field.key !== "category_id"),
    ]
    : catalog[resource].fields.filter((field) => !item || (field.edit && !readOnlyItem));
  const [values, setValues] = useState<Record<string, string>>(
    () => {
      const initial = item ?? { module_offering_id: initialOfferingId, assessment_plan_id: initialPlanId, title: reservation?.title, allocated_mark: reservation?.allocated_mark };
      return Object.fromEntries(catalog[resource].fields.concat(formFields).map(({ key }) =>
        [key, String((initial as Record<string, unknown>)[key] ?? "")]));
    },
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [availableModules, setAvailableModules] = useState<CatalogRow[]>([]);
  const [confirmAction, setConfirmAction] = useState(false);
  const [directCategoryId, setDirectCategoryId] = useState<string | undefined>(reservation?.id);
  const draft = existingPlan ?? drafts?.find((plan) => plan.id === values.assessment_plan_id);
  const budget = draft ? marksFromUnits(draft.total - draft.reserved + markUnits(reservation?.allocated_mark ?? 0)
    + markUnits(existingGroup?.allocated_mark ?? 0) - (existingGroup?.items ?? [])
      .filter((row) => row.id !== item?.id).reduce((sum, row) => sum + markUnits(row.allocated_mark), 0)) : undefined;
  useEffect(() => {
    if (resource !== "assessment-items" || plans) return;
    let active = true;
    void loadCatalog(false).then((data) => { if (active) setNativePlans(draftPlans(data)); })
      .catch((caught: unknown) => { if (active) setError(message(caught)); });
    return () => { active = false; };
  }, [plans, resource]);
  const [partialDirectSave, setPartialDirectSave] = useState(false);
  const [reason, setReason] = useState("");
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => heading.current?.focus(), []);
  useEffect(() => {
    if (resource !== "semester-enrollments") return;
    let active = true;
    void listChoices("modules").then((rows) => {
      if (active) setAvailableModules(rows);
    }).catch((caught: unknown) => {
      if (active) setError(message(caught));
    });
    return () => { active = false; };
  }, [resource]);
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
  async function submit() {
    setBusy(true);
    setError("");
    let categoryPrepared = !!directCategoryId;
    try {
      const payload: CatalogPayload = {};
      for (const field of formFields) {
        const entered = values[field.key]?.trim() ?? "";
        if (resource === "modules" && item && entered === String(item[field.key] ?? "")) continue;
        const value = resource === "modules" && field.key === "code" ? entered.toUpperCase() : entered;
        if (!value && !("optional" in field && field.optional)) {
          throw new Error(isStudentPicker(resource, field.key) ? "Select a student." : `${field.label} is required.`);
        }
        if (field.key === "target_program_code" && !value) continue;
        const kind = "kind" in field ? field.kind : undefined;
        if (kind === "integer" && !/^\d+$/.test(value)) throw new Error(`${field.label} must be a whole number.`);
        if (kind === "datetime" && !/(Z|[+-]\d\d:\d\d)$/.test(value)) {
          throw new Error(`${field.label} requires a time-zone offset.`);
        }
        payload[field.key] = kind === "integer" ? Number(value) : kind === "boolean" ? value === "true"
          : kind === "one-id-array" ? [value] : "multiple" in field && field.multiple ? value.split(",").filter(Boolean) : value;
      }
      if (resource === "assessment-items" && !item) {
        const planId = String(payload.assessment_plan_id ?? "");

        const allocated = Number(payload.allocated_mark);
        if (budget === undefined) throw new Error("Select a draft plan first.");
        if (!Number.isFinite(allocated) || allocated <= 0 || allocated > Number(budget)) {
          throw new Error(`Allocated marks must be greater than 0 and no more than ${budget} remaining marks.`);
        }
        if (Date.parse(String(payload.starts_at)) >= Date.parse(String(payload.ends_at))) {
          throw new Error("The closing time must be later than the opening time.");
        }
        const category = await saveCatalog("assessment-categories", {
          ...(directCategoryId ? {} : { assessment_plan_id: planId }),
          title: String(payload.title ?? ""),
          allocated_mark: String(payload.allocated_mark ?? ""),
        }, directCategoryId);
        setDirectCategoryId(category.id);
        categoryPrepared = true;
        delete payload.assessment_plan_id;
        payload.category_id = category.id;
      }
      if (resource === "modules" && item && !Object.keys(payload).length) {
        close();
        return;
      }
      if (resource === "semester-enrollments" && item) {
        payload.expected_section = String(item.section ?? "");
      }
      if (isApply && item) {
        await applyDecision(item.id, payload);
        saved();
        return;
      }
      if (resource === "assessment-items" && item && existingGroup && budget !== undefined) {
        const allocated = Number(payload.allocated_mark);
        if (!Number.isFinite(allocated) || allocated <= 0 || allocated > Number(budget)) {
          throw new Error(`Allocated marks must be greater than 0 and no more than ${budget} remaining marks.`);
        }
      }
      const record = await saveCatalog(resource, payload, item?.id);
      if (resource === "assessment-items" && item && existingGroup) {
        const groupUnits = existingGroup.items.reduce((sum, row) =>
          sum + markUnits(row.id === item.id ? String(record.allocated_mark) : row.allocated_mark), 0);
        const renamed = existingGroup.items.length === 1 && existingGroup.title === item.title && record.title !== item.title;
        const changedMarks = String(record.allocated_mark) !== String(item.allocated_mark);
        const direct = existingGroup.items.length === 1 && existingGroup.title === item.title;
        if ((groupUnits !== markUnits(existingGroup.allocated_mark) && (direct || changedMarks)) || renamed) {
          try {
            await saveCatalog("assessment-categories", {
              allocated_mark: marksFromUnits(groupUnits), ...(renamed ? { title: String(record.title) } : {}),
            }, existingGroup.id);
          } catch (caught) {
            throw new Error("The item was saved. Retry to update its plan allocation. " + message(caught));
          }
        }
      }
      saved(record);
    } catch (caught) {
      setError(message(caught));
      setPartialDirectSave(categoryPrepared);
    } finally {
      setBusy(false);
    }
  }
  const fields = formFields.map((field) => {
    const value = values[field.key] ?? "";
    const kind = "kind" in field ? field.kind : undefined;
    const studentPicker = isStudentPicker(resource, field.key);
    const related = "related" in field ? field.related : undefined;
    const choices = resource === "modules" && field.key === "program_codes"
        ? values.semester ? Number(values.semester) <= 2 ? ["CST"] : ["CS", "CT"] : field.choices
        : resource === "semester-enrollments" && field.key === "program_code"
        ? values.semester
          ? Number(values.semester) <= 2 ? ["CST"] : ["CS", "CT"]
          : [...new Set(availableModules.flatMap((row) => Number(row.semester) <= 2 ? ["CST"] : ["CS","CT"]))]

        : resource === "semester-enrollments" && field.key === "semester"
          ? [...new Set(availableModules.map((row) => String(row.semester)).filter((semester) => semester !== "null"))]
      : "choices" in field ? field.choices : undefined;
    const webOptions = related && web?.options[related];
    const multiple = "multiple" in field && field.multiple;
    const selected = multiple ? value.split(",").filter(Boolean) : [value];
    const onChange = (next: string) => setValues((previous) => {
      const updated = { ...previous, [field.key]: next };
      if (resource === "semester-enrollments" && field.key === "semester" && next) {
        const semester = Number(next);
        if (semester <= 2) updated.program_code = "CST";
        else if (previous.program_code === "CST") updated.program_code = "";
      }
      if (resource === "semester-enrollments" && field.key === "program_code" && next === "CST") {
        updated.semester = "";
      }
      if (resource === "modules" && field.key === "semester" && next) {
        updated.program_codes = Number(next) <= 2 ? "CST" : previous.program_codes === "CST" ? "" : (previous.program_codes ?? "");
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
          {resource === "modules" ? choice : choice.charAt(0) + choice.slice(1).toLowerCase()}
        </label>)}</div>
      </fieldset>;
      const options = webOptions ?? choices?.map((choice) => ({ id: choice, label: choice.replaceAll("_", " ") }));
      const directBudget = field.key === "allocated_mark" ? budget : undefined;
      const caption = field.key === "allocated_mark" && directBudget !== undefined
        ? `${field.label} (${directBudget} marks available)`
        : kind === "datetime" ? `${field.label} (Myanmar time)` : field.label;
      return <div key={field.key} className="am-field">
        <label htmlFor={id}>{caption}</label>
        {field.key === "assessment_plan_id" && directBudget === undefined && values.assessment_plan_id && <p className="am-meta">
          {budget ?? "—"} marks available in this plan.
        </p>}
        {options ? <select id={id} value={value} disabled={busy || (field.key === "assessment_plan_id" && !!directCategoryId)} onChange={(event) => onChange(event.target.value)}>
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
        {field.key === "allocated_mark" && budget !== undefined && <Text style={{ color: palette.action }}>{budget} marks available</Text>}
        {field.key === "assessment_plan_id" ? <Picker accessibilityLabel={field.label} enabled={!busy && !!drafts?.length && !directCategoryId}
          selectedValue={value} onValueChange={onChange} style={{ color: palette.text, backgroundColor: palette.surface }}>
          <Picker.Item label={!drafts ? "Loading…" : drafts.length ? "Select a draft plan" : "Create a draft plan first"} value="" />
          {drafts?.map((plan) => <Picker.Item key={plan.id} label={plan.label + " · " + plan.available + " marks available"} value={plan.id} />)}
        </Picker> : studentPicker ? <StudentPicker palette={palette} onChange={onChange} disabled={busy} />
          : related ? <RelatedField key={related} resource={related} value={value} onChange={onChange}
            palette={palette} />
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
    <View style={{ gap: spacing.md, padding: web ? 0 : spacing.lg, borderWidth: web ? 0 : 1, borderColor: palette.border, borderRadius: 18, backgroundColor: palette.surface }}>
      {web ? <h2 ref={heading} tabIndex={-1}>{web.heading}</h2> : (
        <Text accessibilityRole="header" style={{ color: palette.text, fontWeight: "700" }}>
          {item ? label(resource, item) : resource === "modules" ? "New module" : `New entry · ${catalog[resource].label}`}
        </Text>
      )}
      {web && fields.length > 0 ? <div className="am-form-grid am-assessment-fields">{fields}</div> : fields}
      {resource === "assessment-items" && draft && budget !== undefined && formFields.length > 0 && <View
        style={{ gap: 8, padding: 14, borderRadius: 12, backgroundColor: palette.brandTint }}>
        <Text style={{ fontWeight: "700", color: palette.onBrandTint }}>Mark allocation</Text>
        <Text style={{ color: palette.onBrandTint }}>{budget} marks available · {marksFromUnits(draft.total)} total</Text>
        {values.allocated_mark && Number.isFinite(Number(values.allocated_mark)) ?
          <Text accessibilityLiveRegion="polite" style={{ color: Number(values.allocated_mark) > Number(budget) ? palette.error : palette.onBrandTint }}>
            {marksFromUnits(markUnits(budget) - markUnits(values.allocated_mark))} marks remaining after this item
          </Text> : null}
      </View>}
      {error.length > 0 && <Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text>}
      {partialDirectSave && <Text accessibilityLiveRegion="polite" style={{ color: palette.warning }}>The allocation was saved. Retry to finish this item.</Text>}
      {publishBlocked && <Text style={{ color: palette.muted }}>Publish the assessment plan before publishing this item.</Text>}
      {web && confirmAction && action === "publish" && <p className="am-message">
        {resource === "assessment-plans" ? "Publishing freezes the allocation and plan structure." : "Students can see the assessment after publication."}
      </p>}
      {web && confirmAction && action === "close" && <p className="am-message"><LocaleText>Closing early ends student submissions for this item.</LocaleText></p>}
      {confirmAction && action === "revise" && (
        <TextInput accessibilityLabel="Reason for revision" value={reason} onChangeText={setReason} maxLength={500}
          placeholder="Reason for revision" placeholderTextColor={palette.muted}
          style={{ minHeight: 44, borderWidth: 1, borderColor: palette.border, padding: spacing.sm, color: palette.text }} />
      )}
      <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm }}>
        {formFields.length > 0 && editorAction(isApply ? "Apply external decision" : "Save", () => void submit(), busy, true)}
        {action && editorAction(confirmAction ? `Confirm ${action}` : { publish: "Publish", revise: "Create revision", close: "Close item early" }[action],
          () => confirmAction ? void runAction() : setConfirmAction(true),
          busy || !!publishBlocked || (confirmAction && action === "revise" && !reason.trim()), confirmAction)}
        {confirmAction && editorAction("Cancel action", () => setConfirmAction(false), busy)}
        {editorAction("Close", close, busy)}
      </View>
    </View>
  );
}

export function ImportEditor({ close, saved }: { close: () => void; saved: () => void }) {
  return <EnrollmentExcelImport onClose={close} onSaved={saved} />;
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
  const [moduleSearch, setModuleSearch] = useState("");
  const [moduleRows, setModuleRows] = useState<CatalogRow[]>();
  const [calendarYears, setCalendarYears] = useState<CatalogRow[]>([]);
  const [editing, setEditing] = useState<CatalogRow | null>();
  const [deleting, setDeleting] = useState<CatalogRow>();
  const [deleteBusy, setDeleteBusy] = useState(false);
  const [deleteError, setDeleteError] = useState("");
  const [importing, setImporting] = useState(false);
  const [sectionDraft, setSectionDraft] = useState("");
  const [sectionFilter, setSectionFilter] = useState("");
  const [error, setError] = useState("");
  useEffect(() => {
    let ignore = false;
    if (resource === "academic-periods") {
      void listChoices("academic-years").then((rows) => { if (!ignore) setCalendarYears(rows); })
        .catch((caught: unknown) => { if (!ignore) setError(message(caught)); });
      return () => { ignore = true; };
    }
    if (resource === "modules") {
      void listChoices("modules").then((rows) => { if (!ignore) setModuleRows(rows); })
        .catch((caught: unknown) => { if (!ignore) setError(message(caught)); });
      return () => { ignore = true; };
    }
  }, [resource, version]);
  useEffect(() => {
    if (resource === "modules" || resource === "teaching-assignments") return;
    let ignore = false;
    void listCatalog(resource, page, 20, sectionFilter).then((data) => {
      if (!ignore) setResult(data);
    }).catch((caught: unknown) => {
      if (!ignore) setError(message(caught));
    });
    return () => { ignore = true; };
  }, [resource, page, version, sectionFilter]);
  const matches = moduleRows?.filter((row) => [row.code, row.title, row.program_codes, row.semester]
    .join(" ").toLowerCase().includes(moduleSearch.trim().toLowerCase()));
  const directory = resource !== "modules" ? result : matches && {
    count: matches.length, results: matches.slice((page - 1) * 20, page * 20),
    previous: page > 1, next: page * 20 < matches.length,
  };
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
      if (directory && directory.results.length === 1 && page > 1) changePage(page - 1);
    } catch (caught) {
      setDeleteError(message(caught));
    } finally {
      setDeleteBusy(false);
    }
  }
  const descriptions: Partial<Record<CatalogResource, string>> = {
    "modules": "Manage module titles, semesters, and program mappings.",
    "module-offerings": readOnly ? "Open an assigned module to manage assessments and result sheets." : "Browse module assignments and roster coverage.",
    "module-enrollments": "Review students by program, section, and roll number.",
    "teaching-assignments": "Assign lecturers to the module offerings for each term.",
    "progression-decisions": "Record and review external eligibility decisions.",
    "semester-enrollments": "Manage student placements for the active academic term.",
    "assessment-plans": "Build plans, schedule coursework, and review submissions.",
  };
  return (
    <View style={{ gap: spacing.lg }}>
      {!embedded && <PageHeading title={title} subtitle={descriptions[resource]}>
        {readOnly && resource === "module-offerings" && <Link href="/lecturer/assessments" asChild>
          <Pressable accessibilityRole="link" style={{ flexDirection: "row", alignItems: "center", minHeight: 44, gap: 8,
            paddingHorizontal: 14, borderRadius: 11, backgroundColor: palette.action }}>
            <Icon name="assessments" color={palette.onAction} />
            <Text style={{ color: palette.onAction, fontWeight: "700" }}>Assessments</Text>
          </Pressable>
        </Link>}
      </PageHeading>}
      {sections.length > 1 && <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm }}>
        {sections.map((key) => (
          <Button key={key} palette={palette} text={key === "teaching-assignments" ? "Module assignments" : catalog[key].label} icon={key === resource ? "check" : "chevron"} selected={key === resource} onPress={() => {
            if (key === resource) return;
            setEditing(undefined);
            setImporting(false);
            changePage(1);
            setResource(key);
          }} />
        ))}
      </View>}
      {resource === "teaching-assignments" ? <YearlyLecturersPage embedded /> : <>
      <Modal visible={resource === "modules" && editing !== undefined} transparent
        animationType="fade" onRequestClose={() => setEditing(undefined)}>
        <View style={Platform.OS === "web" ? { flex: 1, justifyContent: "center", alignItems: "center", padding: 18, backgroundColor: "#1c2c2a99" } : {
          flex: 1, justifyContent: "center", padding: spacing.lg, backgroundColor: "#1c2c2a99",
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
      <Modal visible={resource === "modules" && !!deleting} transparent
        animationType="fade" onRequestClose={() => { if (!deleteBusy) { setDeleting(undefined); setDeleteError(""); } }}>
        <View style={Platform.OS === "web" ? { flex: 1, justifyContent: "center", alignItems: "center", padding: 18, backgroundColor: "#1c2c2a99" } : {
          flex: 1, justifyContent: "center", padding: spacing.lg, backgroundColor: "#1c2c2a99",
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
      {importing ? <ImportEditor close={() => setImporting(false)} saved={() => {
        setImporting(false);
        setVersion((before) => before + 1);
      }} /> : editing !== undefined && resource !== "modules" ? (
        <CatalogEditor key={editing?.id ?? resource} palette={palette} resource={resource} item={editing}
          close={() => setEditing(undefined)} saved={() => {
            setEditing(undefined);
            setError("");
            setVersion((before) => before + 1);
          }} />
      ) : !readOnly && catalog[resource].fields.length > 0 ? (
        <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm }}>
          <Button palette={palette} text={resource === "modules" ? "Add module" : "Add record"}
            icon="add" onPress={() => setEditing(null)} />
          {resource === "semester-enrollments" && <Button palette={palette} text="Bulk import" icon="upload" onPress={() => setImporting(true)} />}
        </View>
      ) : null}
      {resource === "semester-enrollments" && editing === undefined && !importing && (
        <View style={{ gap: spacing.sm }}>
          <Text style={{ color: palette.text }}>Section</Text>
          <TextInput accessibilityLabel="Section" value={sectionDraft} onChangeText={setSectionDraft}
            maxLength={12} autoCapitalize="characters" placeholder="A, B, C…"
            placeholderTextColor={palette.muted}
            style={{ minHeight: 44, padding: spacing.sm, color: palette.text, borderColor: palette.border, borderWidth: 1 }} />
          <Text style={{ color: palette.muted }}>Leave empty for all, or use * for unsplit.</Text>
          <Button palette={palette} text="Apply filters" icon="filter" onPress={() => {
            setSectionFilter(sectionDraft);
            changePage(1);
            setVersion((before) => before + 1);
          }} />
        </View>
      )}
      {editing && recordDetails?.(resource, editing)}
      <Panel title={catalog[resource].label + (directory ? " · " + directory.count : "")}>
      {resource === "modules" && <TextInput accessibilityLabel="Search modules" value={moduleSearch}
        placeholder="Module code, title, program, or semester" onChangeText={(query) => { setModuleSearch(query); setPage(1); }} />}
      {error ? (
        <>
          <Text accessibilityRole="alert" style={{ color: palette.error }}>{error}</Text>
          <Button palette={palette} text="Retry" icon="retry" onPress={() => { setError(""); setVersion((before) => before + 1); }} />
        </>
      ) : !directory ? <Text style={{ color: palette.muted }}><LocaleText>Loading records…</LocaleText></Text> : (
        <View style={{ gap: spacing.sm }}>
          {directory.results.length === 0 && <Text style={{ color: palette.muted }}>{moduleSearch ? "No records match these filters." : "No records yet."}</Text>}
          {resource === "modules" ? (
            <ModuleDirectory rows={directory.results} palette={palette} edit={readOnly ? undefined : setEditing}
              remove={readOnly ? undefined : (row) => { setDeleteError(""); setDeleting(row); }} />
          ) : resource === "academic-periods" ? <View style={{ flexDirection: "row", gap: 12, flexWrap: "wrap" }}>
            {directory.results.map((period) => {
              const year = calendarYears.find((row) => row.id === period.academic_year_id);
              const date = (value: unknown) => new Date(String(value)).toLocaleString("en-GB", {
                dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Yangon",
              });
              return <View key={period.id} style={{ flexBasis: 270, flexGrow: 1, flexShrink: 1, minWidth: 0, gap: 10,
                padding: 16, borderRadius: 14, borderWidth: 1, borderColor: palette.border, backgroundColor: palette.background }}>
                <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
                  <Icon name="calendar" color={palette.action} />
                  <Text style={{ flex: 1, fontWeight: "700" }}>{year?.name} · Term {period.term}</Text>
                </View>
                <Text style={{ color: palette.muted }}>Start date · {date(period.starts_at)} MMT</Text>
                <Text style={{ color: palette.muted }}>End date · {date(period.ends_at)} MMT</Text>
                {!readOnly && <Button palette={palette} text="Edit" icon="edit" onPress={() => setEditing(period)} />}
              </View>;
            })}
          </View> : <CatalogDirectory resource={resource} rows={directory.results} palette={palette} readOnly={readOnly}
            onEdit={setEditing} />}
          {(directory.previous || directory.next) && <PageNavigation page={page} previous={!!directory.previous} next={!!directory.next} onChange={changePage} />}
        </View>
      )}
      </Panel>
      </>}
    </View>
  );
}
