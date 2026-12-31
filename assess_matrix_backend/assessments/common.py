import hashlib
import json
from decimal import Decimal
from urllib.parse import urlencode

from django.db import IntegrityError
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response

from academics.models import TeachingAssignment, TermCurriculumModule
from accounts.models import IdempotencyRecord
from accounts.permissions import PasswordChangeRequired
from audit.models import AuditEvent
from core.errors import Conflict

STAFF_ROLES = {"administrator", "student_affairs"}


def require_role(request, allowed):
    if request.user.password_change_required:
        raise PasswordChangeRequired()
    role = getattr(request.user, "active_role", None)
    if role not in allowed:
        raise PermissionDenied("The selected role cannot perform this assessment action.")
    return role


def assessment_mapping_exists(term_id, curriculum_module_id):
    return TermCurriculumModule.objects.filter(
        term_program_semester__term_program__term_id=term_id,
        term_program_semester__term_program__is_active=True,
        term_program_semester__is_active=True,
        is_active=True,
        curriculum_module_id=curriculum_module_id,
        curriculum_module__is_active=True,
        curriculum_module__module__is_active=True,
        curriculum_module__program_semester__is_active=True,
        curriculum_module__program_semester__program__is_active=True,
    ).exists()


def lecturer_has_plan_scope(user, plan):
    return TeachingAssignment.objects.filter(
        lecturer__user=user,
        ended_at__isnull=True,
        module_offering__state="active",
        module_offering__term_id=plan.term_id,
        module_offering__curriculum_module_id=plan.curriculum_module_id,
    ).exists()


def lecturer_assigned_to_offering(user, offering_id):
    return TeachingAssignment.objects.filter(
        lecturer__user=user,
        ended_at__isnull=True,
        module_offering_id=offering_id,
        module_offering__state="active",
    ).exists()


def plan_readable(request, plan):
    role = getattr(request.user, "active_role", None)
    return role in STAFF_ROLES or (role == "lecturer" and lecturer_has_plan_scope(request.user, plan))


def stage_plan_category_positions(existing, desired_positions):
    """Move current allocations to transaction-local free slots before reordering."""
    reserved = {int(position) for position in desired_positions}
    occupied = {row.position for row in existing.values()}
    candidates = (number for number in range(65535, 0, -1) if number not in reserved and number not in occupied)
    temporary = []
    for _ in existing:
        try:
            temporary.append(next(candidates))
        except StopIteration as exc:
            raise ValidationError({"categories": "Unable to stage category positions for replacement."}) from exc
    for row, position in zip(existing.values(), temporary, strict=True):
        row.position = position
        row.save(update_fields=["position"])


def require_plan_read(request, plan):
    if not plan_readable(request, plan):
        raise NotFound("Assessment plan not found.")


def require_plan_manage(request, plan):
    role = getattr(request.user, "active_role", None)
    if role == "administrator":
        return
    if role != "lecturer" or not lecturer_has_plan_scope(request.user, plan):
        raise NotFound("Assessment plan not found.")


def require_offering_manage(request, offering_id):
    role = getattr(request.user, "active_role", None)
    if role == "administrator":
        return
    if role != "lecturer" or not lecturer_assigned_to_offering(request.user, offering_id):
        raise NotFound("Assessment item not found.")


def quoted_revision(request):
    value = request.headers.get("If-Match", "").strip()
    if len(value) < 3 or value[0] != '"' or value[-1] != '"' or not value[1:-1].isdigit() or int(value[1:-1]) < 1:
        raise Conflict("if_match_required", "A quoted numeric If-Match revision is required.")
    return int(value[1:-1])


def check_revision(request, resource):
    expected = quoted_revision(request)
    if resource.revision != expected:
        raise Conflict("revision_conflict", "The resource changed after it was read.")


def request_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


def replay_idempotency(request, endpoint, payload):
    key = request.headers.get("Idempotency-Key", "").strip()
    if not 16 <= len(key) <= 128:
        raise Conflict("idempotency_key_required", "A 16–128 character Idempotency-Key is required.")
    digest = request_digest(payload)
    record = IdempotencyRecord.objects.select_for_update().filter(actor=request.user, endpoint=endpoint, key=key).first()
    if record:
        if record.request_hash != digest:
            raise Conflict("idempotency_conflict", "The Idempotency-Key was already used for a different request.")
        return Response(record.response_body, status=record.status_code)
    return key, digest


def record_idempotency(request, endpoint, key, digest, body, status_code):
    try:
        IdempotencyRecord.objects.create(
            actor=request.user, endpoint=endpoint, key=key, request_hash=digest,
            status_code=status_code, response_body=body,
        )
    except IntegrityError:
        record = IdempotencyRecord.objects.get(actor=request.user, endpoint=endpoint, key=key)
        if record.request_hash != digest:
            raise Conflict("idempotency_conflict", "The Idempotency-Key was already used for a different request.") from None
        return Response(record.response_body, status=record.status_code)
    return None


def audit(request, action, target_type, target_id, metadata=None):
    AuditEvent.objects.create(
        actor=request.user,
        action_code=action,
        target_type=target_type,
        target_id=str(target_id) if target_id is not None else None,
        metadata=metadata or {},
    )


def page_response(request, queryset, serialize, page, size):
    total = queryset.count()
    rows = list(queryset[(page - 1) * size: page * size])

    def link(number):
        params = request.query_params.copy()
        params["page"] = number
        return request.build_absolute_uri(f"{request.path}?{urlencode(params, doseq=True)}")

    return Response({"data": {"results": [serialize(row) for row in rows], "page": {
        "number": page, "size": size, "total": total,
        "next": link(page + 1) if page * size < total else None,
        "previous": link(page - 1) if page > 1 else None,
    }}})


def decimal_text(value):
    return format(Decimal(value), ".2f")


def datetime_text(value):
    return value.isoformat() if value else None
