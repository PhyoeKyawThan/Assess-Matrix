import re
from decimal import Decimal

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models import F, Q, Sum
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from academics.models import CurriculumModule, ModuleOffering, TeachingAssignment, Term
from assessments.common import (
    assessment_mapping_exists,
    audit,
    check_revision,
    datetime_text,
    decimal_text,
    lecturer_has_plan_scope,
    page_response,
    record_idempotency,
    replay_idempotency,
    require_offering_manage,
    require_plan_manage,
    require_plan_read,
    require_role,
    stage_plan_category_positions,
)
from assessments.models import AssessmentCategory, AssessmentItem, AssessmentPlan, PlanCategory
from core.errors import Conflict
from results.evidence import require_open


class StrictSerializer(serializers.Serializer):
    def to_internal_value(self, data):
        unknown = set(data) - set(self.fields)
        if unknown:
            raise ValidationError({key: "Unknown field." for key in sorted(unknown)})
        return super().to_internal_value(data)


class AssessmentMarkField(serializers.DecimalField):
    _pattern = re.compile(r"^(?:0|[1-9][0-9]?)(?:\.[0-9]{1,2})?$|^100(?:\.0{1,2})?$")

    def __init__(self, **kwargs):
        super().__init__(max_digits=5, decimal_places=2, min_value=Decimal("0.00"), max_value=Decimal("100.00"), **kwargs)

    def to_internal_value(self, data):
        if not isinstance(data, str) or not self._pattern.fullmatch(data):
            raise serializers.ValidationError("Enter a decimal string from 0 through 100 with at most two decimal places.")
        return super().to_internal_value(data)


class ListQuery(StrictSerializer):
    page = serializers.IntegerField(min_value=1, default=1)
    page_size = serializers.IntegerField(min_value=1, max_value=100, default=20)
    search = serializers.CharField(max_length=200, required=False, allow_blank=True)
    term_id = serializers.CharField(required=False)
    curriculum_module_id = serializers.CharField(required=False)


class AssessmentCategoryWrite(StrictSerializer):
    code = serializers.CharField(max_length=64)
    name = serializers.CharField(max_length=120)

    def validate_code(self, value):
        value = value.strip().upper()
        if not value:
            raise serializers.ValidationError("Category code cannot be blank.")
        return value

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Category name cannot be blank.")
        return value


class AssessmentCategoryStatusWrite(StrictSerializer):
    is_active = serializers.BooleanField()


class AssessmentPlanWrite(StrictSerializer):
    term_id = serializers.CharField()
    curriculum_module_id = serializers.CharField()
    total_mark = AssessmentMarkField()
    scheduled_start_at = serializers.DateTimeField(required=False, allow_null=True)
    scheduled_end_at = serializers.DateTimeField(required=False, allow_null=True)

    def validate_total_mark(self, value):
        if value <= 0:
            raise serializers.ValidationError("Plan total must be greater than zero.")
        return value

    def validate(self, attrs):
        start = attrs.get("scheduled_start_at")
        end = attrs.get("scheduled_end_at")
        if (start is None) != (end is None):
            raise serializers.ValidationError({"scheduled_start_at": "Provide both schedule endpoints or leave both empty."})
        if start and end and start >= end:
            raise serializers.ValidationError({"scheduled_end_at": "Plan end time must be later than its start time."})
        return attrs


class PlanCategoryInput(StrictSerializer):
    assessment_category_id = serializers.CharField()
    allocated_marks = AssessmentMarkField()
    position = serializers.IntegerField(min_value=1, max_value=65535)

    def validate_allocated_marks(self, value):
        if value <= 0:
            raise serializers.ValidationError("Category allocation must be greater than zero.")
        return value


class PlanCategoriesWrite(StrictSerializer):
    categories = PlanCategoryInput(many=True, allow_empty=False, max_length=100)

    def validate_categories(self, value):
        category_ids = [item["assessment_category_id"] for item in value]
        positions = [item["position"] for item in value]
        if len(category_ids) != len(set(category_ids)):
            raise serializers.ValidationError("Category IDs must be unique.")
        if len(positions) != len(set(positions)):
            raise serializers.ValidationError("Category positions must be unique.")
        return value


class AssessmentItemWrite(StrictSerializer):
    plan_category_id = serializers.CharField()
    item_code = serializers.CharField(max_length=64)
    item_name = serializers.CharField(max_length=200)
    distributed_mark = AssessmentMarkField()
    mode_code = serializers.ChoiceField(choices=("online", "in_person", "hybrid"))
    opens_at = serializers.DateTimeField(required=False, allow_null=True)
    closes_at = serializers.DateTimeField(required=False, allow_null=True)

    def validate_item_code(self, value):
        value = value.strip().upper()
        if not value:
            raise serializers.ValidationError("Item code cannot be blank.")
        return value

    def validate_item_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Item name cannot be blank.")
        return value

    def validate_distributed_mark(self, value):
        if value <= 0:
            raise serializers.ValidationError("Item allocation must be greater than zero.")
        return value

    def validate(self, attrs):
        start = attrs.get("opens_at")
        end = attrs.get("closes_at")
        if (start is None) != (end is None):
            raise serializers.ValidationError({"opens_at": "Provide both item window endpoints or leave both empty."})
        if start and end and start >= end:
            raise serializers.ValidationError({"closes_at": "Item close time must be later than its open time."})
        return attrs


class RevisionActionWrite(StrictSerializer):
    reason = serializers.CharField(max_length=1000, allow_null=True, required=False, allow_blank=True)


def _id(value, field):
    try:
        result = int(value)
    except (TypeError, ValueError):
        raise ValidationError({field: "Enter a positive numeric resource ID."}) from None
    if result < 1:
        raise ValidationError({field: "Enter a positive numeric resource ID."})
    return result


def _category_data(row):
    return {"id": str(row.pk), "code": row.code, "name": row.name, "is_active": row.is_active, "revision": row.revision}


def _plan_category_data(row):
    return {
        "id": str(row.pk),
        "assessment_category_id": str(row.assessment_category_id),
        "category_code": row.assessment_category.code,
        "allocated_marks": decimal_text(row.allocated_marks),
        "position": row.position,
    }


def _plan_data(row):
    categories = row.categories.select_related("assessment_category").order_by("position", "id")
    return {
        "id": str(row.pk), "term_id": str(row.term_id),
        "curriculum_module_id": str(row.curriculum_module_id),
        "total_mark": decimal_text(row.total_mark),
        "scheduled_start_at": datetime_text(row.scheduled_start_at),
        "scheduled_end_at": datetime_text(row.scheduled_end_at),
        "state": row.state, "revision": row.revision,
        "categories": [_plan_category_data(category) for category in categories],
    }


def _item_data(row):
    return {
        "id": str(row.pk), "assessment_plan_id": str(row.assessment_plan_id),
        "plan_category_id": str(row.plan_category_id), "module_offering_id": str(row.module_offering_id),
        "item_code": row.item_code, "item_name": row.item_name,
        "distributed_mark": decimal_text(row.distributed_mark), "mode_code": row.mode_code,
        "opens_at": datetime_text(row.opens_at), "closes_at": datetime_text(row.closes_at),
        "state": row.state, "revision": row.revision,
    }


def _page_query(request, *, extra_fields=None):
    serializer = ListQuery(data=request.query_params)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


def _get_plan(plan_id):
    try:
        return AssessmentPlan.objects.select_related("term", "curriculum_module__module", "curriculum_module__program_semester__program").get(pk=_id(plan_id, "plan_id"))
    except AssessmentPlan.DoesNotExist:
        raise NotFound("Assessment plan not found.") from None


def _get_item(item_id):
    try:
        return AssessmentItem.objects.select_related(
            "assessment_plan", "plan_category__assessment_category", "module_offering__curriculum_module__module",
        ).get(pk=_id(item_id, "item_id"))
    except AssessmentItem.DoesNotExist:
        raise NotFound("Assessment item not found.") from None


def _validate_item_scope(plan, offering, category, values):
    if offering.state != "active":
        raise ValidationError({"module_offering_id": "Assessment items require an active offering."})
    if plan.state == "retired":
        raise Conflict("assessment_plan_retired", "A retired plan cannot receive assessment items.")
    if plan.term_id != offering.term_id or plan.curriculum_module_id != offering.curriculum_module_id:
        raise ValidationError({"module_offering_id": "Offering must belong to the plan's term and curriculum module."})
    if category.assessment_plan_id != plan.pk:
        raise ValidationError({"plan_category_id": "Choose a category from this assessment plan."})
    if not category.assessment_category.is_active:
        raise ValidationError({"plan_category_id": "Choose an active assessment category."})
    amount = values["distributed_mark"]
    if amount > category.allocated_marks:
        raise ValidationError({"distributed_mark": "Item allocation cannot exceed its category allocation."})
    start = values.get("opens_at")
    end = values.get("closes_at")
    if start and plan.scheduled_start_at and start < plan.scheduled_start_at:
        raise ValidationError({"opens_at": "Item window must start within the plan schedule."})
    if end and plan.scheduled_end_at and end > plan.scheduled_end_at:
        raise ValidationError({"closes_at": "Item window must end within the plan schedule."})

    matching = AssessmentItem.objects.filter(assessment_plan=plan, item_code=values["item_code"]).exclude(module_offering=offering)
    if values.get("item_id"):
        matching = matching.exclude(pk=values["item_id"])
    for other in matching:
        if (other.item_name != values["item_name"] or other.plan_category_id != category.pk
                or other.distributed_mark != amount):
            raise ValidationError({"item_code": "Matching item codes across sections must use the same name, category, and allocated marks."})

    used = AssessmentItem.objects.filter(module_offering=offering, plan_category=category).exclude(state="cancelled")
    if values.get("item_id"):
        used = used.exclude(pk=values["item_id"])
    used_total = used.aggregate(total=Sum("distributed_mark"))["total"] or Decimal("0.00")
    if used_total + amount > category.allocated_marks:
        raise ValidationError({"distributed_mark": "Items for this offering exceed the shared category allocation."})


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def assessment_categories(request):
    require_role(request, {"administrator", "student_affairs", "lecturer"} if request.method == "GET" else {"administrator"})
    if request.method == "GET":
        query = _page_query(request)
        rows = AssessmentCategory.objects.all()
        search = query.get("search", "").strip()
        if search:
            rows = rows.filter(Q(code__icontains=search) | Q(name__icontains=search))
        return page_response(request, rows, _category_data, query["page"], query["page_size"])

    serializer = AssessmentCategoryWrite(data=request.data)
    serializer.is_valid(raise_exception=True)
    values = serializer.validated_data
    with transaction.atomic():
        reserved = replay_idempotency(request, request.path, values)
        if isinstance(reserved, Response):
            return reserved
        key, digest = reserved
        try:
            row = AssessmentCategory.objects.create(**values)
        except IntegrityError:
            raise Conflict("assessment_category_exists", "An assessment category with this code already exists.") from None
        audit(request, "assessment.category_created", "assessment_category", row.pk, {"category_code": row.code})
        body = {"data": _category_data(row)}
        replay = record_idempotency(request, request.path, key, digest, body, 201)
        return replay or Response(body, status=201)


@api_view(["PATCH"])
@permission_classes([IsAuthenticated])
def assessment_category_detail(request, category_id):
    require_role(request, {"administrator"})
    serializer = AssessmentCategoryStatusWrite(data=request.data)
    serializer.is_valid(raise_exception=True)
    with transaction.atomic():
        try:
            row = AssessmentCategory.objects.select_for_update().get(pk=_id(category_id, "category_id"))
        except AssessmentCategory.DoesNotExist:
            raise NotFound("Assessment category not found.") from None
        check_revision(request, row)
        row.is_active = serializer.validated_data["is_active"]
        row.revision += 1
        row.save(update_fields=["is_active", "revision", "updated_at"])
        audit(request, "assessment.category_status_changed", "assessment_category", row.pk, {"is_active": row.is_active})
        return Response({"data": _category_data(row)})


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def assessment_plans(request):
    if request.method == "GET":
        role = require_role(request, {"administrator", "student_affairs", "lecturer"})
        query = _page_query(request)
        rows = AssessmentPlan.objects.select_related("term", "curriculum_module__module")
        if role == "lecturer":
            rows = rows.filter(
                term__module_offerings__curriculum_module_id=F("curriculum_module_id"),
                term__module_offerings__teaching_assignments__lecturer__user=request.user,
                term__module_offerings__teaching_assignments__ended_at__isnull=True,
                term__module_offerings__state="active",
            ).distinct()
        if query.get("term_id"):
            rows = rows.filter(term_id=_id(query["term_id"], "term_id"))
        if query.get("curriculum_module_id"):
            rows = rows.filter(curriculum_module_id=_id(query["curriculum_module_id"], "curriculum_module_id"))
        search = query.get("search", "").strip()
        if search:
            rows = rows.filter(Q(curriculum_module__module__code__icontains=search) | Q(curriculum_module__module__name__icontains=search))
        return page_response(request, rows.order_by("term_id", "curriculum_module__module__code", "id"), _plan_data, query["page"], query["page_size"])

    role = require_role(request, {"administrator", "lecturer"})
    serializer = AssessmentPlanWrite(data=request.data)
    serializer.is_valid(raise_exception=True)
    values = serializer.validated_data
    term_id = _id(values["term_id"], "term_id")
    curriculum_module_id = _id(values["curriculum_module_id"], "curriculum_module_id")
    with transaction.atomic():
        reserved = replay_idempotency(request, request.path, values)
        if isinstance(reserved, Response):
            return reserved
        key, digest = reserved
        try:
            term = Term.objects.select_for_update().get(pk=term_id)
            curriculum_module = CurriculumModule.objects.select_related("module").get(pk=curriculum_module_id)
        except Term.DoesNotExist:
            raise NotFound("Term not found.") from None
        except CurriculumModule.DoesNotExist:
            raise NotFound("Curriculum module not found.") from None
        if term.state == "archived":
            raise Conflict("archived_term_read_only", "Archived terms are read-only.")
        if not assessment_mapping_exists(term.pk, curriculum_module.pk):
            raise ValidationError({"curriculum_module_id": "Choose a curriculum module actively mapped in this term."})
        if role == "lecturer" and not TeachingAssignment.objects.filter(
            lecturer__user=request.user, ended_at__isnull=True, module_offering__term=term,
            module_offering__curriculum_module=curriculum_module, module_offering__state="active",
        ).exists():
            raise NotFound("Assessment plan scope not found.")
        plan = AssessmentPlan(
            term=term, curriculum_module=curriculum_module, total_mark=values["total_mark"],
            scheduled_start_at=values.get("scheduled_start_at"), scheduled_end_at=values.get("scheduled_end_at"),
            created_by=request.user,
        )
        try:
            plan.clean()
            plan.save()
        except IntegrityError:
            raise Conflict("assessment_plan_exists", "A plan already exists for this term and curriculum module.") from None
        term.assessment_revision += 1
        term.save(update_fields=["assessment_revision"])
        audit(request, "assessment.plan_created", "assessment_plan", plan.pk, {"term_id": term.pk, "curriculum_module_id": curriculum_module.pk})
        body = {"data": _plan_data(plan)}
        replay = record_idempotency(request, request.path, key, digest, body, 201)
        return replay or Response(body, status=201)


@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticated])
def assessment_plan_detail(request, plan_id):
    plan = _get_plan(plan_id)
    if request.method == "GET":
        require_role(request, {"administrator", "student_affairs", "lecturer"})
        require_plan_read(request, plan)
        return Response({"data": _plan_data(plan)})

    require_role(request, {"administrator", "lecturer"})
    require_plan_manage(request, plan)
    serializer = AssessmentPlanWrite(data=request.data)
    serializer.is_valid(raise_exception=True)
    values = serializer.validated_data
    with transaction.atomic():
        term = Term.objects.select_for_update().get(pk=plan.term_id)
        plan = AssessmentPlan.objects.select_for_update().get(pk=plan.pk)
        require_plan_manage(request, plan)
        check_revision(request, plan)
        if plan.state != "draft":
            raise Conflict("assessment_plan_not_draft", "Only draft plans can be updated.")
        if _id(values["term_id"], "term_id") != plan.term_id or _id(values["curriculum_module_id"], "curriculum_module_id") != plan.curriculum_module_id:
            raise ValidationError({"curriculum_module_id": "Plan term and curriculum module are immutable."})
        category_sum = plan.categories.aggregate(total=Sum("allocated_marks"))["total"] or Decimal("0.00")
        if category_sum > values["total_mark"]:
            raise ValidationError({"total_mark": "Plan total cannot be lower than current category allocations."})
        for category in plan.categories.all():
            if category.items.exclude(state="cancelled").values("module_offering_id").annotate(total=Sum("distributed_mark")).filter(total__gt=category.allocated_marks).exists():
                raise ValidationError({"total_mark": "Plan total cannot be reduced below allocated assessment items."})
        new_start = values.get("scheduled_start_at")
        new_end = values.get("scheduled_end_at")
        if new_start and plan.items.exclude(state="cancelled").filter(opens_at__isnull=False, opens_at__lt=new_start).exists():
            raise ValidationError({"scheduled_start_at": "Plan schedule must contain every existing item window."})
        if new_end and plan.items.exclude(state="cancelled").filter(closes_at__isnull=False, closes_at__gt=new_end).exists():
            raise ValidationError({"scheduled_end_at": "Plan schedule must contain every existing item window."})
        plan.total_mark = values["total_mark"]
        plan.scheduled_start_at = values.get("scheduled_start_at")
        plan.scheduled_end_at = values.get("scheduled_end_at")
        plan.revision += 1
        try:
            plan.full_clean()
            plan.save()
        except DjangoValidationError as exc:
            raise ValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages) from None
        term.assessment_revision += 1
        term.save(update_fields=["assessment_revision"])
        audit(request, "assessment.plan_updated", "assessment_plan", plan.pk, {"revision": plan.revision})
        return Response({"data": _plan_data(plan)})


@api_view(["GET", "PUT"])
@permission_classes([IsAuthenticated])
def assessment_plan_categories(request, plan_id):
    plan = _get_plan(plan_id)
    require_role(request, {"administrator", "student_affairs", "lecturer"} if request.method == "GET" else {"administrator", "lecturer"})
    if request.method == "GET":
        require_plan_read(request, plan)
        query = _page_query(request)
        rows = plan.categories.select_related("assessment_category").order_by("position", "id")
        return page_response(request, rows, _plan_category_data, query["page"], query["page_size"])

    require_plan_manage(request, plan)
    serializer = PlanCategoriesWrite(data=request.data)
    serializer.is_valid(raise_exception=True)
    values = serializer.validated_data["categories"]
    with transaction.atomic():
        term = Term.objects.select_for_update().get(pk=plan.term_id)
        plan = AssessmentPlan.objects.select_for_update().get(pk=plan.pk)
        require_plan_manage(request, plan)
        check_revision(request, plan)
        if plan.state != "draft":
            raise Conflict("assessment_plan_not_draft", "Only draft plans can change category allocations.")
        category_ids = [_id(item["assessment_category_id"], "assessment_category_id") for item in values]
        categories = {row.pk: row for row in AssessmentCategory.objects.filter(pk__in=category_ids, is_active=True)}
        if len(categories) != len(set(category_ids)):
            raise ValidationError({"categories": "Every category must exist and be active."})
        total = sum((item["allocated_marks"] for item in values), Decimal("0.00"))
        if total > plan.total_mark:
            raise ValidationError({"categories": "Category allocations cannot exceed the plan total."})
        by_id = {int(item["assessment_category_id"]): item for item in values}
        existing = {row.assessment_category_id: row for row in plan.categories.select_for_update().all()}
        removed = set(existing) - set(by_id)
        if removed and AssessmentItem.objects.filter(plan_category__assessment_plan=plan, plan_category__assessment_category_id__in=removed).exists():
            raise Conflict("assessment_category_in_use", "A category used by an assessment item cannot be removed from its plan.")
        for category_id in removed:
            existing[category_id].delete()
        remaining = {category_id: category for category_id, category in existing.items() if category_id in by_id}
        stage_plan_category_positions(remaining, [item["position"] for item in values])
        for category_id, item in by_id.items():
            plan_category = remaining.get(category_id)
            if plan_category:
                if plan_category.items.exclude(state="cancelled").values("module_offering_id").annotate(total=Sum("distributed_mark")).filter(total__gt=item["allocated_marks"]).exists():
                    raise ValidationError({"categories": "A category allocation cannot be reduced below an offering's item allocations."})
                plan_category.allocated_marks = item["allocated_marks"]
                plan_category.position = item["position"]
                plan_category.save(update_fields=["allocated_marks", "position"])
            else:
                PlanCategory.objects.create(assessment_plan=plan, assessment_category=categories[category_id], allocated_marks=item["allocated_marks"], position=item["position"])
        plan.revision += 1
        plan.save(update_fields=["revision", "updated_at"])
        term.assessment_revision += 1
        term.save(update_fields=["assessment_revision"])
        audit(request, "assessment.plan_categories_replaced", "assessment_plan", plan.pk, {"category_count": len(values), "revision": plan.revision})
        return Response({"data": _plan_data(plan)})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def activate_assessment_plan(request, plan_id):
    require_role(request, {"administrator"})
    action = RevisionActionWrite(data=request.data)
    action.is_valid(raise_exception=True)
    plan = _get_plan(plan_id)
    with transaction.atomic():
        term = Term.objects.select_for_update().get(pk=plan.term_id)
        plan = AssessmentPlan.objects.select_for_update().get(pk=plan.pk)
        reserved = replay_idempotency(request, request.path, {"plan_id": plan.pk, "body": action.validated_data, "if_match": request.headers.get("If-Match")})
        if isinstance(reserved, Response):
            return reserved
        key, digest = reserved
        check_revision(request, plan)
        if plan.state != "draft":
            raise Conflict("assessment_plan_state_conflict", "Only a draft plan can be activated.")
        categories = list(plan.categories.select_related("assessment_category"))
        total = sum((row.allocated_marks for row in categories), Decimal("0.00"))
        if not categories or total != plan.total_mark:
            raise ValidationError({"categories": "At least one category is required and allocations must sum exactly to the plan total."})
        if any(not row.assessment_category.is_active for row in categories):
            raise ValidationError({"categories": "All plan categories must be active when the plan is activated."})
        plan.state = "active"
        plan.revision += 1
        plan.full_clean()
        plan.save(update_fields=["state", "revision", "updated_at"])
        term.assessment_revision += 1
        term.save(update_fields=["assessment_revision"])
        audit(request, "assessment.plan_activated", "assessment_plan", plan.pk, {"revision": plan.revision})
        body = {"data": _plan_data(plan)}
        replay = record_idempotency(request, request.path, key, digest, body, 200)
        return replay or Response(body)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def offering_assessment_items(request, offering_id):
    offering_id = _id(offering_id, "offering_id")
    try:
        offering = ModuleOffering.objects.select_related("term", "curriculum_module__module").get(pk=offering_id)
    except ModuleOffering.DoesNotExist:
        raise NotFound("Module offering not found.") from None

    if request.method == "GET":
        role = require_role(request, {"administrator", "student_affairs", "lecturer", "student"})
        if role == "lecturer":
            plan = AssessmentPlan.objects.filter(term=offering.term, curriculum_module=offering.curriculum_module).first()
            if not plan or not lecturer_has_plan_scope(request.user, plan):
                raise NotFound("Offering assessment items not found.")
        if role == "student":
            if not offering.enrollments.filter(term_placement__student__user=request.user, membership_state="active").exists():
                raise NotFound("Offering assessment items not found.")
        query = _page_query(request)
        rows = AssessmentItem.objects.filter(module_offering=offering).select_related("assessment_plan", "plan_category__assessment_category", "module_offering")
        if role == "student":
            rows = rows.filter(state__in=["published", "closed"])
        search = query.get("search", "").strip()
        if search:
            rows = rows.filter(Q(item_code__icontains=search) | Q(item_name__icontains=search))
        return page_response(request, rows.order_by("item_code", "id"), _item_data, query["page"], query["page_size"])

    role = require_role(request, {"administrator", "lecturer"})
    require_offering_manage(request, offering.pk)
    serializer = AssessmentItemWrite(data=request.data)
    serializer.is_valid(raise_exception=True)
    values = serializer.validated_data
    with transaction.atomic():
        term = Term.objects.select_for_update().get(pk=offering.term_id)
        reserved = replay_idempotency(request, request.path, {"offering_id": offering.pk, "body": values})
        if isinstance(reserved, Response):
            return reserved
        key, digest = reserved
        offering = ModuleOffering.objects.select_for_update().get(pk=offering.pk)
        require_open(offering.pk)
        require_offering_manage(request, offering.pk)
        plan = AssessmentPlan.objects.select_for_update().filter(term=offering.term, curriculum_module=offering.curriculum_module).first()
        if not plan:
            raise NotFound("Assessment plan not found for this offering.")
        try:
            category = PlanCategory.objects.select_for_update().select_related("assessment_category").get(pk=_id(values["plan_category_id"], "plan_category_id"), assessment_plan=plan)
        except PlanCategory.DoesNotExist:
            raise ValidationError({"plan_category_id": "Choose a category from this offering's assessment plan."}) from None
        _validate_item_scope(plan, offering, category, values)
        if AssessmentItem.objects.filter(module_offering=offering, item_code=values["item_code"]).exists():
            raise Conflict("assessment_item_exists", "An item with this code already exists for the offering.")
        item = AssessmentItem(
            assessment_plan=plan, plan_category=category, module_offering=offering,
            item_code=values["item_code"], item_name=values["item_name"],
            distributed_mark=values["distributed_mark"], mode_code=values["mode_code"],
            opens_at=values.get("opens_at"), closes_at=values.get("closes_at"),
        )
        try:
            item.full_clean()
            item.save()
        except IntegrityError:
            raise Conflict("assessment_item_exists", "An item with this code already exists for the offering.") from None
        except DjangoValidationError as exc:
            raise ValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages) from None
        term.assessment_revision += 1
        term.save(update_fields=["assessment_revision"])
        audit(request, "assessment.item_created", "assessment_item", item.pk, {"offering_id": offering.pk, "item_code": item.item_code})
        body = {"data": _item_data(item)}
        replay = record_idempotency(request, request.path, key, digest, body, 201)
        return replay or Response(body, status=201)


@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticated])
def assessment_item_detail(request, item_id):
    item = _get_item(item_id)
    role = require_role(request, {"administrator", "student_affairs", "lecturer", "student"} if request.method == "GET" else {"administrator", "lecturer"})
    if request.method == "GET":
        if role == "student":
            if item.state not in {"published", "closed"} or not item.module_offering.enrollments.filter(term_placement__student__user=request.user, membership_state="active").exists():
                raise NotFound("Assessment item not found.")
        elif role == "lecturer":
            if not lecturer_has_plan_scope(request.user, item.assessment_plan):
                raise NotFound("Assessment item not found.")
        return Response({"data": _item_data(item)})

    require_offering_manage(request, item.module_offering_id)
    serializer = AssessmentItemWrite(data=request.data)
    serializer.is_valid(raise_exception=True)
    values = serializer.validated_data
    with transaction.atomic():
        term = Term.objects.select_for_update().get(pk=item.assessment_plan.term_id)
        item = AssessmentItem.objects.select_for_update().select_related("assessment_plan", "module_offering").get(pk=item.pk)
        require_offering_manage(request, item.module_offering_id)
        require_open(item.module_offering_id)
        check_revision(request, item)
        if item.state != "draft":
            raise Conflict("assessment_item_not_draft", "Only draft assessment items can be updated.")
        category = PlanCategory.objects.select_for_update().select_related("assessment_category").filter(pk=_id(values["plan_category_id"], "plan_category_id"), assessment_plan=item.assessment_plan).first()
        if not category:
            raise ValidationError({"plan_category_id": "Choose a category from this assessment plan."})
        _validate_item_scope(item.assessment_plan, item.module_offering, category, {**values, "item_id": item.pk})
        item.plan_category = category
        item.item_code = values["item_code"]
        item.item_name = values["item_name"]
        item.distributed_mark = values["distributed_mark"]
        item.mode_code = values["mode_code"]
        item.opens_at = values.get("opens_at")
        item.closes_at = values.get("closes_at")
        item.revision += 1
        try:
            item.full_clean()
            item.save()
        except DjangoValidationError as exc:
            raise ValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages) from None
        term.assessment_revision += 1
        term.save(update_fields=["assessment_revision"])
        audit(request, "assessment.item_updated", "assessment_item", item.pk, {"revision": item.revision})
        return Response({"data": _item_data(item)})


def _transition_item(request, item_id, target_state, action):
    require_role(request, {"administrator", "lecturer"})
    action_serializer = RevisionActionWrite(data=request.data)
    action_serializer.is_valid(raise_exception=True)
    item = _get_item(item_id)
    require_offering_manage(request, item.module_offering_id)
    with transaction.atomic():
        term = Term.objects.select_for_update().get(pk=item.assessment_plan.term_id)
        item = AssessmentItem.objects.select_for_update().select_related("assessment_plan", "module_offering").get(pk=item.pk)
        require_offering_manage(request, item.module_offering_id)
        reserved = replay_idempotency(request, request.path, {"item_id": item.pk, "target_state": target_state, "body": action_serializer.validated_data, "if_match": request.headers.get("If-Match")})
        if isinstance(reserved, Response):
            return reserved
        key, digest = reserved
        require_open(item.module_offering_id)
        check_revision(request, item)
        if target_state == "published":
            if item.state != "draft":
                raise Conflict("assessment_item_state_conflict", "Only a draft item can be published.")
            if item.assessment_plan.state != "active":
                raise Conflict("assessment_plan_inactive", "Activate the shared plan before publishing its items.")
            _validate_item_scope(item.assessment_plan, item.module_offering, item.plan_category, {
                "item_code": item.item_code, "item_name": item.item_name,
                "distributed_mark": item.distributed_mark, "mode_code": item.mode_code,
                "opens_at": item.opens_at, "closes_at": item.closes_at, "item_id": item.pk,
            })
        elif target_state == "cancelled":
            if item.marks.exists() or item.submissions.exists() or item.student_extensions.exists():
                raise Conflict("protected_item", "Items with assessment evidence cannot be cancelled.")
            if item.state not in {"draft", "published"}:
                raise Conflict("assessment_item_state_conflict", "Only a draft or published item can be cancelled.")
        item.state = target_state
        item.revision += 1
        item.save(update_fields=["state", "revision", "updated_at"])
        term.assessment_revision += 1
        term.save(update_fields=["assessment_revision"])
        audit(request, action, "assessment_item", item.pk, {"state": target_state, "reason": action_serializer.validated_data.get("reason")})
        body = {"data": _item_data(item)}
        replay = record_idempotency(request, request.path, key, digest, body, 200)
        return replay or Response(body)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def publish_assessment_item(request, item_id):
    return _transition_item(request, item_id, "published", "assessment.item_published")


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def cancel_assessment_item(request, item_id):
    return _transition_item(request, item_id, "cancelled", "assessment.item_cancelled")
