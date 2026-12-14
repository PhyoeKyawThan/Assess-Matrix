from typing import Any

from django.db import transaction
from rest_framework import serializers

from academics.models import AcademicPeriod, Section
from accounts.models import User
from common.api import StrictCatalogSerializer
from curriculum.models import Module
from enrollments.models import SemesterEnrollment

from .models import ModuleEnrollment, ModuleOffering, TeachingAssignment
from .services import change_offering_section, create_offering


class SectionIdsField(serializers.Field[Any, Any, Any, Any]):
    default_error_messages = {"count": "Select exactly one section.", "unknown": "Unknown section."}

    def to_internal_value(self, data: Any) -> Section:
        if not isinstance(data, list) or len(data) != 1:
            self.fail("count")
        try:
            return Section.objects.get(pk=serializers.UUIDField().run_validation(data[0]))
        except Section.DoesNotExist as exc:
            raise serializers.ValidationError(self.error_messages["unknown"]) from exc

    def to_representation(self, value: Section) -> list[str]:
        return [str(value.pk)]


class ModuleOfferingSerializer(StrictCatalogSerializer[ModuleOffering]):
    immutable = ("academic_period_id", "module_id")
    academic_period_id = serializers.PrimaryKeyRelatedField(
        source="academic_period", queryset=AcademicPeriod.objects.all()
    )
    module_id = serializers.PrimaryKeyRelatedField(source="module", queryset=Module.objects.all())
    section_ids = SectionIdsField(source="section")
    label: Any = serializers.SerializerMethodField()
    module_code = serializers.CharField(source="module.code", read_only=True)

    class Meta:
        model = ModuleOffering
        fields = ["id", "academic_period_id", "module_id", "section_ids", "label", "module_code"]

    def get_label(self, instance: ModuleOffering) -> str:
        return str(instance)

    def create(self, validated_data: dict[str, Any]) -> ModuleOffering:
        return create_offering(
            **{
                "period": validated_data["academic_period"],
                "module": validated_data["module"],
                "section": validated_data["section"],
            }
        )

    def update(self, instance: ModuleOffering, validated_data: dict[str, Any]) -> ModuleOffering:
        return change_offering_section(instance, validated_data["section"])


class TeachingAssignmentSerializer(StrictCatalogSerializer[TeachingAssignment]):
    immutable = ("module_offering_id",)
    module_offering_id = serializers.PrimaryKeyRelatedField(
        source="module_offering",
        queryset=ModuleOffering.objects.all(),
    )
    lecturer_id = serializers.PrimaryKeyRelatedField(
        source="lecturer", queryset=User.objects.filter(role=User.Role.LECTURER, is_active=True)
    )

    class Meta:
        model = TeachingAssignment
        fields = ["id", "module_offering_id", "lecturer_id"]

    @transaction.atomic
    def create(self, validated_data: dict[str, Any]) -> TeachingAssignment:
        ModuleOffering.objects.select_for_update().get(pk=validated_data["module_offering"].pk)
        return super().create(validated_data)

    @transaction.atomic
    def update(
        self, instance: TeachingAssignment, validated_data: dict[str, Any]
    ) -> TeachingAssignment:
        ModuleOffering.objects.select_for_update().get(pk=instance.module_offering_id)
        return super().update(instance, {**validated_data, "yearly_assignment": None})


class ModuleEnrollmentSerializer(StrictCatalogSerializer[ModuleEnrollment]):
    module_offering_id = serializers.PrimaryKeyRelatedField(
        source="module_offering", queryset=ModuleOffering.objects.all()
    )
    semester_enrollment_id = serializers.PrimaryKeyRelatedField(
        source="semester_enrollment", queryset=SemesterEnrollment.objects.all()
    )
    student_name = serializers.SerializerMethodField()
    roll_number = serializers.CharField(source="semester_enrollment.roll_number", read_only=True)

    class Meta:
        model = ModuleEnrollment
        fields = [
            "id",
            "module_offering_id",
            "semester_enrollment_id",
            "student_name",
            "roll_number",
        ]

    def get_student_name(self, instance: ModuleEnrollment) -> str:
        student = instance.semester_enrollment.student
        return student.get_full_name() or student.username
