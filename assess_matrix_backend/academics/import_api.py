"""Atomic v1.1 term setup workbook preview and confirmation."""

from datetime import timedelta
from io import BytesIO
import hashlib
import json
import re
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from accounts.models import IdempotencyRecord, LecturerProfile, RoleAssignment, StudentProfile, UserAccount
from academics.models import AcademicImportBatch, CurriculumModule, ModuleEnrollment, ModuleOffering, Program, ProgramSemester, TeachingAssignment, Term, TermCurriculumModule, TermPlacement, TermProgram, TermProgramSemester
from audit.models import AuditEvent
from results.evidence import require_open
from core.errors import Conflict


NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main", "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships", "p": "http://schemas.openxmlformats.org/package/2006/relationships"}
MAX_UPLOAD = 10 * 1024 * 1024
MAX_EXPANDED = 30 * 1024 * 1024
EXPECTED = {
    "Placements": ["student_email", "display_name", "program_code", "semester_number", "roll_number", "section_code"],
    "ModuleAssignments": ["program_code", "semester_number", "module_code", "module_name", "section_code", "lecturer_email", "lecturer_name"],
}


class PreviewInput(serializers.Serializer):
    term_id = serializers.CharField()
    file = serializers.FileField()


class ConfirmInput(serializers.Serializer):
    preview_digest = serializers.RegexField(r"^[a-f0-9]{64}$")
    base_revision = serializers.IntegerField(min_value=1)


class ImportPermission:
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        from accounts.permissions import PasswordChangeRequired
        if request.user.password_change_required:
            raise PasswordChangeRequired()
        return getattr(request.user, "active_role", None) in {"administrator", "student_affairs"}


def _col_number(ref):
    letters = re.match(r"[A-Z]+", ref or "")
    if not letters:
        return 0
    value = 0
    for char in letters.group(0):
        value = value * 26 + ord(char) - 64
    return value


def _read_xlsx(raw):
    if len(raw) > MAX_UPLOAD:
        raise ValidationError({"file": "Workbook exceeds the 10 MiB limit."})
    try:
        archive = ZipFile(BytesIO(raw))
        names = archive.namelist()
        if sum(info.file_size for info in archive.infolist()) > MAX_EXPANDED:
            raise ValidationError({"file": "Expanded workbook exceeds the safety limit."})
        if any(name.startswith("/") or ".." in name.split("/") for name in names):
            raise ValidationError({"file": "Workbook contains an invalid archive path."})
        if any("vbaProject" in name or "externalLinks/" in name for name in names):
            raise ValidationError({"file": "Macro-enabled and externally linked workbooks are not supported."})
        if "xl/workbook.xml" not in names or "xl/_rels/workbook.xml.rels" not in names:
            raise ValidationError({"file": "The uploaded file is not a supported XLSX workbook."})
        shared = []
        if "xl/sharedStrings.xml" in names:
            root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            for item in root.findall("m:si", NS):
                shared.append("".join(node.text or "" for node in item.findall(".//m:t", NS)))
        relroot = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        rels = {node.attrib["Id"]: node.attrib["Target"] for node in relroot}
        book = ET.fromstring(archive.read("xl/workbook.xml"))
        result = {}
        for sheet in book.findall("m:sheets/m:sheet", NS):
            name = sheet.attrib["name"]
            target = rels.get(sheet.attrib.get(f"{{{NS['r']}}}id"))
            if not target:
                continue
            path = target.lstrip("/") if target.startswith("/") else "xl/" + target
            if path not in names:
                raise ValidationError({"file": "Workbook sheet relationship is invalid."})
            root = ET.fromstring(archive.read(path))
            rows = []
            for row in root.findall(".//m:sheetData/m:row", NS):
                values = {}
                for cell in row.findall("m:c", NS):
                    if cell.find("m:f", NS) is not None:
                        raise ValidationError({"file": "Formula cells are not supported; paste values before upload."})
                    col = _col_number(cell.attrib.get("r"))
                    val = cell.find("m:v", NS)
                    inline = cell.find("m:is", NS)
                    text = "" if val is None else val.text or ""
                    if cell.attrib.get("t") == "s" and text:
                        text = shared[int(text)]
                    elif inline is not None:
                        text = "".join(node.text or "" for node in inline.findall(".//m:t", NS))
                    values[col] = text
                if values:
                    rows.append((int(row.attrib.get("r", len(rows) + 1)), values))
            result[name] = rows
        return result
    except BadZipFile as exc:
        raise ValidationError({"file": "The uploaded file is not a valid XLSX workbook."}) from exc
    except (KeyError, ValueError, ET.ParseError, IndexError) as exc:
        raise ValidationError({"file": "The uploaded workbook is malformed."}) from exc


def _table(rows):
    if not rows:
        return [], []
    headers = [str(rows[0][1].get(i, "")).strip() for i in range(1, max(rows[0][1], default=0) + 1)]
    records = []
    for row_number, cols in rows[1:]:
        records.append((row_number, {header: str(cols.get(i + 1, "")).strip() for i, header in enumerate(headers) if header}))
    return headers, records


def _normalize_email(raw):
    email = (raw or "").strip().casefold()
    try:
        validate_email(email)
    except DjangoValidationError:
        return None
    return email


def _issue(sheet, row, field, code, message):
    return {"sheet": sheet, "row": row, "field": field, "code": code, "message": message}


def _parse_instructions(rows):
    values = {}
    for _, cells in rows:
        label = str(cells.get(1, "")).strip()
        if label:
            values[label] = str(cells.get(2, "")).strip()
    return values


def empty_import_counts():
    return {"accounts_created": 0, "student_profiles_created": 0, "lecturer_profiles_created": 0, "term_programs_created": 0, "term_programs_existing": 0, "term_program_semesters_created": 0, "term_program_semesters_existing": 0, "term_curriculum_modules_created": 0, "term_curriculum_modules_existing": 0, "placements_created": 0, "placements_updated": 0, "offerings_created": 0, "enrollments_created": 0, "assignments_created": 0}


def _preview_data(term, sheets):
    errors, warnings = [], []
    if term.state == "archived":
        errors.append(_issue("Instructions", 1, "term_id", "archived_term", "Archived terms are read-only and cannot accept imports."))
    instructions = _parse_instructions(sheets.get("Instructions", []))
    if instructions.get("template_version") != "1.1":
        errors.append(_issue("Instructions", 1, "template_version", "unsupported_template_version", "Download the current v1.1 template and try again."))
    if instructions.get("term_id") and instructions["term_id"] != str(term.pk):
        errors.append(_issue("Instructions", 3, "term_id", "term_mismatch", "Workbook term_id does not match the requested term."))
    if instructions.get("academic_year_id") != str(term.academic_year_id):
        errors.append(_issue("Instructions", 2, "academic_year_id", "term_mismatch", "Workbook academic year does not match the requested term."))
    if instructions.get("term_number") != str(term.term_number):
        errors.append(_issue("Instructions", 4, "term_number", "term_mismatch", "Workbook term number does not match the requested term."))

    parsed = {}
    for sheet_name, required in EXPECTED.items():
        headers, rows = _table(sheets.get(sheet_name, []))
        if headers != required:
            errors.append(_issue(sheet_name, 1, None, "invalid_columns", "Columns must match the v1.1 template exactly."))
        parsed[sheet_name] = rows
    if not sheets.get("Instructions"):
        errors.append(_issue("Instructions", 1, None, "missing_sheet", "Instructions sheet is required."))
    for extra in set(sheets) - {"Instructions", *EXPECTED.keys()}:
        if any(any(v.strip() for v in row.values()) for _, row in _table(sheets[extra])[1]):
            errors.append(_issue(extra, 1, None, "unsupported_sheet", "Non-empty unsupported sheets are not accepted."))

    cache_accounts = {u.email: u for u in UserAccount.objects.filter(email__isnull=False)}
    pending_names = {}
    placements = []
    assignment_rows = []
    seen_students, seen_assignments = set(), set()
    identity_first_rows = {}
    program_cache = {p.code: p for p in Program.objects.filter(is_active=True)}
    semester_cache = {(s.program.code, s.semester_number): s for s in ProgramSemester.objects.filter(is_active=True, program__is_active=True).select_related("program")}
    mapping_cache = {(m.program_semester.program.code, m.program_semester.semester_number, m.module.code): m for m in CurriculumModule.objects.filter(is_active=True, program_semester__is_active=True, program_semester__program__is_active=True, module__is_active=True).select_related("module", "program_semester__program")}

    for row, values in parsed.get("Placements", []):
        email = _normalize_email(values.get("student_email"))
        name = values.get("display_name", "").strip()
        if not email:
            errors.append(_issue("Placements", row, "student_email", "invalid_email", "Enter a valid email address.")); continue
        if email in seen_students:
            errors.append(_issue("Placements", row, "student_email", "duplicate_student", "Email appears more than once in Placements.")); continue
        seen_students.add(email)
        identity_first_rows.setdefault(email, ("Placements", row))
        if email in pending_names and name and pending_names[email] != name:
            errors.append(_issue("Placements", row, "display_name", "conflicting_display_name", "Rows for the same email must use the same display name."))
        elif name:
            pending_names[email] = name
        program_code = values.get("program_code", "").strip().upper()
        try:
            semester_number = int(values.get("semester_number", ""))
        except ValueError:
            semester_number = 0
        program = program_cache.get(program_code)
        semester = semester_cache.get((program_code, semester_number))
        if not program or not semester:
            errors.append(_issue("Placements", row, "program_code", "inactive_or_unknown_program_semester", "Select an active configured program and semester.")); continue
        roll = values.get("roll_number", "").strip()
        if not roll:
            errors.append(_issue("Placements", row, "roll_number", "roll_number_required", "Roll number is required for each term placement."))
        section = values.get("section_code", "").strip().upper()
        placements.append({"row": row, "email": email, "display_name": name, "program_code": program_code, "semester_number": semester_number, "roll_number": roll, "section_code": section})

    for row, values in parsed.get("ModuleAssignments", []):
        if not any(values.get(field, "").strip() for field in ("section_code", "lecturer_email", "lecturer_name")):
            continue
        email = _normalize_email(values.get("lecturer_email"))
        name = values.get("lecturer_name", "").strip()
        if not email:
            errors.append(_issue("ModuleAssignments", row, "lecturer_email", "invalid_email", "Enter a valid lecturer email address.")); continue
        identity_first_rows.setdefault(email, ("ModuleAssignments", row))
        if email in pending_names and name and pending_names[email] != name:
            errors.append(_issue("ModuleAssignments", row, "lecturer_name", "conflicting_display_name", "Rows for the same email must use the same display name."))
        elif name:
            pending_names[email] = name
        program_code = values.get("program_code", "").strip().upper()
        try:
            semester_number = int(values.get("semester_number", ""))
        except ValueError:
            semester_number = 0
        module_code = values.get("module_code", "").strip().upper()
        mapping = mapping_cache.get((program_code, semester_number, module_code))
        if not mapping:
            errors.append(_issue("ModuleAssignments", row, "module_code", "inactive_or_unknown_mapping", "Select an active module explicitly mapped to this program and semester.")); continue
        if mapping.module.semester_number != semester_number:
            errors.append(_issue("ModuleAssignments", row, "semester_number", "module_semester_mismatch", "Assignment semester must match the module catalog semester.")); continue
        if values.get("module_name", "").strip() != mapping.module.name:
            errors.append(_issue("ModuleAssignments", row, "module_name", "module_name_mismatch", "Module name must match the active catalog mapping."))
        section = values.get("section_code", "").strip().upper()
        key = (program_code, semester_number, module_code, section, email)
        if key in seen_assignments:
            errors.append(_issue("ModuleAssignments", row, "lecturer_email", "duplicate_assignment", "This lecturer-to-offering assignment appears more than once.")); continue
        seen_assignments.add(key)
        assignment_rows.append({"row": row, "email": email, "display_name": name, "program_code": program_code, "semester_number": semester_number, "module_code": module_code, "section_code": section})

    groups = {}
    for item in assignment_rows:
        key = (item["program_code"], item["semester_number"], item["module_code"], item["section_code"])
        groups.setdefault(key, set()).add(item["email"])
    for key, emails in groups.items():
        if len(emails) > 1:
            for item in assignment_rows:
                if (item["program_code"], item["semester_number"], item["module_code"], item["section_code"]) == key:
                    warnings.append(_issue("ModuleAssignments", item["row"], "lecturer_email", "multiple_lecturers", f"This offering has {len(emails)} assigned lecturers; all assignments will be retained."))

    offered_keys = set()
    enrollment_keys = set()
    for row in placements:
        existing = cache_accounts.get(row["email"])
        if existing and row["display_name"] and row["display_name"] != existing.display_name:
            warnings.append(_issue("Placements", row["row"], "display_name", "profile_name_preserved", "Existing account display name will be preserved."))
    for row in assignment_rows:
        existing = cache_accounts.get(row["email"])
        if existing and row["display_name"] and row["display_name"] != existing.display_name:
            warnings.append(_issue("ModuleAssignments", row["row"], "lecturer_name", "profile_name_preserved", "Existing account display name will be preserved."))

    program_keys = {row["program_code"] for row in placements} | {row["program_code"] for row in assignment_rows}
    semester_keys = {(row["program_code"], row["semester_number"]) for row in placements} | {(row["program_code"], row["semester_number"]) for row in assignment_rows}
    mapping_keys = {(row["program_code"], row["semester_number"], row["module_code"]) for row in assignment_rows}
    existing_term_programs = {row.program.code: row for row in TermProgram.objects.filter(term=term).select_related("program")}
    existing_term_semesters = {
        (row.term_program.program.code, row.program_semester.semester_number): row
        for row in TermProgramSemester.objects.filter(term_program__term=term).select_related("term_program__program", "program_semester")
    }
    existing_term_modules = {
        (row.term_program_semester.term_program.program.code, row.term_program_semester.program_semester.semester_number, row.curriculum_module.module.code): row
        for row in TermCurriculumModule.objects.filter(term_program_semester__term_program__term=term).select_related("term_program_semester__term_program__program", "term_program_semester__program_semester", "curriculum_module__module")
    }
    for row in placements:
        program_link = existing_term_programs.get(row["program_code"])
        semester_link = existing_term_semesters.get((row["program_code"], row["semester_number"]))
        if program_link and not program_link.is_active:
            errors.append(_issue("Placements", row["row"], "program_code", "term_program_inactive", "This term program is archived; restore it in Academic setup before importing."))
        if semester_link and not semester_link.is_active:
            errors.append(_issue("Placements", row["row"], "semester_number", "term_program_semester_inactive", "This term program semester is archived; restore it in Academic setup before importing."))
    for row in assignment_rows:
        program_link = existing_term_programs.get(row["program_code"])
        semester_link = existing_term_semesters.get((row["program_code"], row["semester_number"]))
        module_link = existing_term_modules.get((row["program_code"], row["semester_number"], row["module_code"]))
        if program_link and not program_link.is_active:
            errors.append(_issue("ModuleAssignments", row["row"], "program_code", "term_program_inactive", "This term program is archived; restore it in Academic setup before importing."))
        if semester_link and not semester_link.is_active:
            errors.append(_issue("ModuleAssignments", row["row"], "semester_number", "term_program_semester_inactive", "This term program semester is archived; restore it in Academic setup before importing."))
        if module_link and not module_link.is_active:
            errors.append(_issue("ModuleAssignments", row["row"], "module_code", "term_curriculum_module_inactive", "This term curriculum module is archived; restore it in Academic setup before importing."))

    counts = empty_import_counts()
    counts["term_programs_created"] = sum(code not in existing_term_programs for code in program_keys)
    counts["term_programs_existing"] = sum(code in existing_term_programs for code in program_keys)
    counts["term_program_semesters_created"] = sum(key not in existing_term_semesters for key in semester_keys)
    counts["term_program_semesters_existing"] = sum(key in existing_term_semesters for key in semester_keys)
    counts["term_curriculum_modules_created"] = sum(key not in existing_term_modules for key in mapping_keys)
    counts["term_curriculum_modules_existing"] = sum(key in existing_term_modules for key in mapping_keys)
    identities = {}
    for row in placements:
        identities.setdefault(row["email"], set()).add("student")
    for row in assignment_rows:
        identities.setdefault(row["email"], set()).add("lecturer")
    for email, roles in identities.items():
        account = cache_accounts.get(email)
        if not account and not pending_names.get(email):
            sheet, row = identity_first_rows[email]
            field = "display_name" if sheet == "Placements" else "lecturer_name"
            errors.append(_issue(sheet, row, field, "display_name_required", "A display name is required for a new account."))
        if account and not account.is_active:
            errors.append(_issue("Accounts", 1, "email", "account_inactive", "An inactive account cannot be activated by a term import."))
        for role_name in roles:
            profile = None
            if account and role_name == "student": profile = getattr(account, "student_profile", None)
            if account and role_name == "lecturer": profile = getattr(account, "lecturer_profile", None)
            if profile and profile.profile_state != "active":
                errors.append(_issue("Accounts", 1, "email", "profile_inactive", "An inactive profile cannot be activated by a term import."))
            if account and RoleAssignment.objects.filter(user=account, role=role_name, active=False).exists():
                errors.append(_issue("Accounts", 1, "email", "role_inactive", "An inactive role cannot be activated by a term import."))
        if not account: counts["accounts_created"] += 1
        if "student" in roles and (not account or not StudentProfile.objects.filter(user=account).exists()): counts["student_profiles_created"] += 1
        if "lecturer" in roles and (not account or not LecturerProfile.objects.filter(user=account).exists()): counts["lecturer_profiles_created"] += 1
    for row in placements:
        account = cache_accounts.get(row["email"])
        profile = getattr(account, "student_profile", None) if account else None
        existing = TermPlacement.objects.filter(student=profile, term=term).first() if profile else None
        if existing:
            if (existing.program.code, existing.semester_number, existing.roll_number, existing.section_code) == (row["program_code"], row["semester_number"], row["roll_number"], row["section_code"]):
                continue
            counts["placements_updated"] += 1
        else:
            counts["placements_created"] += 1
        mappings = [
            mapping_cache[key]
            for key in mapping_keys
            if key[0] == row["program_code"] and key[1] == row["semester_number"] and key in mapping_cache
        ]
        for mapping in mappings:
            offer_key = (mapping.pk, row["section_code"])
            if not ModuleOffering.objects.filter(term=term, curriculum_module=mapping, section_code=row["section_code"]).exists() and offer_key not in offered_keys:
                counts["offerings_created"] += 1
                offered_keys.add(offer_key)
            offering = ModuleOffering.objects.filter(term=term, curriculum_module=mapping, section_code=row["section_code"]).first()
            enrollment_key = (row["email"], mapping.pk, row["section_code"])
            if enrollment_key not in enrollment_keys and (not offering or not existing or not ModuleEnrollment.objects.filter(module_offering=offering, term_placement=existing, membership_state="active").exists()):
                counts["enrollments_created"] += 1
                enrollment_keys.add(enrollment_key)
    for row in assignment_rows:
        mapping = mapping_cache[(row["program_code"], row["semester_number"], row["module_code"])]
        offering = ModuleOffering.objects.filter(term=term, curriculum_module=mapping, section_code=row["section_code"]).first()
        offer_key = (mapping.pk, row["section_code"])
        if not offering and offer_key not in offered_keys:
            counts["offerings_created"] += 1
            offered_keys.add(offer_key)
        lecturer_account = cache_accounts.get(row["email"])
        lecturer_profile = getattr(lecturer_account, "lecturer_profile", None) if lecturer_account else None
        if not offering or not lecturer_profile or not TeachingAssignment.objects.filter(module_offering=offering, lecturer=lecturer_profile, ended_at__isnull=True).exists():
            counts["assignments_created"] += 1

    staged = {"placements": placements, "assignments": assignment_rows, "identities": {email: sorted(roles) for email, roles in identities.items()}, "display_names": pending_names}
    return errors, warnings, counts, staged


def batch_data(batch):
    state = "expired" if batch.state == "previewed" and batch.expires_at <= timezone.now() else batch.state
    return {"id": str(batch.pk), "kind": batch.kind, "term_id": str(batch.term_id) if batch.term_id else None, "state": state, "expires_at": batch.expires_at.isoformat(), "base_revision": batch.base_revision, "preview_digest": batch.preview_digest, "errors": batch.errors, "warnings": batch.warnings, "proposed_counts": batch.proposed_counts}


def _idempotency(request, content_hash):
    key = request.headers.get("Idempotency-Key", "").strip()
    if not 16 <= len(key) <= 128:
        raise Conflict("idempotency_key_required", "A 16–128 character Idempotency-Key is required.")
    digest = hashlib.sha256(f"{request.path}:{content_hash}".encode()).hexdigest()
    old = IdempotencyRecord.objects.select_for_update().filter(actor=request.user, endpoint=request.path, key=key).first()
    if old:
        if old.request_hash != digest:
            raise Conflict("idempotency_conflict", "The Idempotency-Key was already used for a different request.")
        return old, key, digest
    return None, key, digest


@api_view(["POST"])
@permission_classes([ImportPermission])
def preview_academic_import(request):
    form = PreviewInput(data=request.data)
    form.is_valid(raise_exception=True)
    term_id = form.validated_data["term_id"]
    uploaded = form.validated_data["file"]
    if not uploaded.name.lower().endswith(".xlsx") or uploaded.name.lower().endswith(".xlsm"):
        raise ValidationError({"file": "Upload an XLSX workbook (.xlsx)."})
    raw = uploaded.read()
    source_hash = hashlib.sha256(raw).hexdigest()
    with transaction.atomic():
        previous, key, request_hash = _idempotency(request, f"{term_id}:{source_hash}")
        if previous:
            return Response(previous.response_body, status=previous.status_code)
        try:
            term = Term.objects.select_related("academic_year").get(pk=term_id)
        except (Term.DoesNotExist, ValueError, TypeError):
            raise NotFound("Term not found.")
        sheets = _read_xlsx(raw)
        errors, warnings, counts, staged = _preview_data(term, sheets)
        canonical = json.dumps({"term_id": str(term.pk), "base_revision": term.setup_revision, "staged": staged, "errors": errors, "warnings": warnings}, sort_keys=True, separators=(",", ":"))
        preview_digest = hashlib.sha256(canonical.encode()).hexdigest()
        batch = AcademicImportBatch.objects.create(term=term, actor=request.user, source_sha256=source_hash, preview_digest=preview_digest, base_revision=term.setup_revision, expires_at=timezone.now() + timedelta(hours=1), errors=errors, warnings=warnings, proposed_counts=counts, staged_data=staged)
        body = {"data": batch_data(batch)}
        IdempotencyRecord.objects.create(actor=request.user, endpoint=request.path, key=key, request_hash=request_hash, status_code=201, response_body=body)
        return Response(body, status=201)


@api_view(["GET"])
@permission_classes([ImportPermission])
def get_academic_import(request, batch_id):
    role = getattr(request.user, "active_role", None)
    rows = AcademicImportBatch.objects.select_related("actor", "term")
    if role != "administrator":
        rows = rows.filter(actor=request.user)
    try:
        batch = rows.get(pk=batch_id)
    except (AcademicImportBatch.DoesNotExist, ValueError, TypeError):
        raise NotFound("Import batch not found.")
    return Response({"data": batch_data(batch)})


@api_view(["GET"])
@permission_classes([ImportPermission])
def list_term_import_history(request, term_id):
    try:
        Term.objects.only("id").get(pk=term_id)
    except (Term.DoesNotExist, ValueError, TypeError):
        raise NotFound("Term not found.")
    rows = AcademicImportBatch.objects.filter(term_id=term_id).order_by("-created_at", "-id")
    page = request.query_params.get("page", "1")
    size = request.query_params.get("page_size", "20")
    try:
        page, size = int(page), min(int(size), 100)
        if page < 1 or size < 1: raise ValueError
    except ValueError:
        raise ValidationError({"page": "Page and page_size must be positive integers."})
    total = rows.count()
    values = [batch_data(batch) for batch in rows[(page - 1) * size:page * size]]
    def page_link(number):
        if number < 1 or (number - 1) * size >= total:
            return None
        return request.build_absolute_uri(request.path) + f"?page={number}&page_size={size}"
    return Response({"data": {"results": values, "page": {"number": page, "size": size, "total": total, "next": page_link(page + 1), "previous": page_link(page - 1)}}})


@api_view(["POST"])
@permission_classes([ImportPermission])
def confirm_academic_import(request, batch_id):
    form = ConfirmInput(data=request.data)
    form.is_valid(raise_exception=True)
    value = form.validated_data
    idempotency_key = request.headers.get("Idempotency-Key", "").strip()
    if not 16 <= len(idempotency_key) <= 128:
        raise Conflict("idempotency_key_required", "A 16–128 character Idempotency-Key is required.")
    with transaction.atomic():
        request_hash = hashlib.sha256(json.dumps({"batch_id": str(batch_id), "body": value, "if_match": request.headers.get("If-Match")}, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        replay = IdempotencyRecord.objects.select_for_update().filter(actor=request.user, endpoint=request.path, key=idempotency_key).first()
        if replay:
            if replay.request_hash != request_hash:
                raise Conflict("idempotency_conflict", "The Idempotency-Key was already used for a different request.")
            return Response(replay.response_body, status=replay.status_code)
        role = getattr(request.user, "active_role", None)
        rows = AcademicImportBatch.objects.select_for_update().select_related("term", "actor")
        if role != "administrator": rows = rows.filter(actor=request.user)
        try: batch = rows.get(pk=batch_id)
        except (AcademicImportBatch.DoesNotExist, ValueError, TypeError): raise NotFound("Import batch not found.")
        if value["preview_digest"] != batch.preview_digest:
            raise Conflict("preview_digest_mismatch", "The submitted digest does not match this preview.")
        if value["base_revision"] != batch.base_revision:
            raise Conflict("stale_revision", "The submitted revision does not match this preview.")
        if batch.state == "confirmed":
            return Response({"data": {"id": str(batch.pk), "state": "confirmed", "created_at": batch.confirmed_at.isoformat()}})
        if batch.state != "previewed" or batch.expires_at <= timezone.now():
            raise Conflict("import_preview_expired", "This import preview has expired or is no longer confirmable.")
        if batch.errors:
            raise Conflict("import_validation_failed", "A preview with row errors cannot be confirmed.")
        term = Term.objects.select_for_update().get(pk=batch.term_id)
        if term.state == "archived":
            raise Conflict("archived_term", "Archived terms are read-only and cannot accept imports.")
        raw_revision = request.headers.get("If-Match", "").strip().strip('"')
        if not raw_revision.isdigit() or int(raw_revision) != term.setup_revision or term.setup_revision != batch.base_revision:
            raise Conflict("stale_revision", "Term setup changed after this preview was created.")
        placements = batch.staged_data["placements"]
        assignments = batch.staged_data["assignments"]
        identities = batch.staged_data["identities"]
        names = batch.staged_data["display_names"]
        # Catalog changes do not always touch the term revision. Recheck every
        # staged mapping before any account or enrollment write.
        for row in placements:
            if not ProgramSemester.objects.filter(program__code=row["program_code"], program__is_active=True, semester_number=row["semester_number"], is_active=True).exists():
                raise Conflict("stale_revision", "A staged program or semester is no longer active; preview the workbook again.")
        for row in assignments:
            if not CurriculumModule.objects.filter(program_semester__program__code=row["program_code"], program_semester__program__is_active=True, program_semester__semester_number=row["semester_number"], program_semester__is_active=True, module__code=row["module_code"], module__is_active=True, is_active=True).exists():
                raise Conflict("stale_revision", "A staged curriculum mapping is no longer active; preview the workbook again.")
        program_codes = {row["program_code"] for row in placements} | {row["program_code"] for row in assignments}
        semester_keys = {(row["program_code"], row["semester_number"]) for row in placements} | {(row["program_code"], row["semester_number"]) for row in assignments}
        curriculum_keys = {(row["program_code"], row["semester_number"], row["module_code"]) for row in assignments}
        term_programs = {}
        for code in sorted(program_codes):
            program = Program.objects.get(code=code, is_active=True)
            term_program, _ = TermProgram.objects.get_or_create(term=term, program=program)
            if not term_program.is_active:
                raise Conflict("inactive_parent", "A staged term program is archived; restore it and preview the workbook again.")
            term_programs[code] = term_program
        term_semesters = {}
        for code, number in sorted(semester_keys):
            program_semester = ProgramSemester.objects.get(program__code=code, semester_number=number, is_active=True, program__is_active=True)
            term_semester, _ = TermProgramSemester.objects.get_or_create(term_program=term_programs[code], program_semester=program_semester)
            if not term_semester.is_active:
                raise Conflict("inactive_parent", "A staged term program semester is archived; restore it and preview the workbook again.")
            term_semesters[(code, number)] = term_semester
        term_modules = {}
        for key in sorted(curriculum_keys):
            code, number, module_code = key
            mapping = CurriculumModule.objects.get(program_semester=term_semesters[(code, number)].program_semester, module__code=module_code, is_active=True, module__is_active=True)
            term_module, _ = TermCurriculumModule.objects.get_or_create(term_program_semester=term_semesters[(code, number)], curriculum_module=mapping)
            if not term_module.is_active:
                raise Conflict("inactive_parent", "A staged term curriculum module is archived; restore it and preview the workbook again.")
            term_modules[key] = term_module
        accounts = {}
        for email, roles in identities.items():
            account = UserAccount.objects.select_for_update().filter(email=email).first()
            if account and not account.is_active:
                raise Conflict("stale_revision", "A staged account was deactivated; preview the workbook again.")
            if account:
                for role_name in roles:
                    profile = getattr(account, "student_profile", None) if role_name == "student" else getattr(account, "lecturer_profile", None)
                    if profile and profile.profile_state != "active":
                        raise Conflict("stale_revision", "A staged profile was deactivated; preview the workbook again.")
                    if RoleAssignment.objects.filter(user=account, role=role_name, active=False).exists():
                        raise Conflict("stale_revision", "A staged role was deactivated; preview the workbook again.")
            if not account:
                display_name = names[email]
                try:
                    with transaction.atomic():
                        account = UserAccount.objects.create_user(email, email, display_name=display_name, password_change_required=True)
                        RoleAssignment.objects.create(user=account, role=roles[0])
                        for role_name in roles[1:]: RoleAssignment.objects.create(user=account, role=role_name)
                except IntegrityError:
                    account = UserAccount.objects.select_for_update().filter(email=email).first()
                    if not account:
                        raise
            else:
                for role_name in roles:
                    RoleAssignment.objects.get_or_create(user=account, role=role_name, defaults={"active": True})
            if "student" in roles: StudentProfile.objects.get_or_create(user=account)
            if "lecturer" in roles: LecturerProfile.objects.get_or_create(user=account)
            accounts[email] = account

        counts = batch.proposed_counts
        for row in placements:
            student = StudentProfile.objects.get(user=accounts[row["email"]])
            program = Program.objects.get(code=row["program_code"], is_active=True)
            placement, created = TermPlacement.objects.get_or_create(student=student, term=batch.term, defaults={"program": program, "semester_number": row["semester_number"], "roll_number": row["roll_number"], "section_code": row["section_code"]})
            if not created and (placement.program_id, placement.semester_number, placement.roll_number, placement.section_code) != (program.pk, row["semester_number"], row["roll_number"], row["section_code"]):
                from academics.rosters import protect_evidence
                protect_evidence(placement)
                placement.program, placement.semester_number, placement.roll_number, placement.section_code = program, row["semester_number"], row["roll_number"], row["section_code"]
                placement.revision += 1
                placement.save(update_fields=["program", "semester_number", "roll_number", "section_code", "revision"])
                ModuleEnrollment.objects.filter(term_placement=placement, membership_state="active").update(membership_state="ended", ended_at=timezone.now())
            term_semester = term_semesters[(row["program_code"], row["semester_number"])]
            for term_module in TermCurriculumModule.objects.filter(term_program_semester=term_semester, is_active=True, curriculum_module__is_active=True, curriculum_module__module__is_active=True).select_related("curriculum_module"):
                mapping = term_module.curriculum_module
                offering, _ = ModuleOffering.objects.get_or_create(term=batch.term, curriculum_module=mapping, section_code=row["section_code"])
                require_open(offering.pk)
                ModuleEnrollment.objects.get_or_create(module_offering=offering, term_placement=placement, defaults={"membership_state": "active"})
                ModuleEnrollment.objects.filter(module_offering=offering, term_placement=placement).update(membership_state="active", ended_at=None)
        for row in assignments:
            key = (row["program_code"], row["semester_number"], row["module_code"])
            mapping = term_modules[key].curriculum_module
            offering, _ = ModuleOffering.objects.get_or_create(term=batch.term, curriculum_module=mapping, section_code=row["section_code"])
            lecturer = LecturerProfile.objects.get(user=accounts[row["email"]])
            active = TeachingAssignment.objects.filter(module_offering=offering, lecturer=lecturer, ended_at__isnull=True).first()
            if not active:
                TeachingAssignment.objects.create(module_offering=offering, lecturer=lecturer, responsibility_code="responsible")
        term.setup_revision += 1
        term.save(update_fields=["setup_revision", "updated_at"])
        batch.state = "confirmed"
        batch.confirmed_at = timezone.now()
        batch.save(update_fields=["state", "confirmed_at"])
        AuditEvent.objects.create(actor=request.user, action_code="academic_import_confirmed", target_type="academic_import_batch", target_id=str(batch.pk), metadata={"source_sha256": batch.source_sha256, "term_id": str(batch.term_id), "result_counts": counts})
        body = {"data": {"id": str(batch.pk), "state": "confirmed", "created_at": batch.confirmed_at.isoformat()}}
        IdempotencyRecord.objects.create(actor=request.user, endpoint=request.path, key=idempotency_key, request_hash=request_hash, status_code=200, response_body=body)
        return Response(body)
