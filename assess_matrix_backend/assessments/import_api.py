"""Validated, staged and atomic assessment setup workbook import."""

import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile

from defusedxml import ElementTree as ET
from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from academics.import_api import _issue, _read_xlsx, _table
from academics.import_template import CONTENT_TYPE
from academics.models import ModuleOffering, Term, TermCurriculumModule
from assessments.common import (
    audit,
    record_idempotency,
    replay_idempotency,
    require_role,
    stage_plan_category_positions,
)
from assessments.models import (
    AssessmentCategory,
    AssessmentImportBatch,
    AssessmentItem,
    AssessmentPlan,
    PlanCategory,
)
from core.errors import Conflict
from results.evidence import require_open

PLAN_HEADERS = ["program_code", "semester_number", "module_code", "total_mark", "scheduled_start_at", "scheduled_end_at"]
CATEGORY_HEADERS = ["program_code", "semester_number", "module_code", "category_code", "allocated_marks", "position"]
ITEM_HEADERS = ["program_code", "semester_number", "module_code", "section_code", "item_code", "item_name", "category_code", "distributed_mark", "mode_code", "opens_at", "closes_at"]
SHEET_HEADERS = {"AssessmentPlans": PLAN_HEADERS, "PlanCategories": CATEGORY_HEADERS, "AssessmentItems": ITEM_HEADERS}
MAX_IMPORT_ROWS = 5000
AMOUNT_RE = re.compile(r"^(?:0|[1-9][0-9]?)(?:\.[0-9]{1,2})?$|^100(?:\.0{1,2})?$")
DATE_SERIAL_RE = re.compile(r"^[0-9]+(?:\.[0-9]+)?$")
SHEET_NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


class PreviewInput(serializers.Serializer):
    term_id = serializers.CharField()
    file = serializers.FileField()


class ConfirmInput(serializers.Serializer):
    preview_digest = serializers.RegexField(r"^[a-f0-9]{64}$")
    base_revision = serializers.IntegerField(min_value=1)


class ImportPermission(IsAuthenticated):
    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        require_role(request, {"administrator", "student_affairs"})
        return True


def _blank_record(sheet, row_number, source_file):
    return {"source_file": source_file, "sheet": sheet, "row": row_number}


def _raw_sheets(raw, source_file):
    sheets = _read_xlsx(raw)
    errors = []
    with ZipFile(BytesIO(raw)) as archive:
        workbook = ET.fromstring(archive.read("xl/workbook.xml"))
    workbook_properties = workbook.find("m:workbookPr", SHEET_NS)
    date1904 = bool(workbook_properties is not None and workbook_properties.attrib.get("date1904", "0").lower() in {"1", "true"})
    raw_rows: dict = {"plans": [], "categories": [], "items": [], "date1904": date1904}
    names = {"AssessmentPlans": "plans", "PlanCategories": "categories", "AssessmentItems": "items"}
    for sheet_name, rows in sheets.items():
        if sheet_name not in names and any(any(str(value).strip() for value in cells.values()) for _, cells in rows):
            errors.append(_issue(sheet_name, 1, "sheet", "unexpected_sheet", "Only AssessmentPlans, PlanCategories and AssessmentItems may contain data."))
    for sheet_name, headers in SHEET_HEADERS.items():
        if sheet_name not in sheets:
            errors.append(_issue(sheet_name, 1, "sheet", "missing_sheet", "Required sheet is missing."))
            continue
        actual, records = _table(sheets[sheet_name])
        if actual != headers:
            errors.append(_issue(sheet_name, 1, "headers", "invalid_headers", f"Expected the exact header row: {', '.join(headers)}."))
            continue
        if len(records) > MAX_IMPORT_ROWS:
            errors.append(_issue(sheet_name, MAX_IMPORT_ROWS + 2, "rows", "row_limit_exceeded", "A sheet may contain at most 5,000 data rows."))
            continue
        for row_number, values in records:
            if not any(value.strip() for value in values.values()):
                continue
            raw_rows[names[sheet_name]].append({**_blank_record(sheet_name, row_number, source_file), **values})
    if not any(raw_rows[key] for key in ("plans", "categories", "items")):
        errors.append(_issue("AssessmentPlans", 2, "rows", "empty_workbook", "Enter at least one assessment row before preview."))
    return raw_rows, errors


def _amount(value, *, positive=False):
    text = str(value or "").strip()
    if not AMOUNT_RE.fullmatch(text):
        raise ValueError("Enter a mark from 0 through 100 with at most two decimal places.")
    amount = Decimal(text).quantize(Decimal("0.01"))
    if positive and amount <= 0:
        raise ValueError("Mark allocation must be greater than zero.")
    return amount


def _date_time(value, *, date1904=False):
    text = str(value or "").strip()
    if not text:
        return None
    parsed = parse_datetime(text)
    if parsed is None and DATE_SERIAL_RE.fullmatch(text):
        serial = Decimal(text)
        if serial < 0 or (serial == 0 and not date1904) or serial >= Decimal("3000000"):
            raise ValueError("Excel date serial is outside the supported range.")
        epoch = datetime(1904, 1, 1) if date1904 else datetime(1899, 12, 30)
        if not date1904 and serial < Decimal("60"):
            serial += Decimal("1")
        parsed = epoch + timedelta(days=float(serial))
        return timezone.make_aware(parsed, timezone.get_current_timezone())
    if parsed is None:
        raise ValueError("Use an ISO 8601 date-time or an Excel date/time cell.")
    if timezone.is_naive(parsed):
        raise ValueError("Text date-times must include a timezone offset.")
    return parsed


def _mapping(term, program_code, semester_number, module_code):
    return list(TermCurriculumModule.objects.select_related(
        "curriculum_module__module", "curriculum_module__program_semester__program"
    ).filter(
        term_program_semester__term_program__term=term,
        term_program_semester__term_program__is_active=True,
        term_program_semester__term_program__program__is_active=True,
        term_program_semester__is_active=True,
        term_program_semester__program_semester__is_active=True,
        term_program_semester__program_semester__program__code=program_code,
        term_program_semester__program_semester__semester_number=semester_number,
        curriculum_module__program_semester__program__is_active=True,
        curriculum_module__program_semester__is_active=True,
        curriculum_module__module__code=module_code,
        curriculum_module__module__is_active=True,
        curriculum_module__is_active=True,
        is_active=True,
    ))


def _row_output(raw, record_type, key, values, action):
    return {
        "source_file": raw["source_file"], "sheet": raw["sheet"], "row": raw["row"],
        "record_type": record_type,
        "program_code": key[0] if key else "", "semester_number": key[1] if key else 1,
        "module_code": key[2] if key else "", "section_code": values.get("section_code"),
        "category_code": values.get("category_code"), "item_code": values.get("item_code"),
        "item_name": values.get("item_name"), "total_mark": values.get("total_mark"),
        "allocated_marks": values.get("allocated_marks"), "distributed_mark": values.get("distributed_mark"),
        "mode_code": values.get("mode_code"), "scheduled_start_at": values.get("scheduled_start_at"),
        "scheduled_end_at": values.get("scheduled_end_at"), "opens_at": values.get("opens_at"),
        "closes_at": values.get("closes_at"), "position": values.get("position"), "action": action,
    }


def _analyze(term, raw_stage):
    errors: list[dict] = []
    warnings: list[dict] = []
    output_rows = []
    plans, categories, items = [], [], []

    def issue(raw, field, code, message):
        errors.append(_issue(raw["sheet"], raw["row"], field, code, message))

    for raw in raw_stage["plans"]:
        try:
            program = raw.get("program_code", "").strip().upper()
            module = raw.get("module_code", "").strip().upper()
            semester = int(raw.get("semester_number", ""))
            total = _amount(raw.get("total_mark"), positive=True)
            start = _date_time(raw.get("scheduled_start_at"), date1904=raw_stage.get("date1904", False))
            end = _date_time(raw.get("scheduled_end_at"), date1904=raw_stage.get("date1904", False))
            if not program or not module or semester < 1:
                raise ValueError("Program, positive semester number, and module code are required.")
            if (start is None) != (end is None) or (start and start >= end):
                raise ValueError("Provide both ordered schedule endpoints or leave both empty.")
            matches = _mapping(term, program, semester, module)
            if len(matches) != 1:
                raise ValueError("The module must resolve to exactly one active mapping in this term.")
            mapping = matches[0]
            key = (program, semester, module)
            record = {"source_file": raw["source_file"], "sheet": raw["sheet"], "row": raw["row"], "key": list(key), "curriculum_module_id": mapping.curriculum_module_id, "total_mark": format(total, ".2f"), "scheduled_start_at": start.isoformat() if start else None, "scheduled_end_at": end.isoformat() if end else None}
            plans.append(record)
            output_rows.append(_row_output(raw, "plan", key, {"total_mark": record["total_mark"], "scheduled_start_at": record["scheduled_start_at"], "scheduled_end_at": record["scheduled_end_at"]}, "create"))
        except (ValueError, TypeError) as exc:
            issue(raw, "module_code", "invalid_plan", str(exc))

    plan_keys = [tuple(row["key"]) for row in plans]
    if len(plan_keys) != len(set(plan_keys)):
        seen = set()
        for row in plans:
            key = tuple(row["key"])
            if key in seen:
                errors.append(_issue(row["sheet"], row["row"], "module_code", "duplicate_plan", "Each term curriculum module may have one plan row."))
            seen.add(key)
    mapping_ids = {tuple(row["key"]): row["curriculum_module_id"] for row in plans}

    for raw in raw_stage["categories"]:
        try:
            program = raw.get("program_code", "").strip().upper()
            module = raw.get("module_code", "").strip().upper()
            semester = int(raw.get("semester_number", ""))
            code = raw.get("category_code", "").strip().upper()
            amount = _amount(raw.get("allocated_marks"), positive=True)
            position = int(raw.get("position", ""))
            if not program or not module or semester < 1 or position < 1:
                raise ValueError("Program, positive semester, module, and positive position are required.")
            key = (program, semester, module)
            found = mapping_ids.get(key)
            if not found:
                matches = _mapping(term, program, semester, module)
                if len(matches) != 1:
                    raise ValueError("The module must resolve to exactly one active mapping in this term.")
                found = matches[0].curriculum_module_id
            category = AssessmentCategory.objects.filter(code=code, is_active=True).first()
            if not category:
                raise ValueError("Category code must match an active assessment category.")
            record = {"source_file": raw["source_file"], "sheet": raw["sheet"], "row": raw["row"], "key": list(key), "curriculum_module_id": found, "assessment_category_id": category.pk, "category_code": category.code, "allocated_marks": format(amount, ".2f"), "position": position}
            categories.append(record)
            output_rows.append(_row_output(raw, "category", key, {"category_code": category.code, "allocated_marks": record["allocated_marks"], "position": position}, "create"))
        except (ValueError, TypeError) as exc:
            issue(raw, "category_code", "invalid_category", str(exc))

    for raw in raw_stage["items"]:
        try:
            program = raw.get("program_code", "").strip().upper()
            module = raw.get("module_code", "").strip().upper()
            semester = int(raw.get("semester_number", ""))
            section = raw.get("section_code", "").strip()
            item_code = raw.get("item_code", "").strip().upper()
            item_name = raw.get("item_name", "").strip()
            category_code = raw.get("category_code", "").strip().upper()
            amount = _amount(raw.get("distributed_mark"), positive=True)
            mode = raw.get("mode_code", "").strip().lower()
            start = _date_time(raw.get("opens_at"), date1904=raw_stage.get("date1904", False))
            end = _date_time(raw.get("closes_at"), date1904=raw_stage.get("date1904", False))
            if not program or not module or semester < 1 or not section or not item_code or not item_name:
                raise ValueError("Program, positive semester, module, exact section, item code, and item name are required.")
            if mode not in {"online", "in_person", "hybrid"}:
                raise ValueError("Mode must be online, in_person, or hybrid.")
            if (start is None) != (end is None) or (start and start >= end):
                raise ValueError("Provide both ordered item-window endpoints or leave both empty.")
            key = (program, semester, module)
            mapping_id = mapping_ids.get(key)
            if not mapping_id:
                matches = _mapping(term, program, semester, module)
                if len(matches) != 1:
                    raise ValueError("The module must resolve to exactly one active mapping in this term.")
                mapping_id = matches[0].curriculum_module_id
            offering = ModuleOffering.objects.filter(term=term, curriculum_module_id=mapping_id, section_code=section, state="active").first()
            if not offering:
                raise ValueError("An active offering for this exact section must already exist in the selected term.")
            category = AssessmentCategory.objects.filter(code=category_code, is_active=True).first()
            if not category:
                raise ValueError("Category code must match an active assessment category.")
            record = {"source_file": raw["source_file"], "sheet": raw["sheet"], "row": raw["row"], "key": list(key), "curriculum_module_id": mapping_id, "module_offering_id": offering.pk, "section_code": offering.section_code, "assessment_category_id": category.pk, "category_code": category.code, "item_code": item_code, "item_name": item_name, "distributed_mark": format(amount, ".2f"), "mode_code": mode, "opens_at": start.isoformat() if start else None, "closes_at": end.isoformat() if end else None}
            items.append(record)
            output_rows.append(_row_output(raw, "item", key, {**record, "distributed_mark": record["distributed_mark"]}, "create"))
        except (ValueError, TypeError) as exc:
            issue(raw, "item_code", "invalid_item", str(exc))

    # Resolve existing and staged plans so category and item validation is term-wide.
    module_ids = {row["curriculum_module_id"] for row in plans + categories + items}
    existing_plans = {row.curriculum_module_id: row for row in AssessmentPlan.objects.filter(term=term, curriculum_module_id__in=module_ids).prefetch_related("categories__assessment_category", "items__plan_category__assessment_category")}
    plan_inputs = {row["curriculum_module_id"]: row for row in plans}
    categories_by_module = defaultdict(list)
    for row in categories:
        categories_by_module[row["curriculum_module_id"]].append(row)
    for module_id, rows in categories_by_module.items():
        codes = [row["category_code"] for row in rows]
        positions = [row["position"] for row in rows]
        if len(codes) != len(set(codes)) or len(positions) != len(set(positions)):
            for row in rows:
                errors.append(_issue(row["sheet"], row["row"], "category_code", "duplicate_category", "Category codes and positions must be unique within a plan."))
        target_total = Decimal(plan_inputs[module_id]["total_mark"]) if module_id in plan_inputs else (existing_plans[module_id].total_mark if module_id in existing_plans else Decimal("0.00"))
        allocation_sum = sum((Decimal(row["allocated_marks"]) for row in rows), Decimal("0.00"))
        if allocation_sum > target_total:
            for row in rows:
                errors.append(_issue(row["sheet"], row["row"], "allocated_marks", "plan_total_exceeded", "Plan category allocations cannot exceed the plan total."))

    for row in plans:
        module_id = row["curriculum_module_id"]
        current = existing_plans.get(module_id)
        target_total = Decimal(row["total_mark"])
        if current:
            row["plan_id"] = current.pk
            if current.state != "draft" and (current.state != "active" or current.total_mark != target_total or current.scheduled_start_at != (parse_datetime(row["scheduled_start_at"]) if row["scheduled_start_at"] else None) or current.scheduled_end_at != (parse_datetime(row["scheduled_end_at"]) if row["scheduled_end_at"] else None)):
                errors.append(_issue(row["sheet"], row["row"], "total_mark", "locked_plan", "An active or retired plan can only be imported with unchanged values."))
            row["action"] = "unchanged" if current.total_mark == target_total and current.scheduled_start_at == (parse_datetime(row["scheduled_start_at"]) if row["scheduled_start_at"] else None) and current.scheduled_end_at == (parse_datetime(row["scheduled_end_at"]) if row["scheduled_end_at"] else None) else "update"
        else:
            row["action"] = "create"
        for out in output_rows:
            if out["record_type"] == "plan" and (out["program_code"], out["semester_number"], out["module_code"]) == tuple(row["key"]):
                out["action"] = row["action"]

    for module_id, plan_input in plan_inputs.items():
        submitted_categories = categories_by_module.get(module_id)
        current_plan = existing_plans.get(module_id)
        if submitted_categories is None and current_plan:
            category_total = sum((category.allocated_marks for category in current_plan.categories.all()), Decimal("0.00"))
            if category_total > Decimal(plan_input["total_mark"]):
                errors.append(_issue(plan_input["sheet"], plan_input["row"], "total_mark", "plan_total_exceeded", "Plan total cannot be lower than its current category allocations."))
        if current_plan and current_plan.state == "draft":
            start = parse_datetime(plan_input["scheduled_start_at"]) if plan_input["scheduled_start_at"] else None
            end = parse_datetime(plan_input["scheduled_end_at"]) if plan_input["scheduled_end_at"] else None
            for existing_item in current_plan.items.exclude(state="cancelled"):
                if start and existing_item.opens_at and existing_item.opens_at < start:
                    errors.append(_issue(plan_input["sheet"], plan_input["row"], "scheduled_start_at", "schedule_conflict", "Plan schedule must contain every existing item window."))
                    break
                if end and existing_item.closes_at and existing_item.closes_at > end:
                    errors.append(_issue(plan_input["sheet"], plan_input["row"], "scheduled_end_at", "schedule_conflict", "Plan schedule must contain every existing item window."))
                    break

    for row in categories:
        plan = existing_plans.get(row["curriculum_module_id"])
        current = plan.categories.filter(assessment_category_id=row["assessment_category_id"]).first() if plan else None
        row["action"] = "create" if not current else ("unchanged" if current.allocated_marks == Decimal(row["allocated_marks"]) and current.position == row["position"] else "update")
        for out in output_rows:
            if out["record_type"] == "category" and (out["program_code"], out["semester_number"], out["module_code"], out["category_code"]) == (*row["key"], row["category_code"]):
                out["action"] = row["action"]

    item_keys = [(row["module_offering_id"], row["item_code"]) for row in items]
    if len(item_keys) != len(set(item_keys)):
        for row in items:
            if item_keys.count((row["module_offering_id"], row["item_code"])) > 1:
                errors.append(_issue(row["sheet"], row["row"], "item_code", "duplicate_item", "An offering may contain only one row for an item code."))

    item_existing = {(row.module_offering_id, row.item_code): row for row in AssessmentItem.objects.filter(assessment_plan__term=term, module_offering__curriculum_module_id__in=module_ids).select_related("plan_category__assessment_category", "assessment_plan")}
    for row in items:
        current = item_existing.get((row["module_offering_id"], row["item_code"]))
        if current:
            row["item_id"] = current.pk
            same = (current.item_name == row["item_name"] and current.plan_category.assessment_category_id == row["assessment_category_id"] and current.distributed_mark == Decimal(row["distributed_mark"]) and current.mode_code == row["mode_code"] and current.opens_at == (parse_datetime(row["opens_at"]) if row["opens_at"] else None) and current.closes_at == (parse_datetime(row["closes_at"]) if row["closes_at"] else None))
            if current.state != "draft" and not same:
                errors.append(_issue(row["sheet"], row["row"], "item_code", "locked_item", "A non-draft item can only be imported with unchanged values."))
            row["action"] = "unchanged" if same else "update"
            row["state"] = current.state
        else:
            row["action"] = "create"
            row["state"] = "draft"
        staged_plan = plan_inputs.get(row["curriculum_module_id"])
        current_plan = existing_plans.get(row["curriculum_module_id"])
        plan_start = (parse_datetime(staged_plan["scheduled_start_at"]) if staged_plan["scheduled_start_at"] else None) if staged_plan else (current_plan.scheduled_start_at if current_plan else None)
        plan_end = (parse_datetime(staged_plan["scheduled_end_at"]) if staged_plan["scheduled_end_at"] else None) if staged_plan else (current_plan.scheduled_end_at if current_plan else None)
        item_start = parse_datetime(row["opens_at"]) if row["opens_at"] else None
        item_end = parse_datetime(row["closes_at"]) if row["closes_at"] else None
        if item_start and plan_start and item_start < plan_start:
            errors.append(_issue(row["sheet"], row["row"], "opens_at", "outside_plan_schedule", "Item window must start within the plan schedule."))
        if item_end and plan_end and item_end > plan_end:
            errors.append(_issue(row["sheet"], row["row"], "closes_at", "outside_plan_schedule", "Item window must end within the plan schedule."))
        for out in output_rows:
            if out["record_type"] == "item" and (out["program_code"], out["semester_number"], out["module_code"]) == tuple(row["key"]) and out["section_code"] == row["section_code"] and out["item_code"] == row["item_code"]:
                out["action"] = row["action"]

    # Category sets and section items are checked against the final term state.
    for module_id in module_ids:
        plan = existing_plans.get(module_id)
        if not plan and module_id not in plan_inputs:
            source = next((row for row in categories + items if row["curriculum_module_id"] == module_id), None)
            if source:
                errors.append(_issue(source["sheet"], source["row"], "module_code", "missing_plan", "Create an assessment plan for this term module before importing categories or items."))
            continue
        submitted_categories = categories_by_module.get(module_id)
        if submitted_categories is not None:
            final_categories = submitted_categories
        elif plan:
            final_categories = [{"assessment_category_id": cat.assessment_category_id, "category_code": cat.assessment_category.code, "allocated_marks": format(cat.allocated_marks, ".2f"), "position": cat.position} for cat in plan.categories.all()]
        else:
            final_categories = []
        final_by_cat = {cat["assessment_category_id"]: Decimal(cat["allocated_marks"]) for cat in final_categories}
        if plan and submitted_categories is not None:
            desired_category_ids = set(final_by_cat)
            cancelled_reference = plan.items.filter(state="cancelled").exclude(plan_category__assessment_category_id__in=desired_category_ids).exists()
            if cancelled_reference:
                errors.append(_issue(submitted_categories[0]["sheet"], submitted_categories[0]["row"], "category_code", "category_in_use", "A category referenced by a cancelled historical item cannot be removed."))
        if plan and submitted_categories is not None and plan.state != "draft":
            current = {(cat.assessment_category_id, cat.allocated_marks, cat.position) for cat in plan.categories.all()}
            requested = {(cat["assessment_category_id"], Decimal(cat["allocated_marks"]), cat["position"]) for cat in submitted_categories}
            if current != requested:
                cat_row = submitted_categories[0]
                errors.append(_issue(cat_row["sheet"], cat_row["row"], "category_code", "locked_plan_categories", "Categories of an active plan can only be imported unchanged."))
        final_items = {}
        if plan:
            for old in plan.items.select_related("plan_category"):
                final_items[(old.module_offering_id, old.item_code)] = {"module_offering_id": old.module_offering_id, "item_code": old.item_code, "item_name": old.item_name, "assessment_category_id": old.plan_category.assessment_category_id, "distributed_mark": old.distributed_mark, "state": old.state, "sheet": "AssessmentItems", "row": 1}
        submitted_items = [row for row in items if row["curriculum_module_id"] == module_id]
        for staged in submitted_items:
            final_items[(staged["module_offering_id"], staged["item_code"])] = staged
        by_offering_category: defaultdict[tuple, Decimal] = defaultdict(Decimal)
        cross_section = defaultdict(list)
        for row in final_items.values():
            category_id = row["assessment_category_id"]
            if category_id not in final_by_cat:
                source = next((item for item in submitted_items if item["module_offering_id"] == row["module_offering_id"] and item["item_code"] == row["item_code"]), None)
                if source:
                    errors.append(_issue(source["sheet"], source["row"], "category_code", "category_not_in_plan", "Item category must be allocated to this plan."))
                elif submitted_categories is not None:
                    errors.append(_issue(submitted_categories[0]["sheet"], submitted_categories[0]["row"], "category_code", "category_in_use", "A category used by an existing item cannot be removed unless the item is moved in this workbook."))
                continue
            if row.get("state") != "cancelled":
                by_offering_category[(row["module_offering_id"], category_id)] += Decimal(row["distributed_mark"])
            cross_section[row["item_code"]].append(row)
        for (offering_id, category_id), used in by_offering_category.items():
            if used > final_by_cat[category_id]:
                source = next((item for item in submitted_items if item["module_offering_id"] == offering_id and item["assessment_category_id"] == category_id), None)
                if source:
                    errors.append(_issue(source["sheet"], source["row"], "distributed_mark", "category_overspent", "Items for an offering exceed this category's allocation."))
        for group in cross_section.values():
            first = group[0]
            signature = (first["item_name"], first["assessment_category_id"], Decimal(first["distributed_mark"]))
            if any((row["item_name"], row["assessment_category_id"], Decimal(row["distributed_mark"])) != signature for row in group[1:]):
                for row in group:
                    if row.get("sheet") == "AssessmentItems" and row.get("row", 1) > 1:
                        errors.append(_issue(row["sheet"], row["row"], "item_code", "section_mismatch", "Matching item codes across sections must use the same name, category, and allocated marks."))

    counts = Counter({"plans_created": 0, "plans_updated": 0, "plans_unchanged": 0, "plan_categories_written": 0, "items_created": 0, "items_updated": 0, "items_unchanged": 0})
    action_words = {"create": "created", "update": "updated", "unchanged": "unchanged"}
    for row in plans:
        counts[f"plans_{action_words[row['action']]}"] += 1
    counts["plan_categories_written"] = len(categories)
    for row in items:
        counts[f"items_{action_words[row['action']]}"] += 1
    stage = {"plans": plans, "categories": categories, "items": items}
    return errors, warnings, dict(counts), output_rows, stage


def _batch_data(batch):
    return {"id": str(batch.pk), "term_id": str(batch.term_id), "state": batch.state, "expires_at": batch.expires_at.isoformat(), "base_revision": batch.base_revision, "preview_digest": batch.preview_digest, "errors": batch.errors, "warnings": batch.warnings, "proposed_counts": batch.proposed_counts, "rows": batch.staged_data.get("rows", [])}


@api_view(["GET"])
@permission_classes([ImportPermission])
def assessment_import_template(request, term_id):
    try:
        term = Term.objects.select_related("academic_year").get(pk=int(term_id))
    except (Term.DoesNotExist, ValueError, TypeError):
        raise NotFound("Term not found.") from None
    from io import BytesIO
    from zipfile import ZIP_DEFLATED, ZipFile

    from academics.import_template import _sheet

    sheets = [(name, [headers]) for name, headers in SHEET_HEADERS.items()]
    output = BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>' + "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for i in range(1, len(sheets) + 1)) + '</Types>')
        archive.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        archive.writestr("xl/workbook.xml", '<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>' + "".join(f'<sheet name="{name}" sheetId="{i}" r:id="rId{i}"/>' for i, (name, _) in enumerate(sheets, 1)) + '</sheets></workbook>')
        archive.writestr("xl/_rels/workbook.xml.rels", '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + "".join(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in range(1, len(sheets) + 1)) + '</Relationships>')
        for index, (_, rows) in enumerate(sheets, 1):
            archive.writestr(f"xl/worksheets/sheet{index}.xml", _sheet(rows))
    response = HttpResponse(output.getvalue(), content_type=CONTENT_TYPE)
    response["Content-Disposition"] = f'attachment; filename="assess-matrix-assessment-term-{term.pk}-v2.10.xlsx"'
    response["Cache-Control"] = "private, no-store"
    return response


@api_view(["POST"])
@permission_classes([ImportPermission])
def preview_assessment_import(request):
    form = PreviewInput(data=request.data)
    form.is_valid(raise_exception=True)
    term_id = form.validated_data["term_id"]
    uploaded = form.validated_data["file"]
    if not uploaded.name.lower().endswith(".xlsx") or uploaded.name.lower().endswith(".xlsm"):
        raise ValidationError({"file": "Upload an XLSX workbook (.xlsx)."})
    raw = uploaded.read()
    source_hash = sha256(raw).hexdigest()
    try:
        term = Term.objects.get(pk=int(term_id))
    except (Term.DoesNotExist, ValueError, TypeError):
        raise NotFound("Term not found.") from None
    if term.state == "archived":
        raise Conflict("archived_term_read_only", "Archived terms cannot accept assessment imports.")
    sheets_raw, sheet_errors = _raw_sheets(raw, uploaded.name)
    errors, warnings, counts, rows, stage = _analyze(term, sheets_raw) if not sheet_errors else ([], [], {"plans_created": 0, "plans_updated": 0, "plans_unchanged": 0, "plan_categories_written": 0, "items_created": 0, "items_updated": 0, "items_unchanged": 0}, [], {"plans": [], "categories": [], "items": []})
    errors = sheet_errors + errors
    canonical = json.dumps({"term_id": str(term.pk), "base_revision": term.assessment_revision, "stage": stage, "errors": errors, "warnings": warnings}, sort_keys=True, separators=(",", ":"), default=str)
    preview_digest = sha256(canonical.encode()).hexdigest()
    payload = {"term_id": str(term.pk), "source_sha256": source_hash}
    with transaction.atomic():
        replay = replay_idempotency(request, request.path, payload)
        if isinstance(replay, Response):
            return replay
        key, digest = replay
        batch = AssessmentImportBatch.objects.create(term=term, actor=request.user, source_sha256=source_hash, preview_digest=preview_digest, base_revision=term.assessment_revision, expires_at=timezone.now() + timedelta(hours=1), errors=errors, warnings=warnings, proposed_counts=counts, staged_data={**stage, "rows": rows, "raw": sheets_raw})
        body = {"data": _batch_data(batch)}
        saved = record_idempotency(request, request.path, key, digest, body, 201)
        return saved or Response(body, status=201)


@api_view(["POST"])
@permission_classes([ImportPermission])
def confirm_assessment_import(request, batch_id):
    form = ConfirmInput(data=request.data)
    form.is_valid(raise_exception=True)
    values = form.validated_data
    with transaction.atomic():
        try:
            term_id = AssessmentImportBatch.objects.only("term_id").get(pk=int(batch_id)).term_id
            term = Term.objects.select_for_update().get(pk=term_id)
            batch = AssessmentImportBatch.objects.select_for_update().select_related("term").get(pk=int(batch_id))
        except (AssessmentImportBatch.DoesNotExist, Term.DoesNotExist, ValueError, TypeError):
            raise NotFound("Assessment import preview not found.") from None
        replay = replay_idempotency(request, request.path, {"batch_id": batch.pk, "body": values})
        if isinstance(replay, Response):
            return replay
        key, digest = replay
        if values["preview_digest"] != batch.preview_digest or values["base_revision"] != batch.base_revision:
            raise Conflict("preview_digest_mismatch", "The submitted digest or base revision does not match this preview.")
        if batch.state == "confirmed":
            body = {"data": {"id": str(batch.pk), "confirmed_at": batch.confirmed_at.isoformat(), "result_counts": batch.proposed_counts}}
            saved = record_idempotency(request, request.path, key, digest, body, 200)
            return saved or Response(body)
        if batch.state != "previewed" or batch.expires_at <= timezone.now():
            raise Conflict("import_preview_expired", "This assessment import preview has expired or is no longer confirmable.")
        if batch.errors:
            raise Conflict("import_validation_failed", "A preview with row errors cannot be confirmed.")
        if term.state == "archived" or term.assessment_revision != batch.base_revision:
            raise Conflict("stale_revision", "Term assessment setup changed after this preview. Preview the workbook again.")
        raw_stage = batch.staged_data.get("raw", {"plans": [], "categories": [], "items": []})
        category_ids = {row.get("assessment_category_id") for row in batch.staged_data.get("categories", []) + batch.staged_data.get("items", []) if row.get("assessment_category_id")}
        list(AssessmentCategory.objects.select_for_update().filter(pk__in=category_ids))
        errors, _, _, _, stage = _analyze(term, raw_stage)
        if errors:
            raise Conflict("stale_revision", "Assessment categories, mappings, plans, or items changed after preview. Preview the workbook again.")
        canonical = json.dumps({"term_id": str(term.pk), "base_revision": batch.base_revision, "stage": stage, "errors": errors, "warnings": batch.warnings}, sort_keys=True, separators=(",", ":"), default=str)
        if sha256(canonical.encode()).hexdigest() != batch.preview_digest:
            raise Conflict("stale_revision", "Assessment data changed after this preview. Preview the workbook again.")
        module_ids = {row["curriculum_module_id"] for row in stage["plans"] + stage["categories"] + stage["items"]}
        current_plans = {row.curriculum_module_id: row for row in AssessmentPlan.objects.select_for_update().filter(term=term, curriculum_module_id__in=module_ids)}
        changed_configuration = False
        for row in stage["plans"]:
            module_id = row["curriculum_module_id"]
            plan = current_plans.get(module_id)
            if not plan:
                plan = AssessmentPlan(term=term, curriculum_module_id=module_id, total_mark=Decimal(row["total_mark"]), scheduled_start_at=parse_datetime(row["scheduled_start_at"]) if row["scheduled_start_at"] else None, scheduled_end_at=parse_datetime(row["scheduled_end_at"]) if row["scheduled_end_at"] else None, created_by=request.user)
                plan.full_clean()
                plan.save()
                current_plans[module_id] = plan
                changed_configuration = True
            elif row["action"] == "update":
                plan.total_mark = Decimal(row["total_mark"])
                plan.scheduled_start_at = parse_datetime(row["scheduled_start_at"]) if row["scheduled_start_at"] else None
                plan.scheduled_end_at = parse_datetime(row["scheduled_end_at"]) if row["scheduled_end_at"] else None
                plan.revision += 1
                plan.full_clean()
                plan.save()
                changed_configuration = True
        categories_by_plan = defaultdict(list)
        category_removals = []
        for row in stage["categories"]:
            categories_by_plan[row["curriculum_module_id"]].append(row)
        for module_id, rows in categories_by_plan.items():
            plan = current_plans.get(module_id) or AssessmentPlan.objects.get(term=term, curriculum_module_id=module_id)
            current = {row.assessment_category_id: row for row in plan.categories.select_for_update().all()}
            desired_ids = {row["assessment_category_id"] for row in rows}
            current_state = {(row.assessment_category_id, row.allocated_marks, row.position) for row in current.values()}
            requested_state = {(row["assessment_category_id"], Decimal(row["allocated_marks"]), row["position"]) for row in rows}
            if current_state == requested_state:
                continue
            changed_configuration = True
            stage_plan_category_positions(current, [row["position"] for row in rows])
            for row in rows:
                category = AssessmentCategory.objects.select_for_update().get(pk=row["assessment_category_id"], is_active=True)
                allocation = current.get(category.pk)
                if allocation:
                    allocation.allocated_marks = Decimal(row["allocated_marks"])
                    allocation.position = row["position"]
                    allocation.save(update_fields=["allocated_marks", "position"])
                else:
                    PlanCategory.objects.create(assessment_plan=plan, assessment_category=category, allocated_marks=Decimal(row["allocated_marks"]), position=row["position"])
            for category_id, allocation in current.items():
                if category_id not in desired_ids:
                    category_removals.append(allocation)
            plan.revision += 1
            plan.save(update_fields=["revision", "updated_at"])

        for row in stage["items"]:
            plan = current_plans.get(row["curriculum_module_id"]) or AssessmentPlan.objects.get(term=term, curriculum_module_id=row["curriculum_module_id"])
            category = PlanCategory.objects.select_related("assessment_category").get(assessment_plan=plan, assessment_category_id=row["assessment_category_id"])
            item = AssessmentItem.objects.select_for_update().filter(module_offering_id=row["module_offering_id"], item_code=row["item_code"]).first()
            fields = {"assessment_plan": plan, "plan_category": category, "module_offering_id": row["module_offering_id"], "item_code": row["item_code"], "item_name": row["item_name"], "distributed_mark": Decimal(row["distributed_mark"]), "mode_code": row["mode_code"], "opens_at": parse_datetime(row["opens_at"]) if row["opens_at"] else None, "closes_at": parse_datetime(row["closes_at"]) if row["closes_at"] else None}
            if not item:
                item = AssessmentItem(**fields)
                changed_configuration = True
            elif row["action"] == "update":
                for name, value in fields.items():
                    setattr(item, name, value)
                item.revision += 1
                changed_configuration = True
            else:
                continue
            require_open(item.module_offering_id)
            item.full_clean()
            item.save()

        for allocation in category_removals:
            allocation.delete()

        if changed_configuration:
            term.assessment_revision += 1
            term.save(update_fields=["assessment_revision"])
        batch.state = "confirmed"
        batch.confirmed_at = timezone.now()
        batch.save(update_fields=["state", "confirmed_at"])
        audit(request, "assessment.import_confirmed", "assessment_import_batch", batch.pk, {"term_id": str(term.pk), "result_counts": batch.proposed_counts, "source_sha256": batch.source_sha256})
        body = {"data": {"id": str(batch.pk), "confirmed_at": batch.confirmed_at.isoformat(), "result_counts": batch.proposed_counts}}
        saved = record_idempotency(request, request.path, key, digest, body, 200)
        return saved or Response(body)
