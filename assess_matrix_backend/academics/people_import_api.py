"""Administrator-only, preview-first student and lecturer workbook imports."""

import hashlib
import json
import re
from datetime import timedelta
from io import BytesIO

from django.db import IntegrityError, transaction
from django.utils import timezone
from python_calamine import CalamineWorkbook
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import BasePermission
from rest_framework.response import Response

from academics.import_api import _issue, _normalize_email
from academics.models import PeopleImportBatch, Term, TermPlacement, TermProgram, TermProgramSemester
from accounts.models import IdempotencyRecord, LecturerProfile, RoleAssignment, StudentProfile, UserAccount
from audit.models import AuditEvent
from core.errors import Conflict

MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_STUDENT_BYTES = 50 * 1024 * 1024
NAME_SPLIT_RE = re.compile(r"[၊,;\n\r]+")
CLASS_NUMBER_RE = re.compile(r"\b(10|[1-9])\s*(CST|CT|CS)\b", re.IGNORECASE)
SECTION_RE = re.compile(r"\bsection\s*\(?\s*([A-Z])\s*\)?", re.IGNORECASE)
PAREN_SECTION_RE = re.compile(r"\(\s*([A-Z])\s*\)", re.IGNORECASE)
ORDINALS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10}
MODULE_CODE_RE = re.compile(r"(?=.*[A-Z])(?=.*\d)[A-Z0-9][A-Z0-9 -]{1,30}$", re.IGNORECASE)


class PeopleImportPermission(BasePermission):
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        from accounts.permissions import PasswordChangeRequired
        if request.user.password_change_required:
            raise PasswordChangeRequired()
        return getattr(request.user, "active_role", None) == "administrator"


def _text(value):
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return " ".join(str(value).strip().split())


def _workbook(raw, filename):
    try:
        book = CalamineWorkbook.from_filelike(BytesIO(raw))
        return {name: book.get_sheet_by_name(name).to_python(skip_empty_area=False) for name in book.sheet_names}
    except Exception as exc:
        raise ValidationError({"files": f"{filename} is not a readable Excel workbook."}) from exc


def _row_cell(rows, row_index, column_index):
    if row_index >= len(rows) or column_index >= len(rows[row_index]):
        return ""
    return _text(rows[row_index][column_index])


def _header_row(rows, row_number):
    index = row_number - 1
    if index >= len(rows):
        return []
    values = [_text(value).casefold() for value in rows[index]]
    while values and not values[-1]:
        values.pop()
    return values


def _class_info(text):
    value = _text(text)
    code = None
    number = None
    match = CLASS_NUMBER_RE.search(value)
    if match:
        number = int(match.group(1))
        raw_code = match.group(2).upper()
        code = raw_code
    if number is None:
        match = re.search(r"\b(" + "|".join(ORDINALS) + r")\s+year\b", value, re.IGNORECASE)
        if match:
            number = ORDINALS[match.group(1).casefold()]
    if code is None:
        match = re.search(r"\((CS|CT|CST)\)", value, re.IGNORECASE)
        if match:
            code = match.group(1).upper()
    section = None
    match = SECTION_RE.search(value)
    if match:
        section = match.group(1).upper()
    else:
        for found in PAREN_SECTION_RE.findall(value):
            if found.upper() not in {"CS", "CT"}:
                section = found.upper()
                break
    return {"program_code": code, "semester_number": number, "section_code": section}


def _student_class(sheet_name, heading):
    from_sheet = _class_info(sheet_name)
    from_heading = _class_info(heading)
    errors = []
    for field in ("program_code", "semester_number", "section_code"):
        left, right = from_sheet[field], from_heading[field]
        if left and right and left != right:
            errors.append(field)
    result = {field: from_heading[field] or from_sheet[field] for field in ("program_code", "semester_number", "section_code")}
    return result, errors


def _numeric_suffix(value):
    text = _text(value)
    if not text:
        return ""
    # Text seat numbers may be zero-padded. Never round or coerce them via float.
    if re.fullmatch(r"[0-9]+[.]0+", text):
        return text.split(".", 1)[0]
    return text


def _parse_student_emails(named_sheets, errors):
    mapping: dict[tuple, str] = {}
    found = False
    for _, sheet_name, rows in named_sheets:
        if sheet_name.casefold() != "studentemails":
            continue
        if found:
            errors.append(_issue(sheet_name, 1, None, "duplicate_email_sheet", "Include StudentEmails at most once across the uploaded files."))
            continue
        found = True
        headers = _header_row(rows, 1)
        expected = ["program_code", "semester_number", "section_code", "roll_number", "email"]
        if headers != expected:
            errors.append(_issue(sheet_name, 1, None, "invalid_columns", "Columns must be program_code, semester_number, section_code, roll_number, email in this order."))
            continue
        for index, values in enumerate(rows[1:], start=2):
            cells = [_text(values[i]) if i < len(values) else "" for i in range(5)]
            if not any(cells):
                continue
            program, semester, section, roll_number, raw_email = cells
            email = _normalize_email(raw_email)
            try:
                semester_number = int(semester)
            except ValueError:
                semester_number = 0
            key = (program.upper(), semester_number, section.upper(), roll_number.casefold())
            if not email:
                errors.append(_issue(sheet_name, index, "email", "invalid_email", "Enter a valid email address."))
                continue
            if not program or semester_number < 1 or not roll_number:
                errors.append(_issue(sheet_name, index, None, "invalid_placement_key", "Program, semester, and roll number are required."))
                continue
            if key in mapping and mapping[key] != email:
                errors.append(_issue(sheet_name, index, "email", "conflicting_email_mapping", "This placement has more than one email mapping."))
                continue
            mapping[key] = email
    return mapping, found


def _parse_lecturer_emails(named_sheets, errors):
    mapping: dict[str, str] = {}
    found = False
    for _, sheet_name, rows in named_sheets:
        if sheet_name.casefold() != "lectureremails":
            continue
        if found:
            errors.append(_issue(sheet_name, 1, None, "duplicate_email_sheet", "Include LecturerEmails at most once in the workbook."))
            continue
        found = True
        if _header_row(rows, 1) != ["lecturer_name", "email"]:
            errors.append(_issue(sheet_name, 1, None, "invalid_columns", "Columns must be lecturer_name, email in this order."))
            continue
        for index, values in enumerate(rows[1:], start=2):
            name = _text(values[0]) if len(values) else ""
            raw_email = _text(values[1]) if len(values) > 1 else ""
            if not name and not raw_email:
                continue
            email = _normalize_email(raw_email)
            normalized_name = " ".join(name.split()).casefold()
            if not name or not email:
                errors.append(_issue(sheet_name, index, "email", "invalid_email_mapping", "Enter both a lecturer name and valid email."))
                continue
            if normalized_name in mapping and mapping[normalized_name] != email:
                errors.append(_issue(sheet_name, index, "email", "conflicting_email_mapping", "This lecturer name has more than one email mapping."))
                continue
            mapping[normalized_name] = email
    return mapping, found


def _profile_snapshot(email, kind, term=None, lock=False):
    accounts = UserAccount.objects.select_for_update() if lock else UserAccount.objects
    account = accounts.filter(email=email).first()
    if account is None:
        return {"account_id": None, "account_active": None, "role_active": False, "profile_id": None, "placement": None}
    role = "student" if kind == "student_roll_call" else "lecturer"
    assignment = RoleAssignment.objects.filter(user=account, role=role).first()
    role_active = bool(assignment and assignment.active)
    profile = StudentProfile.objects.filter(user=account).first() if role == "student" else LecturerProfile.objects.filter(user=account).first()
    placement = None
    if role == "student" and profile and term:
        placements = TermPlacement.objects.select_related("program")
        if lock:
            placements = placements.select_for_update()
        existing = placements.filter(student=profile, term=term).first()
        if existing:
            placement = {"id": str(existing.pk), "revision": existing.revision, "program_code": existing.program.code,
                         "semester_number": existing.semester_number, "section_code": existing.section_code,
                         "roll_number": existing.roll_number, "state": existing.state}
    return {"account_id": str(account.pk), "account_active": account.is_active, "role_active": role_active,
            "profile_id": str(profile.pk) if profile else None, "placement": placement,
            "inactive_identity": bool((assignment and not role_active) or (profile and profile.profile_state != "active"))}


def _profile_action(snapshot):
    if snapshot["account_id"] is None:
        return "create"
    if not snapshot["role_active"] or snapshot["profile_id"] is None:
        return "add_role_profile"
    return "reuse"


def _placeholder_email(kind, used):
    prefix = "student" if kind == "student_roll_call" else "lecturer"
    number = 1
    while f"{prefix}{number}@gmail.com" in used:
        number += 1
    email = f"{prefix}{number}@gmail.com"
    used.add(email)
    return email


def _requires_email_mapping(kind):
    role = "student" if kind == "student_roll_call" else "lecturer"
    profile_model = StudentProfile if role == "student" else LecturerProfile
    return (PeopleImportBatch.objects.filter(kind=kind, state="confirmed").exists()
            or profile_model.objects.exists()
            or RoleAssignment.objects.filter(role=role).exists())


def _reserved_emails(kind):
    used = set(UserAccount.objects.values_list("email", flat=True))
    for item in PeopleImportBatch.objects.filter(kind=kind, state="previewed", expires_at__gt=timezone.now()).only("staged_data"):
        used.update(row.get("email", "") for row in item.staged_data if row.get("email"))
    return used


def _term_links(term):
    programs = set(TermProgram.objects.filter(term=term, is_active=True, program__is_active=True).values_list("program__code", flat=True))
    semesters = set(TermProgramSemester.objects.filter(term_program__term=term, term_program__is_active=True,
        term_program__program__is_active=True, is_active=True, program_semester__is_active=True)
        .values_list("term_program__program__code", "program_semester__semester_number"))
    return programs, semesters


def _student_rows(files, term, errors, warnings):
    named_sheets: list[tuple] = []
    for uploaded in files:
        raw = uploaded.read()
        book = _workbook(raw, uploaded.name)
        named_sheets.extend((uploaded.name, name, rows) for name, rows in book.items())
    mapping, mapping_sheet = _parse_student_emails(named_sheets, errors)
    occurrences = []
    seen: dict[tuple, dict] = {}
    for filename, sheet_name, rows in named_sheets:
        if sheet_name.casefold() == "studentemails":
            continue
        heading = _row_cell(rows, 4, 0)
        cohort, disagreement = _student_class(sheet_name, heading)
        if disagreement:
            errors.append(_issue(sheet_name, 5, None, "class_title_mismatch", "Class program, semester, or section disagrees between the sheet title and A5 heading."))
            continue
        program = cohort["program_code"]
        semester = cohort["semester_number"]
        section = cohort["section_code"] or ""
        if program not in {"CS", "CT"} or not semester:
            errors.append(_issue(sheet_name, 5, None, "unrecognized_class", "A5 or the sheet title must identify a supported program and semester."))
            continue
        if len(rows) < 6 or not all(_row_cell(rows, 5, column) for column in (1, 2, 3)):
            errors.append(_issue(sheet_name, 6, None, "invalid_roll_call_headers", "The roll-call heading row 6 must contain columns B, C, and D."))
            continue
        for index in range(7, len(rows)):
            prefix, suffix, name = (_row_cell(rows, index, column) for column in (1, 2, 3))
            if not prefix and not suffix and not name:
                continue
            source_row = index + 1
            roll_number = f"{prefix}{_numeric_suffix(suffix)}".strip()
            if not prefix or not _numeric_suffix(suffix).isdigit() or not name:
                errors.append(_issue(sheet_name, source_row, None, "incomplete_roll_call_row", "Roll prefix, seat number, and student name are required."))
                continue
            if len(roll_number) > 64 or len(name) > 200:
                errors.append(_issue(sheet_name, source_row, None, "roll_call_value_too_long", "Roll number or student name exceeds the supported length."))
                continue
            key = (term.pk, program, semester, section, roll_number.casefold())
            item = {"source_file": uploaded_name(filename), "sheet": sheet_name, "source_row": source_row,
                    "display_name": name, "program_code": program, "semester_number": semester,
                    "section_code": section, "roll_number": roll_number}
            if key in seen:
                previous = seen[key]
                if previous["display_name"].casefold() != name.casefold():
                    errors.append(_issue(sheet_name, source_row, "display_name", "conflicting_duplicate_placement", "This term placement appears with a different student name in another source row."))
                else:
                    warnings.append(_issue(sheet_name, source_row, None, "duplicate_source_row", "An identical placement appeared more than once and was deduplicated."))
                continue
            seen[key] = item
            occurrences.append(item)
    programs, semesters = _term_links(term)
    for item in occurrences:
        if item["program_code"] not in programs:
            errors.append(_issue(item["sheet"], item["source_row"], "program_code", "inactive_term_program", "The selected term needs an active link to this program."))
        elif (item["program_code"], item["semester_number"]) not in semesters:
            errors.append(_issue(item["sheet"], item["source_row"], "semester_number", "inactive_term_semester", "The selected term needs an active link to this program semester."))

    if mapping_sheet:
        used_mapping_keys = set()
        for item in occurrences:
            mapping_key = (item["program_code"], item["semester_number"], item["section_code"].upper(), item["roll_number"].casefold())
            if mapping_key in mapping:
                item["email"] = mapping[mapping_key]
                used_mapping_keys.add(mapping_key)
            else:
                item["email"] = ""
                errors.append(_issue(item["sheet"], item["source_row"], "email", "missing_email_mapping", "Add this exact placement to StudentEmails."))
        for _mapping_key in mapping.keys() - used_mapping_keys:
            errors.append(_issue("StudentEmails", 1, "roll_number", "unmatched_email_mapping", "This email mapping does not match a parsed roll-call row."))
    else:
        has_prior_import = _requires_email_mapping("student_roll_call")
        if has_prior_import:
            for item in occurrences:
                item["email"] = ""
                errors.append(_issue(item["sheet"], item["source_row"], "email", "missing_email_mapping", "Later student imports must include a complete StudentEmails sheet."))
        else:
            used = _reserved_emails("student_roll_call")
            for item in occurrences:
                item["email"] = _placeholder_email("student_roll_call", used)

    by_email: dict[str, tuple] = {}
    for item in occurrences:
        email = item.get("email", "")
        if not email:
            continue
        if email in by_email and by_email[email] != (item["program_code"], item["semester_number"], item["section_code"], item["roll_number"].casefold()):
            errors.append(_issue(item["sheet"], item["source_row"], "email", "email_used_for_multiple_placements", "Each email can identify only one placement in a term."))
        by_email[email] = (item["program_code"], item["semester_number"], item["section_code"], item["roll_number"].casefold())
    for item in occurrences:
        if not item.get("email"):
            item["profile_action"] = "create"
            item["placement_action"] = "create"
            item["_snapshot"] = {"account_id": None, "account_active": None, "role_active": False, "profile_id": None, "placement": None}
            item["_term_program"] = item["program_code"] in programs
            item["_term_semester"] = (item["program_code"], item["semester_number"]) in semesters
            continue
        snapshot = _profile_snapshot(item["email"], "student_roll_call", term)
        if snapshot.get("inactive_identity"):
            errors.append(_issue(item["sheet"], item["source_row"], "email", "inactive_identity", "Review the inactive role or profile before importing."))
        if snapshot["account_active"] is False:
            errors.append(_issue(item["sheet"], item["source_row"], "email", "inactive_account", "This email belongs to an inactive account. Resolve the account status before importing."))
        placement = snapshot["placement"]
        desired = {"program_code": item["program_code"], "semester_number": item["semester_number"], "section_code": item["section_code"], "roll_number": item["roll_number"], "state": "active"}
        item["profile_action"] = _profile_action(snapshot)
        item["placement_action"] = "create" if placement is None else "unchanged" if all(placement[field] == value for field, value in desired.items()) else "update"
        item["_snapshot"] = snapshot
        item["_term_program"] = item["program_code"] in programs
        item["_term_semester"] = (item["program_code"], item["semester_number"]) in semesters
    deduplicated = sum(1 for warning in warnings if warning["code"] == "duplicate_source_row")
    return occurrences, deduplicated


def uploaded_name(value):
    return value.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]


def _lecturer_rows(uploaded, errors, warnings):
    raw = uploaded.read()
    book = _workbook(raw, uploaded.name)
    named_sheets = [(uploaded.name, name, rows) for name, rows in book.items()]
    mapping, mapping_sheet = _parse_lecturer_emails(named_sheets, errors)
    unique = {}
    duplicate_count = 0
    for filename, sheet_name, rows in named_sheets:
        if sheet_name.casefold() == "lectureremails":
            continue
        for index, values in enumerate(rows):
            code = _text(values[0]) if len(values) > 0 else ""
            module_name = _text(values[1]) if len(values) > 1 else ""
            raw_names = _text(values[5]) if len(values) > 5 else ""
            if not code or not module_name or not raw_names or not MODULE_CODE_RE.fullmatch(code):
                continue
            for lecturer_name in NAME_SPLIT_RE.split(raw_names):
                lecturer_name = _text(lecturer_name)
                normalized = lecturer_name.casefold()
                if not lecturer_name:
                    continue
                if normalized in unique:
                    duplicate_count += 1
                    continue
                unique[normalized] = {"source_file": uploaded_name(filename), "sheet": sheet_name,
                                      "source_row": index + 1, "lecturer_name": lecturer_name}
    if not unique:
        errors.append(_issue(uploaded.name, 1, None, "no_lecturers_found", "No timetable summary rows with module code, module name, and lecturer names were found in columns A, B, and F."))
    if duplicate_count:
        warnings.append(_issue(uploaded.name, 1, None, "duplicate_lecturer_names", f"{duplicate_count} repeated lecturer name occurrence(s) were deduplicated."))
    prior = _requires_email_mapping("lecturer_timetable")
    used = _reserved_emails("lecturer_timetable")
    staged = []
    mapped_names = set()
    for normalized, item in unique.items():
        email = mapping.get(normalized, "") if mapping_sheet else ""
        if mapping_sheet:
            if email:
                mapped_names.add(normalized)
            else:
                errors.append(_issue(item["sheet"], item["source_row"], "email", "missing_email_mapping", "Add this lecturer name to LecturerEmails."))
        elif prior:
            errors.append(_issue(item["sheet"], item["source_row"], "email", "missing_email_mapping", "Later lecturer imports must include a complete LecturerEmails sheet."))
        else:
            email = _placeholder_email("lecturer_timetable", used)
        snapshot = _profile_snapshot(email, "lecturer_timetable") if email else {"account_id": None, "account_active": None, "role_active": False, "profile_id": None, "placement": None}
        if snapshot.get("inactive_identity"):
            errors.append(_issue(item["sheet"], item["source_row"], "email", "inactive_identity", "Review the inactive role or profile before importing."))
        if snapshot["account_active"] is False:
            errors.append(_issue(item["sheet"], item["source_row"], "email", "inactive_account", "This email belongs to an inactive account. Resolve the account status before importing."))
        staged.append({**item, "email": email, "profile_action": _profile_action(snapshot), "_snapshot": snapshot})
    for normalized in mapping.keys() - mapped_names:
        if normalized not in unique:
            errors.append(_issue("LecturerEmails", 1, "lecturer_name", "unmatched_email_mapping", "This email mapping does not match a lecturer name in the timetable."))
    return staged, duplicate_count


def _counts(rows, kind, deduplicated):
    counts = {"accounts_created": 0, "student_profiles_created": 0, "lecturer_profiles_created": 0,
              "student_roles_added": 0, "lecturer_roles_added": 0, "placements_created": 0,
              "placements_updated": 0, "placements_unchanged": 0, "source_rows_deduplicated": deduplicated}
    role = "student" if kind == "student_roll_call" else "lecturer"
    for row in rows:
        if not row.get("email"):
            continue
        snapshot = row.get("_snapshot", {})
        if snapshot.get("account_id") is None:
            counts["accounts_created"] += 1
        if row.get("profile_action") != "reuse":
            counts[f"{role}_profiles_created"] += int(snapshot.get("profile_id") is None)
            counts[f"{role}_roles_added"] += int(not snapshot.get("role_active"))
        if kind == "student_roll_call":
            action_key = {"create": "placements_created", "update": "placements_updated", "unchanged": "placements_unchanged"}.get(row.get("placement_action"))
            if action_key:
                counts[action_key] += 1
    return counts


def _public_row(row, kind):
    keys = ["source_file", "sheet", "source_row", "display_name", "email", "profile_action", "placement_action", "program_code", "semester_number", "section_code", "roll_number"] if kind == "student_roll_call" else ["source_file", "sheet", "source_row", "lecturer_name", "email", "profile_action"]
    return {key: (None if key == "email" and not row.get(key) else row.get(key)) if row.get(key) is not None else (None if key == "email" else "" if key == "section_code" else None) for key in keys}


def _data(batch):
    return {"id": str(batch.pk), "kind": batch.kind, "term_id": str(batch.term_id) if batch.term_id else None,
            "state": batch.state, "expires_at": batch.expires_at.isoformat(), "preview_digest": batch.preview_digest,
            "errors": batch.errors, "warnings": batch.warnings, "proposed_counts": batch.proposed_counts,
            "rows": [_public_row(row, batch.kind) for row in batch.staged_data]}


def _idempotency_key(request, endpoint, request_hash):
    key = request.headers.get("Idempotency-Key", "").strip()
    if not 16 <= len(key) <= 128:
        raise Conflict("idempotency_key_required", "A 16–128 character Idempotency-Key is required.")
    prior = IdempotencyRecord.objects.select_for_update().filter(actor=request.user, endpoint=endpoint, key=key).first()
    if prior:
        if prior.request_hash != request_hash:
            raise Conflict("idempotency_conflict", "The Idempotency-Key was already used for a different request.")
        return Response(prior.response_body, status=prior.status_code)
    return key


def _save_key(request, endpoint, key, request_hash, body, status):
    IdempotencyRecord.objects.create(actor=request.user, endpoint=endpoint, key=key, request_hash=request_hash,
        status_code=status, response_body=body)


def _expire(batch):
    if batch.state == "previewed" and batch.expires_at <= timezone.now():
        batch.state = "expired"
        batch.save(update_fields=["state"])


@api_view(["GET", "POST"])
@parser_classes([MultiPartParser, FormParser])
@permission_classes([PeopleImportPermission])
def people_import_collection(request):
    if request.method == "GET":
        items = PeopleImportBatch.objects.select_related("term").order_by("-created_at")
        kind = request.query_params.get("kind")
        if kind:
            if kind not in {"student_roll_call", "lecturer_timetable"}:
                raise ValidationError({"kind": "Use student_roll_call or lecturer_timetable."})
            items = items.filter(kind=kind)
        try:
            page = max(1, int(request.query_params.get("page", "1")))
            size = min(100, max(1, int(request.query_params.get("page_size", "20"))))
        except ValueError as exc:
            raise ValidationError({"page": "Page and page_size must be integers."}) from exc
        total = items.count()
        def page_link(target_page):
            query = request.query_params.copy()
            query["page"] = str(target_page)
            query["page_size"] = str(size)
            return request.build_absolute_uri(f"{request.path}?{query.urlencode()}")

        return Response({"data": {"results": [_data(row) for row in items[(page - 1) * size:page * size]],
            "page": {"number": page, "size": size, "total": total,
                     "next": page_link(page + 1) if page * size < total else None,
                     "previous": page_link(page - 1) if page > 1 else None}}})

    kind = request.data.get("kind")
    if kind not in {"student_roll_call", "lecturer_timetable"}:
        raise ValidationError({"kind": "Use student_roll_call or lecturer_timetable."})
    files = request.FILES.getlist("files")
    if not files:
        raise ValidationError({"files": "Upload at least one workbook using the repeated files field."})
    if kind == "student_roll_call":
        if len(files) > 20 or any(not file.name.lower().endswith(".xlsx") for file in files):
            raise ValidationError({"files": "Upload 1–20 .xlsx roll-call workbooks."})
        if any(file.size > MAX_FILE_BYTES for file in files) or sum(file.size for file in files) > MAX_STUDENT_BYTES:
            raise ValidationError({"files": "Each file must be at most 10 MiB and all student files at most 50 MiB total."})
        term_id = request.data.get("term_id")
        if not term_id:
            raise ValidationError({"term_id": "This field is required for student roll-call imports."})
        try:
            term = Term.objects.get(pk=term_id)
        except (Term.DoesNotExist, ValueError, TypeError) as exc:
            raise NotFound("The selected term does not exist.") from exc
        if term.state == "archived":
            raise ValidationError({"term_id": "Archived terms are read-only."})
    else:
        if len(files) != 1 or not files[0].name.lower().endswith(".xls"):
            raise ValidationError({"files": "Upload exactly one .xls timetable workbook."})
        if files[0].size > MAX_FILE_BYTES:
            raise ValidationError({"files": "The timetable workbook must be at most 10 MiB."})
        if request.data.get("term_id"):
            raise ValidationError({"term_id": "Do not provide term_id for lecturer timetable imports."})
        term = None

    buffers = []
    for file in files:
        raw = file.read()
        file.seek(0)
        buffers.append((file.name, raw))
    source_hash = hashlib.sha256(json.dumps({"kind": kind, "term_id": str(term.pk) if term else None,
        "files": [(name, hashlib.sha256(raw).hexdigest()) for name, raw in buffers]}, separators=(",", ":")).encode()).hexdigest()
    request_hash = source_hash
    errors: list[dict] = []
    warnings: list[dict] = []
    try:
        with transaction.atomic():
            key = _idempotency_key(request, "people_import_preview", request_hash)
            if isinstance(key, Response):
                return key
            if kind == "student_roll_call":
                rows, deduplicated = _student_rows(files, term, errors, warnings)
            else:
                rows, deduplicated = _lecturer_rows(files[0], errors, warnings)
            counts = _counts(rows, kind, deduplicated)
            digest_data = {"source_sha256": source_hash, "rows": rows, "errors": errors, "warnings": warnings}
            digest = hashlib.sha256(json.dumps(digest_data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            batch = PeopleImportBatch.objects.create(kind=kind, term=term, actor=request.user, source_sha256=source_hash,
                preview_digest=digest, expires_at=timezone.now() + timedelta(hours=1), errors=errors,
                warnings=warnings, proposed_counts=counts, staged_data=rows)
            body = {"data": _data(batch)}
            _save_key(request, "people_import_preview", key, request_hash, body, 201)
            return Response(body, status=201)
    except IntegrityError as exc:
        raise Conflict("people_import_stale", "Accounts or reserved placeholder emails changed; upload a new preview.") from exc


def _get_batch(batch_id, *, lock=False):
    try:
        batches = PeopleImportBatch.objects
        batch = (batches.select_for_update() if lock else batches.select_related("term")).get(pk=batch_id)
        if lock and batch.term_id:
            batch.term = Term.objects.select_for_update().get(pk=batch.term_id)
    except (PeopleImportBatch.DoesNotExist, ValueError, TypeError) as exc:
        raise NotFound("People import preview not found.") from exc
    _expire(batch)
    return batch


@api_view(["GET"])
@permission_classes([PeopleImportPermission])
def get_people_import(request, batch_id):
    return Response({"data": _data(_get_batch(batch_id))})


def _snapshot_matches(row, kind, term):
    current = _profile_snapshot(row["email"], kind, term, lock=True)
    return current == row.get("_snapshot", {})


def _term_link_is_active(term, row):
    if not row.get("_term_program") or not row.get("_term_semester"):
        return False
    return TermProgramSemester.objects.filter(term_program__term=term, term_program__program__code=row["program_code"],
        term_program__is_active=True, term_program__program__is_active=True, is_active=True,
        program_semester__semester_number=row["semester_number"], program_semester__is_active=True).exists()


def _apply_row(row, kind, term, counts):
    email = row["email"]
    role = "student" if kind == "student_roll_call" else "lecturer"
    account = UserAccount.objects.select_for_update().filter(email=email).first()
    if account is None:
        account = UserAccount.objects.create_user(email, email, display_name=row.get("display_name") or row["lecturer_name"], password_change_required=True)
        counts["accounts_created"] += 1
    role_assignment, role_created = RoleAssignment.objects.get_or_create(user=account, role=role, defaults={"active": True})
    if not role_created and not role_assignment.active:
        raise Conflict("people_import_stale", "An inactive role requires explicit review.")
    if role_created or not row["_snapshot"].get("role_active"):
        counts[f"{role}_roles_added"] += 1
    profile_model = StudentProfile if role == "student" else LecturerProfile
    profile, profile_created = profile_model.objects.get_or_create(user=account)
    if profile_created:
        counts[f"{role}_profiles_created"] += 1
    if role == "student":
        placement = TermPlacement.objects.select_for_update().filter(student=profile, term=term).first()
        desired_program = row["program_code"]
        if placement is None:
            from academics.models import Program
            placement = TermPlacement.objects.create(student=profile, term=term, program=Program.objects.get(code=desired_program),
                semester_number=row["semester_number"], section_code=row["section_code"], roll_number=row["roll_number"])
            counts["placements_created"] += 1
        else:
            current = {"program_code": placement.program.code, "semester_number": placement.semester_number,
                       "section_code": placement.section_code, "roll_number": placement.roll_number, "state": placement.state}
            desired = {"program_code": desired_program, "semester_number": row["semester_number"],
                       "section_code": row["section_code"], "roll_number": row["roll_number"], "state": "active"}
            if current != desired:
                from academics.models import Program
                if placement.module_enrollments.filter(membership_state="active").exists():
                    raise Conflict("roster_conflict", "Changing an enrolled placement requires a reviewed correction.")
                placement.program = Program.objects.get(code=desired_program)
                placement.semester_number = row["semester_number"]
                placement.section_code = row["section_code"]
                placement.roll_number = row["roll_number"]
                placement.state = "active"
                placement.revision += 1
                placement.save(update_fields=["program", "semester_number", "section_code", "roll_number", "state", "revision"])
                counts["placements_updated"] += 1
            else:
                counts["placements_unchanged"] += 1


@api_view(["POST"])
@permission_classes([PeopleImportPermission])
def confirm_people_import(request, batch_id):
    if not isinstance(request.data, dict) or set(request.data) != {"preview_digest"}:
        raise ValidationError({"preview_digest": "Submit only the preview_digest field."})
    digest = request.data.get("preview_digest", "")
    if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
        raise ValidationError({"preview_digest": "Enter the 64-character lowercase preview digest."})
    request_hash = hashlib.sha256(f"{batch_id}:{digest}".encode()).hexdigest()
    try:
        with transaction.atomic():
            key = _idempotency_key(request, "people_import_confirm", request_hash)
            if isinstance(key, Response):
                return key
            batch = _get_batch(batch_id, lock=True)
            if batch.state == "expired" or batch.expires_at <= timezone.now():
                raise Conflict("people_import_expired", "This preview expired; upload a new workbook.")
            if batch.state != "previewed":
                raise Conflict("people_import_stale", "This preview has already been confirmed.")
            if digest != batch.preview_digest:
                raise Conflict("preview_digest_mismatch", "Preview digest does not match this batch.")
            if batch.errors:
                raise Conflict("people_import_invalid", "Fix workbook errors and upload a new preview.")
            if batch.kind == "student_roll_call" and (batch.term is None or batch.term.state == "archived"):
                raise Conflict("people_import_stale", "The selected term is no longer writable.")
            from results.models import ResultSheet
            protected = set(ResultSheet.objects.filter(
                module_offering__term_id=batch.term_id, state__in=["submitted", "verified", "locked"]
            ).values_list("module_offering__curriculum_module__program_semester__program__code",
                          "module_offering__curriculum_module__program_semester__semester_number",
                          "module_offering__section_code")) if batch.term_id else set()
            for row in batch.staged_data:
                if row.get("placement_action") in {"create", "update"} and (
                        row["program_code"], row["semester_number"], row["section_code"]) in protected:
                    raise Conflict("roster_conflict", "This section is under review or locked.")
                if not row.get("email") or not _snapshot_matches(row, batch.kind, batch.term):
                    raise Conflict("people_import_stale", "An account, role, profile, or placement changed after preview; upload a new workbook.")
                if batch.kind == "student_roll_call" and not _term_link_is_active(batch.term, row):
                    raise Conflict("people_import_stale", "An active term program or semester link changed after preview.")
            counts = dict(batch.proposed_counts)
            counts["accounts_created"] = 0
            counts["student_profiles_created"] = 0
            counts["lecturer_profiles_created"] = 0
            counts["student_roles_added"] = 0
            counts["lecturer_roles_added"] = 0
            counts["placements_created"] = 0
            counts["placements_updated"] = 0
            counts["placements_unchanged"] = 0
            for row in batch.staged_data:
                _apply_row(row, batch.kind, batch.term, counts)
            if batch.term_id and (counts["placements_created"] or counts["placements_updated"]):
                batch.term.setup_revision += 1
                batch.term.save(update_fields=["setup_revision", "updated_at"])
            batch.proposed_counts = counts
            batch.state = "confirmed"
            batch.confirmed_at = timezone.now()
            batch.save(update_fields=["state", "confirmed_at", "proposed_counts"])
            AuditEvent.objects.create(actor=request.user, action_code="people_import_confirmed", target_type="PeopleImportBatch",
                target_id=str(batch.pk), metadata={"kind": batch.kind, "term_id": str(batch.term_id) if batch.term_id else None, "result_counts": counts})
            body = {"data": {"id": str(batch.pk), "confirmed_at": batch.confirmed_at.isoformat(), "result_counts": counts}}
            _save_key(request, "people_import_confirm", key, request_hash, body, 200)
            return Response(body)
    except IntegrityError as exc:
        raise Conflict("people_import_stale", "An email, profile, or placement changed after preview; no import changes were applied.") from exc
