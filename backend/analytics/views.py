import re
from decimal import Decimal
from typing import Any
from uuid import UUID

from django.db.models import Q, QuerySet
from django.shortcuts import get_object_or_404
from rest_framework import generics, serializers
from rest_framework.request import Request
from rest_framework.response import Response

from academics.models import AcademicPeriod
from accounts.models import User
from common.api import StrictCatalogSerializer, save_catalog
from enrollments.models import SemesterEnrollment
from enrollments.serializers import SemesterEnrollmentSerializer
from results.models import ResultSheet
from submissions.views import SubmissionScope
from teaching.cohorts import filter_cohort
from teaching.models import ModuleEnrollment, ModuleOffering

from .models import PerformanceTarget
from .services import module_analytics, module_progress


def own_modules(actor: User) -> QuerySet[ModuleEnrollment]:
    return ModuleEnrollment.objects.filter(semester_enrollment__student=actor).select_related(
        "module_offering__module",
        "module_offering__academic_period__academic_year",
        "semester_enrollment",
    )


class OwnEnrollments(SubmissionScope[SemesterEnrollment], generics.ListAPIView[SemesterEnrollment]):
    read_roles = (User.Role.STUDENT,)
    serializer_class = SemesterEnrollmentSerializer

    def get_queryset(self) -> QuerySet[SemesterEnrollment]:
        return SemesterEnrollment.objects.filter(student=self.actor).order_by(
            "-academic_period__starts_at", "pk"
        )


class OwnProgress(SubmissionScope[ModuleEnrollment]):
    read_roles = (User.Role.STUDENT,)

    def get(self, request: Request) -> Response:
        id = serializers.UUIDField().run_validation(request.query_params.get("module_offering_id"))
        enrollment = get_object_or_404(own_modules(self.actor), module_offering_id=id)
        return Response(module_progress(enrollment))


class AcademicHistory(SubmissionScope[ModuleEnrollment]):
    read_roles = (User.Role.STUDENT,)

    def get(self, request: Request) -> Response:
        page = self.paginate_queryset(
            own_modules(self.actor).order_by(
                "-module_offering__academic_period__starts_at",
                "module_offering__module__code",
                "pk",
            )
        )
        if page is None:
            raise RuntimeError("Academic history requires pagination.")
        return self.get_paginated_response(
            [
                {
                    "academic_period_id": str(entry.module_offering.academic_period_id),
                    "module_offering_id": str(entry.module_offering_id),
                    "offering_label": str(entry.module_offering),
                    "period_label": str(entry.module_offering.academic_period),
                    "section": entry.semester_enrollment.section,
                    "program_code": entry.semester_enrollment.program_code,
                    "progress": module_progress(entry),
                }
                for entry in page
            ]
        )


class ClassAnalytics(SubmissionScope[ModuleOffering]):
    read_roles = (User.Role.LECTURER, User.Role.STUDENT_AFFAIRS)

    def get(self, request: Request, id: UUID) -> Response:
        queryset = ModuleOffering.objects.select_related("module")
        if self.actor.role == User.Role.LECTURER:
            queryset = queryset.filter(teaching_assignment__lecturer=self.actor)
        offering = get_object_or_404(queryset, pk=id)
        return Response(module_analytics(offering))


class PeriodAnalytics(SubmissionScope[ModuleOffering]):
    read_roles = (User.Role.STUDENT_AFFAIRS,)

    def get(self, request: Request, id: UUID) -> Response:
        period = get_object_or_404(AcademicPeriod.objects.select_related("academic_year"), pk=id)
        offerings = filter_cohort(
            ModuleOffering.objects.filter(academic_period=period), request.query_params
        )
        search = serializers.CharField(max_length=150, allow_blank=True).run_validation(
            request.query_params.get("search", "")
        )
        filtered = offerings.filter(
            Q(module__code__icontains=search) | Q(module__title__icontains=search)
        )
        page = self.paginate_queryset(
            filtered.select_related(
                "module", "academic_period__academic_year", "teaching_assignment", "resultsheet"
            ).order_by("module__semester", "module__code", "pk")
        )
        if page is None:
            raise RuntimeError("Academic term analytics require pagination.")
        response = self.get_paginated_response(
            [
                {
                    "analytics": module_analytics(offering),
                    "module_code": offering.module.code,
                    "program_code": offering.program_code,
                    "section": offering.section,
                    "semester": offering.module.semester,
                    "lecturer_assigned": hasattr(offering, "teaching_assignment"),
                    "result_status": (
                        offering.resultsheet.status if hasattr(offering, "resultsheet") else None
                    ),
                }
                for offering in page
            ]
        )
        response.data.update(
            {
                "academic_period_id": str(period.pk),
                "period_label": str(period),
                "enrolled_student_count": filter_cohort(
                    SemesterEnrollment.objects.filter(academic_period=period), request.query_params
                ).count(),
                "offering_count": offerings.count(),
                "assigned_offering_count": offerings.filter(
                    teaching_assignment__isnull=False
                ).count(),
                "locked_offering_count": offerings.filter(
                    resultsheet__status=ResultSheet.State.LOCKED
                ).count(),
            }
        )
        return response


class PercentageField(serializers.DecimalField):
    def __init__(self) -> None:
        super().__init__(
            max_digits=5, decimal_places=2, min_value=Decimal(0), max_value=Decimal(100)
        )

    def to_internal_value(self, value: Any) -> Decimal:
        if not isinstance(value, str) or not re.fullmatch(r"\d{1,3}(\.\d{1,2})?", value):
            raise serializers.ValidationError("Enter a percentage decimal string from 0 to 100.")
        return super().to_internal_value(value)


class TargetSerializer(StrictCatalogSerializer[PerformanceTarget]):
    immutable = ("module_offering_id",)
    module_offering_id = serializers.UUIDField()
    target_percentage = PercentageField()

    class Meta:
        model = PerformanceTarget
        fields = ("id", "module_offering_id", "target_percentage")

    def create(self, validated_data: dict[str, Any]) -> PerformanceTarget:
        actor = self.context["request"].user
        get_object_or_404(
            own_modules(actor), module_offering_id=validated_data["module_offering_id"]
        )
        return PerformanceTarget.objects.create(student=actor, **validated_data)


class TargetScope(SubmissionScope[PerformanceTarget]):
    read_roles = write_roles = (User.Role.STUDENT,)
    serializer_class = TargetSerializer

    def get_queryset(self) -> QuerySet[PerformanceTarget]:
        return PerformanceTarget.objects.filter(student=self.actor).order_by(
            "module_offering_id", "pk"
        )

    def perform_create(self, serializer: serializers.BaseSerializer[Any]) -> None:
        save_catalog(serializer)


class TargetList(TargetScope, generics.ListCreateAPIView[PerformanceTarget]):
    pass


class TargetDetail(TargetScope, generics.RetrieveUpdateAPIView[PerformanceTarget]):
    http_method_names = ["get", "patch", "head", "options"]
