from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import Prefetch
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from academics.enrollment_api import placement_data
from academics.models import ModuleEnrollment, TermPlacement
from assessments.api import StrictSerializer
from assessments.common import STAFF_ROLES, check_revision, decimal_text, require_role
from assessments.models import AssessmentItem, AssessmentPlan
from core.workflows import mutate, object_id, offering_for, page, validate
from insights.models import Target
from marking.models import StudentMark


def percent(numerator, denominator):
    if not denominator:
        return None
    return str((Decimal(100) * numerator / denominator).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def metrics(marks, planned, count):
    graded = [m for m in marks if m.total_mark is not None and m.grading_state in {"graded", "late"}]
    earned = sum((m.total_mark for m in graded), Decimal(0))
    allocated = sum((m.item.distributed_mark for m in graded), Decimal(0))
    return {"earned": decimal_text(earned), "graded_allocation": decimal_text(allocated),
            "planned_allocation": decimal_text(planned), "graded_count": len(graded),
            "released_count": len(marks), "item_count": count,
            "current_percent": percent(earned, allocated), "progress_percent": percent(earned, planned)}


def members():
    released = StudentMark.objects.filter(released_at__isnull=False, item__state__in=["published", "closed"]
                                         ).select_related("item").order_by("item_id")
    return ModuleEnrollment.objects.filter(
        membership_state="active", term_placement__state="active", module_offering__state="active",
        term_placement__student__profile_state="active",
    ).select_related("term_placement", "module_offering__curriculum_module__module").prefetch_related(
        Prefetch("marks", queryset=released, to_attr="released_marks")
    ).order_by("pk")


def summarize(rows, *, comparison=False):
    if not rows:
        return []
    offerings = {row.module_offering_id for row in rows}
    plans = {(p.term_id, p.curriculum_module_id): p for p in AssessmentPlan.objects.filter(
        term_id__in={r.module_offering.term_id for r in rows},
        curriculum_module_id__in={r.module_offering.curriculum_module_id for r in rows}, state="active",
    ).prefetch_related("categories__assessment_category")}
    counts: defaultdict[tuple, int] = defaultdict(int)
    for oid, category in AssessmentItem.objects.filter(module_offering_id__in=offerings,
            state__in=["published", "closed"]).values_list("module_offering_id", "plan_category_id"):
        counts[oid, category] += 1
        counts[oid, None] += 1
    results, samples = [], defaultdict(list)
    for member in rows:
        offer = member.module_offering
        plan = plans.get((offer.term_id, offer.curriculum_module_id))
        marks = member.released_marks
        data = metrics(marks, plan.total_mark if plan else Decimal(0), counts[offer.pk, None])
        categories = []
        for category in plan.categories.all() if plan else []:
            part = [m for m in marks if m.item.plan_category_id == category.pk]
            categories.append({"code": category.assessment_category.code,
                               **metrics(part, category.allocated_marks, counts[offer.pk, category.pk])})
        data.update(source="released_marks", offering_id=str(offer.pk), term_id=str(offer.term_id),
                    student_id=str(member.term_placement.student_id), categories=categories,
                    roll_number=member.term_placement.roll_number, module_code=offer.curriculum_module.module.code,
                    module_name=offer.curriculum_module.module.name)
        results.append(data)
        if comparison and data["graded_count"]:
            signature = tuple(m.item_id for m in marks if m.total_mark is not None)
            samples[offer.pk, signature].append(data)
    if comparison:
        for row in results:
            row.update(sample_size=0, comparable_mean_percent=None)
        for group in samples.values():
            earned = sum(Decimal(row["earned"]) for row in group)
            denominator = sum(Decimal(row["graded_allocation"]) for row in group)
            for row in group:
                row.update(sample_size=len(group), comparable_mean_percent=percent(earned, denominator))
    return results


@api_view(["GET"])
def progress(request):
    require_role(request, {"student"})
    rows = members().filter(term_placement__student__user=request.user)
    if "offering_id" in request.query_params:
        rows = rows.filter(module_offering_id=object_id(request.query_params["offering_id"]))
        if not rows.exists():
            raise NotFound()
    return Response({"data": {"offerings": summarize(list(rows))}})


@api_view(["GET"])
def history(request):
    require_role(request, {"student"})
    rows = TermPlacement.objects.filter(student__user=request.user).order_by("-term__start_date", "pk")
    return page(request, rows, placement_data)


@api_view(["GET"])
def analytics(request, offering_id):
    require_role(request, STAFF_ROLES | {"lecturer"})
    offering = offering_for(request, object_id(offering_id))
    rows = summarize(list(members().filter(module_offering=offering)), comparison=True)
    # Compute denominators over the offering before slicing the page.
    from academics.enrollment_api import PageQuery
    values = validate(PageQuery, request.query_params)
    number, size = values["page"], values["page_size"]
    start = (number - 1) * size
    def link(n):
        return request.build_absolute_uri(f"{request.path}?page={n}&page_size={size}")
    return Response({"data": {"results": rows[start:start + size], "page": {
        "number": number, "size": size, "total": len(rows), "next": link(number + 1) if start + size < len(rows) else None,
        "previous": link(number - 1) if number > 1 else None,
    }}})


class TargetInput(StrictSerializer):
    scope = serializers.CharField()
    target_value = serializers.RegexField(r"^(0|[1-9][0-9]*)(\.[0-9]+)?$")

    def to_internal_value(self, data):
        if not isinstance(data, dict) or not isinstance(data.get("target_value"), str):
            raise ValidationError({"target_value": "Use an exact decimal string."})
        return super().to_internal_value(data)


def target_data(row):
    return {"id": str(row.pk), "scope": row.scope, "target_value": row.target_value, "revision": row.revision}


@api_view(["GET", "POST"])
def targets(request):
    require_role(request, {"student"})
    if request.method == "GET":
        return page(request, Target.objects.filter(student__user=request.user).order_by("pk"), target_data)
    values = validate(TargetInput, request.data)
    if not hasattr(request.user, "student_profile"):
        raise NotFound()
    return mutate(request, lambda: target_data(Target.objects.create(student=request.user.student_profile, **values)), status=201)


@api_view(["PATCH"])
@transaction.atomic
def update_target(request, target_id):
    require_role(request, {"student"})
    target = Target.objects.select_for_update().filter(pk=object_id(target_id), student__user=request.user).first()
    if not target:
        raise NotFound()
    check_revision(request, target)
    values = validate(TargetInput, request.data)
    target.scope, target.target_value = values["scope"], values["target_value"]
    target.revision += 1
    target.save()
    return Response({"data": target_data(target)})
