from typing import Any

from django.db import transaction
from rest_framework import serializers

from academics.models import AcademicPeriod
from accounts.models import User
from common.api import StrictCatalogSerializer
from curriculum.models import Module, ModuleProgram
from enrollments.models import SemesterEnrollment
from teaching.cohorts import SectionField

from .models import ModuleEnrollment, ModuleOffering, TeachingAssignment
from .services import assert_assignable, check_mode, create_offering


class ModuleOfferingSerializer(StrictCatalogSerializer[ModuleOffering]):
    immutable = ("academic_period_id", "module_id", "program_code", "section")
    program_code = serializers.ChoiceField(choices=ModuleProgram.choices, required=False)
    section = SectionField(required=False)
    academic_period_id = serializers.PrimaryKeyRelatedField(
        source="academic_period", queryset=AcademicPeriod.objects.all()
    )
    module_id = serializers.PrimaryKeyRelatedField(source="module", queryset=Module.objects.all())
    label: Any = serializers.SerializerMethodField()
    module_code = serializers.CharField(source="module.code", read_only=True)

    class Meta:
        model = ModuleOffering
        fields = [
            "id",
            "academic_period_id",
            "module_id",
            "label",
            "module_code",
            "program_code",
            "section",
        ]

    def get_label(self, instance: ModuleOffering) -> str:
        return str(instance)

    def create(self, validated_data: dict[str, Any]) -> ModuleOffering:
        return create_offering(
            period=validated_data["academic_period"],
            module=validated_data["module"],
            program_code=validated_data.get("program_code"),
            section=validated_data.get("section", ""),
        )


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
        offering = self.lock_scope(validated_data["module_offering"])
        assert_assignable(offering)
        return super().create(validated_data)

    def lock_scope(self, candidate: ModuleOffering) -> ModuleOffering:
        period = AcademicPeriod.objects.select_for_update().get(pk=candidate.academic_period_id)
        offering = (
            ModuleOffering.objects.select_for_update().select_related("module").get(pk=candidate.pk)
        )
        check_mode(period, offering.module.semester, offering.program_code, offering.section)
        return offering

    @transaction.atomic
    def update(
        self, instance: TeachingAssignment, validated_data: dict[str, Any]
    ) -> TeachingAssignment:
        offering = self.lock_scope(instance.module_offering)
        instance = TeachingAssignment.objects.select_for_update().get(pk=instance.pk)
        if validated_data.get("lecturer") != instance.lecturer:
            assert_assignable(offering)
        return super().update(instance, validated_data)


class ModuleEnrollmentSerializer(StrictCatalogSerializer[ModuleEnrollment]):
    module_offering_id = serializers.PrimaryKeyRelatedField(
        source="module_offering", queryset=ModuleOffering.objects.all()
    )
    semester_enrollment_id = serializers.PrimaryKeyRelatedField(
        source="semester_enrollment", queryset=SemesterEnrollment.objects.all()
    )
    student_name = serializers.SerializerMethodField()
    program_code = serializers.CharField(source="semester_enrollment.program_code", read_only=True)
    section = serializers.CharField(source="semester_enrollment.section", read_only=True)
    roll_number = serializers.CharField(source="semester_enrollment.roll_number", read_only=True)

    class Meta:
        model = ModuleEnrollment
        fields = [
            "id",
            "module_offering_id",
            "semester_enrollment_id",
            "student_name",
            "roll_number",
            "section",
            "program_code",
        ]

    def get_student_name(self, instance: ModuleEnrollment) -> str:
        student = instance.semester_enrollment.student
        return student.get_full_name() or student.username
