from typing import Any

from rest_framework import serializers

from academics.models import AcademicPeriod
from accounts.models import User
from common.api import StrictCatalogSerializer, StrictRequestSerializer
from curriculum.models import ModuleProgram
from teaching.cohorts import SectionField

from .models import ProgressionDecision, SemesterEnrollment
from .services import place_student


class StudentOptionSearch(serializers.Serializer[Any]):
    search = serializers.CharField(max_length=301)


class StudentOptionSerializer(serializers.ModelSerializer[User]):
    name = serializers.CharField(source="get_full_name", read_only=True)

    class Meta:
        model = User
        fields = ["id", "username", "name"]


class SemesterEnrollmentSerializer(StrictCatalogSerializer[SemesterEnrollment]):
    student_id = serializers.PrimaryKeyRelatedField(
        source="student", queryset=User.objects.filter(role=User.Role.STUDENT, is_active=True)
    )
    academic_period_id = serializers.PrimaryKeyRelatedField(
        source="academic_period", queryset=AcademicPeriod.objects.all()
    )
    section = SectionField(required=False)
    program_code = serializers.ChoiceField(choices=ModuleProgram.choices)
    semester = serializers.IntegerField(min_value=1, max_value=10)

    class Meta:
        model = SemesterEnrollment
        fields = [
            "id",
            "student_id",
            "academic_period_id",
            "program_code",
            "semester",
            "roll_number",
            "section",
        ]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        program = attrs.get("program_code", getattr(self.instance, "program_code", None))
        semester = attrs.get("semester", getattr(self.instance, "semester", None))
        if semester is None or (semester <= 2) != (program == ModuleProgram.CST):
            raise serializers.ValidationError(
                {"program_code": "CST is for semesters 1 and 2; CS or CT from semester 3."}
            )
        return attrs

    def create(self, validated_data: dict[str, Any]) -> SemesterEnrollment:
        return place_student(**validated_data)


class BulkEnrollmentSerializer(StrictRequestSerializer):
    enrollments: serializers.ListSerializer[SemesterEnrollment] = serializers.ListSerializer(
        child=SemesterEnrollmentSerializer(), min_length=1, max_length=100
    )


class EnrollmentDirectorySerializer(SemesterEnrollmentSerializer):
    username = serializers.CharField(source="student.username", read_only=True)
    student_name = serializers.CharField(source="student.get_full_name", read_only=True)
    academic_year = serializers.CharField(
        source="academic_period.academic_year.name", read_only=True
    )
    term = serializers.IntegerField(source="academic_period.term", read_only=True)

    class Meta(SemesterEnrollmentSerializer.Meta):
        fields = [
            *SemesterEnrollmentSerializer.Meta.fields,
            "username",
            "student_name",
            "academic_year",
            "term",
        ]


class ProgressionDecisionSerializer(StrictCatalogSerializer[ProgressionDecision]):
    semester_enrollment_id = serializers.PrimaryKeyRelatedField(
        source="semester_enrollment", queryset=SemesterEnrollment.objects.all()
    )

    class Meta:
        model = ProgressionDecision
        fields = ["id", "semester_enrollment_id", "eligible", "reason"]


class SectionCorrection(StrictRequestSerializer):
    section = SectionField()
    expected_section = SectionField()


class ProgressionApplySerializer(StrictRequestSerializer):
    target_section = SectionField(required=False)
    target_period_id = serializers.PrimaryKeyRelatedField(
        source="target_period", queryset=AcademicPeriod.objects.all()
    )
    target_program_code = serializers.ChoiceField(choices=ModuleProgram.choices, required=False)
    roll_number = serializers.CharField(max_length=32)
