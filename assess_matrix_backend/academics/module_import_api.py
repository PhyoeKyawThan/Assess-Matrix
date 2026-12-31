"""Administrator-only, preview-first import for the global module catalog."""
import hashlib
import json
from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import BasePermission
from rest_framework.response import Response

from academics.import_api import _issue, _read_xlsx, _table
from academics.models import Module, ModuleImportBatch
from accounts.models import IdempotencyRecord
from audit.models import AuditEvent
from core.errors import Conflict


class ModuleImportPermission(BasePermission):
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        from accounts.permissions import PasswordChangeRequired
        if request.user.password_change_required:
            raise PasswordChangeRequired()
        return getattr(request.user, "active_role", None) == "administrator"


def _data(batch):
    return {"id": str(batch.pk), "state": batch.state, "expires_at": batch.expires_at.isoformat(), "preview_digest": batch.preview_digest,
            "errors": batch.errors, "proposed_counts": batch.proposed_counts,
            "rows": [{"row": item["row"], "code": item["code"], "name": item["name"],
                      "semester_number": item["semester_number"], "action": item["action"],
                      "current_name": item["current_name"], "current_semester_number": item["current_semester_number"]}
                     for item in batch.staged_data]}


def _key(request, endpoint, request_hash):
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


def _preview_module_import(request):
    uploaded = request.FILES.get("file")
    if uploaded is None:
        raise ValidationError({"file": "This field is required."})
    if not uploaded.name.lower().endswith(".xlsx"):
        raise ValidationError({"file": "Upload an .xlsx workbook."})
    raw = uploaded.read()
    source_hash = hashlib.sha256(raw).hexdigest()
    with transaction.atomic():
        key = _key(request, "module_import_preview", source_hash)
        if isinstance(key, Response):
            return key
        sheets = _read_xlsx(raw)
        errors = []
        staged = []
        if set(sheets) != {"Modules"}:
            errors.append(_issue("Modules", 1, None, "invalid_sheets", "Workbook must contain exactly one sheet named Modules."))
        headers, records = _table(sheets.get("Modules", []))
        if headers != ["code", "name", "semester_number"]:
            errors.append(_issue("Modules", 1, None, "invalid_columns", "Columns must be exactly code, name, semester_number in that order."))
        seen = set()
        for row, values in records:
            code = values.get("code", "").strip().upper()
            name = values.get("name", "").strip()
            try:
                semester = int(values.get("semester_number", ""))
            except ValueError:
                semester = 0
            if not code or len(code) > 64:
                errors.append(_issue("Modules", row, "code", "invalid_code", "Enter a module code up to 64 characters."))
                continue
            if code in seen:
                errors.append(_issue("Modules", row, "code", "duplicate_code", "Module code appears more than once after normalization."))
                continue
            seen.add(code)
            if not name or len(name) > 200:
                errors.append(_issue("Modules", row, "name", "invalid_name", "Enter a module name up to 200 characters."))
                continue
            if semester < 1 or semester > 65535:
                errors.append(_issue("Modules", row, "semester_number", "invalid_semester", "Semester number must be a positive integer."))
                continue
            existing = Module.objects.filter(code=code).first()
            action = "create" if existing is None else "unchanged" if existing.name == name and existing.semester_number == semester else "update"
            if existing and existing.semester_number != semester and existing.curriculum_mappings.filter(is_active=True).exclude(program_semester__semester_number=semester).exists():
                errors.append(_issue("Modules", row, "semester_number", "active_curriculum_semester_mismatch", "Semester change conflicts with an active curriculum mapping."))
            staged.append({"row": row, "code": code, "name": name, "semester_number": semester, "action": action,
                           "module_id": str(existing.pk) if existing else None, "revision": existing.revision if existing else None,
                           "current_name": existing.name if existing else None, "current_semester_number": existing.semester_number if existing else None})
        counts = {f"modules_{action}d" if action == "create" else f"modules_{action}": sum(r["action"] == action for r in staged) for action in ("create", "update", "unchanged")}
        # Keep public count names stable and explicit.
        counts = {"modules_created": counts["modules_created"], "modules_updated": counts["modules_update"], "modules_unchanged": counts["modules_unchanged"]}
        digest = hashlib.sha256(json.dumps({"source": source_hash, "rows": staged, "errors": errors}, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        batch = ModuleImportBatch.objects.create(actor=request.user, source_sha256=source_hash, preview_digest=digest,
            expires_at=timezone.now() + timedelta(hours=1), errors=errors, proposed_counts=counts, staged_data=staged)
        body = {"data": _data(batch)}
        _save_key(request, "module_import_preview", key, source_hash, body, 201)
        return Response(body, status=201)


def _list_module_imports(request):
    items = ModuleImportBatch.objects.order_by("-created_at")
    page = max(1, int(request.query_params.get("page", "1")))
    size = min(100, max(1, int(request.query_params.get("page_size", "20"))))
    total = items.count()
    return Response({"data": {"results": [_data(row) for row in items[(page-1)*size:page*size]], "page": {"number": page, "size": size, "total": total, "next": None, "previous": None}}})


@api_view(["GET"])
@permission_classes([ModuleImportPermission])
def get_module_import(request, batch_id):
    try:
        batch = ModuleImportBatch.objects.get(pk=batch_id)
    except (ModuleImportBatch.DoesNotExist, ValueError):
        raise NotFound("Module import preview not found.") from None
    if batch.state == "previewed" and batch.expires_at <= timezone.now():
        batch.state = "expired"
        batch.save(update_fields=["state"])
    return Response({"data": _data(batch)})


def _confirm_module_import(request, batch_id):
    if not isinstance(request.data, dict) or set(request.data) != {"preview_digest"}:
        raise ValidationError({"preview_digest": "Submit only the preview_digest field."})
    digest = request.data.get("preview_digest", "")
    if not isinstance(digest, str) or len(digest) != 64 or any(char not in "0123456789abcdef" for char in digest):
        raise ValidationError({"preview_digest": "Enter the 64-character lowercase preview digest."})
    request_hash = hashlib.sha256(str(digest).encode()).hexdigest()
    with transaction.atomic():
        key = _key(request, "module_import_confirm", request_hash)
        if isinstance(key, Response):
            return key
        try:
            batch = ModuleImportBatch.objects.select_for_update().get(pk=batch_id)
        except (ModuleImportBatch.DoesNotExist, ValueError):
            raise NotFound("Module import preview not found.") from None
        if batch.state != "previewed" or batch.expires_at <= timezone.now():
            raise Conflict("module_import_stale", "This preview expired or has already been confirmed.")
        if digest != batch.preview_digest:
            raise Conflict("module_import_stale", "Preview digest does not match this batch.")
        if batch.errors:
            raise Conflict("module_import_invalid", "Fix workbook errors and upload a new preview.")
        for item in batch.staged_data:
            existing = Module.objects.select_for_update().filter(code=item["code"]).first()
            if item["module_id"] is None:
                if existing is not None:
                    raise Conflict("module_import_stale", "Catalog changed after preview; upload a new workbook.")
            elif existing is None or str(existing.pk) != item["module_id"] or existing.revision != item["revision"] or existing.name != item["current_name"] or existing.semester_number != item["current_semester_number"]:
                raise Conflict("module_import_stale", "Catalog changed after preview; upload a new workbook.")
        for item in batch.staged_data:
            if item["action"] == "create":
                Module.objects.create(code=item["code"], name=item["name"], semester_number=item["semester_number"])
            elif item["action"] == "update":
                module = Module.objects.get(pk=item["module_id"])
                module.name = item["name"]
                module.semester_number = item["semester_number"]
                module.revision += 1
                module.full_clean()
                module.save()
        batch.state = "confirmed"
        batch.confirmed_at = timezone.now()
        batch.save(update_fields=["state", "confirmed_at"])
        AuditEvent.objects.create(actor=request.user, action_code="module_catalog.import_confirmed", target_type="ModuleImportBatch", target_id=str(batch.pk), metadata=batch.proposed_counts)
        body = {"data": {"id": str(batch.pk), "confirmed_at": batch.confirmed_at.isoformat(), "result_counts": batch.proposed_counts}}
        _save_key(request, "module_import_confirm", key, request_hash, body, 200)
        return Response(body)


@api_view(["GET", "POST"])
@parser_classes([MultiPartParser, FormParser])
@permission_classes([ModuleImportPermission])
def module_import_collection(request):
    return _preview_module_import(request) if request.method == "POST" else _list_module_imports(request)


@api_view(["POST"])
@permission_classes([ModuleImportPermission])
def confirm_module_import(request, batch_id):
    return _confirm_module_import(request, batch_id)
