from datetime import timedelta
from hashlib import sha256

from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.exceptions import NotFound, ValidationError

from academics.import_api import MAX_UPLOAD, _issue, _read_xlsx, _table, empty_import_counts
from academics.import_template import CONTENT_TYPE, workbook_bytes
from assessments.api import StrictSerializer
from assessments.common import audit, check_revision, request_digest, require_role
from core.errors import Conflict
from core.workflows import mutate, object_id, offering_for, receipt, validate
from marking.api import BulkInput, MarkInput, editable, roster, scoped_item, write_marks
from marking.models import MarkImportBatch

HEADERS = ["student_email", "roll_number", "item_code", "total_mark", "grading_state", "feedback"]


class Preview(StrictSerializer):
    offering_id = serializers.CharField()
    assessment_item_id = serializers.CharField()
    file = serializers.FileField()


class Confirm(StrictSerializer):
    preview_digest = serializers.RegexField(r"^[0-9a-f]{64}$")
    base_revision = serializers.IntegerField(min_value=1)


@api_view(["GET"])
def template(request, offering_id):
    require_role(request, {"lecturer"})
    offering = offering_for(request, object_id(offering_id))
    items = list(offering.assessment_items.filter(state__in=["published", "closed"]).order_by("item_code"))
    rows = [HEADERS]
    if items:
        members = list(roster(items[0]))
        for item in items:
            for member in members:
                placement = member.term_placement
                rows.append([placement.student.user.email, placement.roll_number, item.item_code, "", "", ""])
    response = HttpResponse(workbook_bytes([("Markbook", rows)]), content_type=CONTENT_TYPE)
    response["Content-Disposition"] = f'attachment; filename="markbook-{offering.pk}.xlsx"'
    response["Cache-Control"] = "private, no-store"
    return response


def identities(item):
    return {(e.term_placement.student.user.email.strip().casefold(), e.term_placement.roll_number):
            [str(e.term_placement.student_id), e.pk, e.term_placement.revision] for e in roster(item)}


def parse(item, raw):
    sheets = _read_xlsx(raw)
    if set(sheets) != {"Markbook"}:
        raise ValidationError({"file": "Expected one Markbook sheet."})
    source = sheets["Markbook"]
    if any(max(cells, default=0) > len(HEADERS) for _, cells in source):
        raise ValidationError({"file": "Unexpected markbook columns."})
    headers, records = _table(source)
    if headers != HEADERS:
        raise ValidationError({"file": "Use the exact downloaded markbook headers."})
    members = identities(item)
    errors, staged, seen = [], [], set()
    for number, row in records:
        if not any(row[k] for k in HEADERS[3:]):
            continue
        identity = (row["student_email"].casefold(), row["roll_number"])
        member = members.get(identity)
        if not member or identity in seen or row["item_code"] != item.item_code:
            errors.append(_issue("Markbook", number, "student_email", "scope", "Check email, roll, duplicate row and item code."))
            continue
        seen.add(identity)
        mark = {"student_id": member[0], "total_mark": row["total_mark"] or None,
                "grading_state": row["grading_state"], "feedback": row["feedback"] or None}
        form = MarkInput(data=mark)
        if not form.is_valid() or (form.validated_data["total_mark"] is not None and
                                   form.validated_data["total_mark"] > item.distributed_mark):
            errors.append(_issue("Markbook", number, "total_mark", "invalid_mark", "Check grading state, precision and allocation."))
            continue
        staged.append({"identity": list(identity), "member": member, "mark": mark})
    if not 1 <= len(staged) <= 500:
        errors.append(_issue("Markbook", 1, None, "row_count", "Enter 1 to 500 valid rows for one item."))
    return staged, errors


@api_view(["POST"])
@transaction.atomic
def preview(request):
    require_role(request, {"lecturer"})
    data = validate(Preview, request.data)
    item = scoped_item(request, object_id(data["assessment_item_id"]), lock=True)
    if item.module_offering_id != object_id(data["offering_id"]):
        raise NotFound()
    upload = data["file"]
    if upload.size > MAX_UPLOAD or not upload.name.lower().endswith(".xlsx"):
        raise ValidationError({"file": "Upload a .xlsx workbook up to 10 MiB."})
    raw = upload.read()
    payload = {"item": item.pk, "source": sha256(raw).hexdigest()}

    def work():
        editable(item)
        staged, errors = parse(item, raw)
        batch = MarkImportBatch.objects.create(
            actor=request.user, item=item, base_revision=item.revision,
            preview_digest=request_digest([payload, item.revision, staged, errors]),
            expires_at=timezone.now() + timedelta(hours=1), errors=errors, staged=staged,
        )
        audit(request, "mark_import_previewed", "mark_import_batch", batch.pk, {"rows": len(staged)})
        return {"id": str(batch.pk), "kind": "markbook", "term_id": str(item.module_offering.term_id),
                "state": "previewed", "expires_at": batch.expires_at.isoformat(), "base_revision": item.revision,
                "preview_digest": batch.preview_digest, "errors": errors, "warnings": [],
                "proposed_counts": empty_import_counts()}

    return mutate(request, work, status=201, payload=payload)


@api_view(["POST"])
@transaction.atomic
def confirm(request, batch_id):
    require_role(request, {"lecturer"})
    batches = MarkImportBatch.objects.filter(pk=object_id(batch_id), actor=request.user)
    item = scoped_item(request, batches.values_list("item_id", flat=True).first(), lock=True)
    batch = batches.select_for_update().get()

    def work():
        data = validate(Confirm, request.data)
        check_revision(request, item)
        if (batch.errors or batch.confirmed_at or batch.expires_at <= timezone.now()
                or data["preview_digest"] != batch.preview_digest or batch.base_revision != item.revision
                or data["base_revision"] != batch.base_revision):
            raise Conflict("invalid_preview", "Preview is stale, already confirmed or contains errors.")
        members = identities(item)
        if any(members.get(tuple(row["identity"])) != row["member"] for row in batch.staged):
            raise Conflict("roster_changed", "Roster changed after preview.")
        rows = validate(BulkInput, {"marks": [row["mark"] for row in batch.staged]})
        write_marks(request, item, rows["marks"])
        batch.confirmed_at = timezone.now()
        batch.save(update_fields=["confirmed_at"])
        audit(request, "mark_import_confirmed", "mark_import_batch", batch.pk)
        return receipt(batch.pk, "confirmed")

    return mutate(request, work)
