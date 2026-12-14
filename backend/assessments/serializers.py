import re
from decimal import Decimal
from typing import Any, cast

from django.db import transaction
from django.db.models import Model, QuerySet
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import NotFound

from accounts.models import User
from common.api import StrictCatalogSerializer, StrictRequestSerializer
from teaching.models import ModuleOffering

from .models import AssessmentCategory, AssessmentItem, AssessmentPlan
from .services import lock_plan, require_draft, start_plan, validate_item


class MarkAllocation(serializers.DecimalField):
    def __init__(self, *, allow_zero: bool = False, allow_null: bool = False) -> None:
        super().__init__(
            max_digits=12,
            decimal_places=4,
            min_value=Decimal("0") if allow_zero else Decimal("0.0001"),
            allow_null=allow_null,
        )

    def to_internal_value(self, data: Any) -> Decimal:
        if not isinstance(data, str) or not re.fullmatch(r"[0-9]{1,8}(\.[0-9]{1,4})?", data):
            raise serializers.ValidationError(
                "Enter a decimal string with up to four decimal places."
            )
        return super().to_internal_value(data)


class AssessmentDateTime(serializers.DateTimeField):
    def to_internal_value(self, value: Any) -> Any:
        if not isinstance(value, str) or not re.search(r"(Z|[+-]\d{2}:\d{2})$", value):
            raise serializers.ValidationError(
                "Enter an ISO 8601 date and time with an explicit offset."
            )
        return super().to_internal_value(value)


class AssignedRelation[M: Model](serializers.PrimaryKeyRelatedField[M]):
    def __init__(self, queryset: QuerySet[M], assignment: str, source: str) -> None:
        super().__init__(queryset=queryset, source=source, pk_field=serializers.UUIDField())
        self.assignment = assignment

    def get_queryset(self) -> QuerySet[M] | None:
        queryset = super().get_queryset()
        if queryset is None:
            return None
        return queryset.filter(**{self.assignment: self.context["request"].user})

    def to_internal_value(self, data: Any) -> M:
        try:
            return super().to_internal_value(data)
        except serializers.ValidationError as exc:
            if exc.get_codes() == ["does_not_exist"]:
                raise NotFound() from exc
            raise


class LecturerSerializer[M: Model](StrictCatalogSerializer[M]):
    @property
    def actor(self) -> User:
        return cast(User, self.context["request"].user)


class PlanSerializer(LecturerSerializer[AssessmentPlan]):
    module_offering_id = AssignedRelation(
        ModuleOffering.objects.all(), "teaching_assignment__lecturer", "module_offering"
    )
    allocated_mark = MarkAllocation()
    immutable = ("module_offering_id",)

    class Meta:
        model = AssessmentPlan
        fields = ("id", "module_offering_id", "allocated_mark", "state", "revision")
        read_only_fields = ("state", "revision")

    def create(self, validated_data: dict[str, Any]) -> AssessmentPlan:
        return start_plan(
            validated_data["module_offering"], validated_data["allocated_mark"], self.actor
        )

    @transaction.atomic
    def update(self, instance: AssessmentPlan, validated_data: dict[str, Any]) -> AssessmentPlan:
        instance = lock_plan(instance, self.actor)
        require_draft(instance)
        return super().update(instance, validated_data)


class CategorySerializer(LecturerSerializer[AssessmentCategory]):
    assessment_plan_id = AssignedRelation(
        AssessmentPlan.objects.all(),
        "module_offering__teaching_assignment__lecturer",
        "assessment_plan",
    )
    allocated_mark = MarkAllocation()
    immutable = ("assessment_plan_id",)

    class Meta:
        model = AssessmentCategory
        fields = ("id", "assessment_plan_id", "title", "allocated_mark")

    @transaction.atomic
    def create(self, validated_data: dict[str, Any]) -> AssessmentCategory:
        require_draft(lock_plan(validated_data["assessment_plan"], self.actor))
        return super().create(validated_data)

    @transaction.atomic
    def update(
        self, instance: AssessmentCategory, validated_data: dict[str, Any]
    ) -> AssessmentCategory:
        require_draft(lock_plan(instance.assessment_plan, self.actor))
        instance = AssessmentCategory.objects.get(pk=instance.pk)
        return super().update(instance, validated_data)


class ItemSerializer(LecturerSerializer[AssessmentItem]):
    category_id = AssignedRelation(
        AssessmentCategory.objects.all(),
        "assessment_plan__module_offering__teaching_assignment__lecturer",
        "category",
    )
    instructions = serializers.CharField(max_length=10000, required=False, allow_blank=True)
    raw_max_mark = MarkAllocation()
    allocated_mark = MarkAllocation()
    starts_at = AssessmentDateTime()
    ends_at = AssessmentDateTime()
    submission_types = serializers.ListField(
        child=serializers.ChoiceField(choices=("FILE", "TEXT", "LINK")), max_length=3
    )
    state = serializers.SerializerMethodField()
    immutable = ("category_id",)

    class Meta:
        model = AssessmentItem
        fields: tuple[str, ...] = (
            "id",
            "category_id",
            "title",
            "description",
            "instructions",
            "delivery_mode",
            "submission_types",
            "raw_max_mark",
            "allocated_mark",
            "starts_at",
            "ends_at",
            "state",
        )

    def get_state(self, instance: AssessmentItem) -> AssessmentItem.State:
        return instance.state_at(timezone.now())

    def validate_submission_types(self, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise serializers.ValidationError("Select each submission type at most once.")
        return value

    @transaction.atomic
    def create(self, validated_data: dict[str, Any]) -> AssessmentItem:
        plan = lock_plan(validated_data["category"].assessment_plan, self.actor)
        require_draft(plan)
        validate_item(validated_data, plan, None)
        return super().create(validated_data)

    @transaction.atomic
    def update(self, instance: AssessmentItem, validated_data: dict[str, Any]) -> AssessmentItem:
        plan = lock_plan(instance.category.assessment_plan, self.actor)
        require_draft(plan)
        instance = AssessmentItem.objects.get(pk=instance.pk)
        validate_item(validated_data, plan, instance)
        return super().update(instance, validated_data)


class ReasonSerializer(StrictRequestSerializer):
    reason = serializers.CharField(max_length=500)


class EmptyActionSerializer(StrictRequestSerializer):
    pass
