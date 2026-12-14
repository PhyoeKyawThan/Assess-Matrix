from typing import Any

from rest_framework import serializers

from academics.models import AcademicPeriod, Section
from accounts.models import User
from common.api import StrictCatalogSerializer, StrictRequestSerializer
from curriculum.models import CurriculumSemester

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
    curriculum_semester_id = serializers.PrimaryKeyRelatedField(
        source="curriculum_semester", queryset=CurriculumSemester.objects.all()
    )
    section_id = serializers.PrimaryKeyRelatedField(
        source="section", queryset=Section.objects.all()
    )

    class Meta:
        model = SemesterEnrollment
        fields = [
            "id",
            "student_id",
            "academic_period_id",
            "curriculum_semester_id",
            "section_id",
            "roll_number",
        ]

    def create(self, validated_data: dict[str, Any]) -> SemesterEnrollment:
        return place_student(**validated_data)


class BulkEnrollmentSerializer(StrictRequestSerializer):
    enrollments: serializers.ListSerializer[SemesterEnrollment] = serializers.ListSerializer(
        child=SemesterEnrollmentSerializer(), min_length=1, max_length=100
    )


class ProgressionDecisionSerializer(StrictCatalogSerializer[ProgressionDecision]):
    semester_enrollment_id = serializers.PrimaryKeyRelatedField(
        source="semester_enrollment", queryset=SemesterEnrollment.objects.all()
    )

    class Meta:
        model = ProgressionDecision
        fields = ["id", "semester_enrollment_id", "eligible", "reason"]


class ProgressionApplySerializer(StrictRequestSerializer):
    target_period_id = serializers.PrimaryKeyRelatedField(
        source="target_period", queryset=AcademicPeriod.objects.all()
    )
    target_stage_id = serializers.PrimaryKeyRelatedField(
        source="target_stage", queryset=CurriculumSemester.objects.all()
    )
    target_section_id = serializers.PrimaryKeyRelatedField(
        source="target_section", queryset=Section.objects.all()
    )
    roll_number = serializers.CharField(max_length=32)
