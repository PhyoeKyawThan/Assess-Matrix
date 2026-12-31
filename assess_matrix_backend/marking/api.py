from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.exceptions import NotFound, ValidationError

from academics.models import ModuleEnrollment
from assessments.api import AssessmentMarkField, RevisionActionWrite, StrictSerializer
from assessments.common import STAFF_ROLES, audit, check_revision, datetime_text, decimal_text, require_role
from assessments.models import AssessmentItem
from results.evidence import require_open
from notifications.events import enqueue
from core.errors import Conflict
from core.workflows import mutate, object_id, offering_for, page, receipt, validate
from marking.models import MarkRevision, StudentMark


class MarkInput(StrictSerializer):
    student_id = serializers.RegexField(r"^[1-9][0-9]{0,18}$")
    grading_state = serializers.ChoiceField(choices=("ungraded", "graded", "late", "missing", "absent", "excused"))
    total_mark = AssessmentMarkField(required=False, allow_null=True, default=None)
    feedback = serializers.CharField(required=False, allow_blank=True, allow_null=True, default=None)

    def validate(self, attrs):
        scored = attrs["grading_state"] in {"graded", "late"}
        if scored != (attrs["total_mark"] is not None):
            raise ValidationError({"total_mark": "Only graded and late work requires a numeric mark."})
        return attrs


class BulkInput(StrictSerializer):
    marks = MarkInput(many=True, min_length=1, max_length=500)


def scoped_item(request, pk, *, lock=False):
    candidates = AssessmentItem.objects.filter(pk=pk)
    offering_id = candidates.values_list("module_offering_id", flat=True).first()
    if not offering_id:
        raise NotFound()
    offering_for(request, offering_id, lock=lock)
    if lock:
        candidates = candidates.select_for_update()
    return candidates.select_related("module_offering", "assessment_plan").get()


def roster(item):
    return ModuleEnrollment.objects.filter(
        module_offering_id=item.module_offering_id, membership_state="active",
        term_placement__state="active", term_placement__student__profile_state="active",
    ).select_related("term_placement__student__user").order_by("term_placement__roll_number", "id")


def mark_data(mark):
    return {"id": str(mark.pk), "student_id": str(mark.enrollment.term_placement.student_id),
            "assessment_item_id": str(mark.item_id),
            "total_mark": decimal_text(mark.total_mark) if mark.total_mark is not None else None,
            "grading_state": mark.grading_state, "feedback": mark.feedback,
            "released_at": datetime_text(mark.released_at), "revision": mark.revision}


def marks_for(item):
    return item.marks.filter(enrollment__membership_state="active", enrollment__term_placement__state="active"
                            ).select_related("enrollment__term_placement").order_by("enrollment__term_placement__roll_number", "pk")


def editable(item):
    require_open(item.module_offering_id)
    if item.state not in {"published", "closed"} or item.assessment_plan.state != "active":
        raise Conflict("item_unavailable", "The item must belong to an active plan and be published or closed.")


def remember(request, marks):
    MarkRevision.objects.bulk_create([
        MarkRevision(mark=m, revision=m.revision, actor=request.user, evidence=mark_data(m)) for m in marks
    ])


def advance(request, item, action, count):
    item.revision += 1
    item.save(update_fields=["revision", "updated_at"])
    audit(request, action, "assessment_item", item.pk, {"revision": item.revision, "count": count})


def write_marks(request, item, rows):
    editable(item)
    enrolled = {str(e.term_placement.student_id): e for e in roster(item)}
    seen = set()
    for index, row in enumerate(rows):
        sid = row["student_id"]
        if sid not in enrolled or sid in seen:
            raise ValidationError({f"marks.{index}.student_id": "An active student may occur only once in this offering."})
        seen.add(sid)
        if row["total_mark"] is not None and row["total_mark"] > item.distributed_mark:
            raise ValidationError({f"marks.{index}.total_mark": "Mark exceeds item allocation."})
    existing = {m.enrollment_id: m for m in item.marks.select_for_update()}
    new, changed = [], []
    for row in rows:
        enrollment = enrolled[row["student_id"]]
        mark = existing.get(enrollment.pk)
        if mark:
            mark.revision += 1
            changed.append(mark)
        else:
            mark = StudentMark(enrollment=enrollment, item=item)
            new.append(mark)
        mark.total_mark, mark.feedback = row["total_mark"], row["feedback"]
        mark.grading_state, mark.released_at = row["grading_state"], None
    StudentMark.objects.bulk_create(new)
    StudentMark.objects.bulk_update(changed, ["total_mark", "feedback", "grading_state", "released_at", "revision"])
    # MySQL does not return primary keys for bulk inserts.
    saved = list(marks_for(item).filter(enrollment_id__in=[enrolled[k].pk for k in seen]))
    remember(request, saved)
    advance(request, item, "marks_written", len(saved))
    return {"written_count": len(saved), "revision": item.revision, "marks": [mark_data(m) for m in saved]}


@api_view(["GET"])
def markbook(request, item_id):
    require_role(request, STAFF_ROLES | {"lecturer"})
    item = scoped_item(request, object_id(item_id))
    rows = marks_for(item)
    search = request.query_params.get("search", "").strip()
    if search:
        rows = rows.filter(Q(enrollment__term_placement__roll_number__icontains=search)
                           | Q(enrollment__term_placement__student__user__display_name__icontains=search))
    response = page(request, rows, mark_data)
    response["ETag"] = f'"{item.revision}"'
    return response


@api_view(["PUT"])
@transaction.atomic
def update_marks(request, item_id):
    require_role(request, {"lecturer"})
    item = scoped_item(request, object_id(item_id), lock=True)

    def work():
        check_revision(request, item)
        return write_marks(request, item, validate(BulkInput, request.data)["marks"])

    return mutate(request, work)


@api_view(["POST"])
@transaction.atomic
def release(request, item_id):
    require_role(request, {"lecturer"})
    item = scoped_item(request, object_id(item_id), lock=True)

    def work():
        validate(RevisionActionWrite, request.data)
        check_revision(request, item)
        editable(item)
        pending = list(marks_for(item).select_for_update().filter(released_at=None).exclude(grading_state="ungraded"))
        if not pending:
            raise Conflict("nothing_to_release", "There are no new marks to release.")
        now = timezone.now()
        for mark in pending:
            mark.released_at = now
            mark.revision += 1
        StudentMark.objects.bulk_update(pending, ["released_at", "revision"])
        remember(request, pending)
        advance(request, item, "marks_released", len(pending))
        users = item.module_offering.enrollments.filter(pk__in=[m.enrollment_id for m in pending]).values_list(
            "term_placement__student__user_id", flat=True)
        enqueue("feedback_released", f"{item.pk}:{item.revision}", users)
        return receipt(item.pk, "released")

    return mutate(request, work)


@api_view(["GET"])
def my_marks(request):
    require_role(request, {"student"})
    rows = StudentMark.objects.filter(
        enrollment__term_placement__student__user=request.user,
        enrollment__membership_state="active", enrollment__term_placement__state="active",
        released_at__isnull=False,
    ).select_related("enrollment__term_placement").order_by("-released_at", "pk")
    return page(request, rows, mark_data)
