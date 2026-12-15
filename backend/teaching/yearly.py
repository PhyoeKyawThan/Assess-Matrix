from typing import Any

from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework import generics, serializers
from rest_framework.request import Request
from rest_framework.response import Response

from academics.models import AcademicPeriod, AcademicYear
from accounts.models import User
from assessments.models import AssessmentPlan
from common.api import CatalogPagination, RoleScope, StrictRequestSerializer
from curriculum.models import CurriculumSemester, Module
from results.models import ResultSheet

from .models import AcademicYearLecturer, ModuleOffering, TeachingAssignment


def lecturer_label(lecturer: User) -> str:
    name = lecturer.get_full_name()
    return f"{name} ({lecturer.username})" if name else lecturer.username


class YearLecturerSearch(serializers.Serializer[Any]):
    search = serializers.CharField(max_length=150, allow_blank=True, required=False)
    curriculum_semester_id = serializers.PrimaryKeyRelatedField(
        queryset=CurriculumSemester.objects.all(), required=False
    )


class YearLecturerInput(StrictRequestSerializer):
    module_id = serializers.PrimaryKeyRelatedField(source="module", queryset=Module.objects.all())
    lecturer_id = serializers.PrimaryKeyRelatedField(
        source="lecturer", queryset=User.objects.filter(role=User.Role.LECTURER, is_active=True)
    )


@transaction.atomic
def assign_year_lecturer(year: AcademicYear, module: Module, lecturer: User) -> dict[str, Any]:
    Module.objects.select_for_update().get(pk=module.pk)
    lecturer = User.objects.select_for_update().get(pk=lecturer.pk)
    if not lecturer.is_active or lecturer.role != User.Role.LECTURER:
        raise serializers.ValidationError({"lecturer_id": "Select an active lecturer."})
    yearly, _ = AcademicYearLecturer.objects.update_or_create(
        academic_year=year, module=module, defaults={"lecturer": lecturer}
    )
    periods = dict(AcademicPeriod.objects.filter(academic_year=year).values_list("pk", "ends_at"))
    offerings = list(
        ModuleOffering.objects.select_for_update()
        .filter(academic_period_id__in=periods, module=module)
        .order_by("pk")
    )
    ids = [offering.pk for offering in offerings]
    assignments = {
        row.module_offering_id: row
        for row in TeachingAssignment.objects.filter(module_offering_id__in=ids)
    }
    protected = set(
        AssessmentPlan.objects.filter(module_offering_id__in=ids).values_list(
            "module_offering_id", flat=True
        )
    )
    protected.update(
        ResultSheet.objects.filter(module_offering_id__in=ids).values_list(
            "module_offering_id", flat=True
        )
    )
    now = timezone.now()
    created = []
    replaced = []
    preserved = 0
    for offering in offerings:
        existing = assignments.get(offering.pk)
        if (
            periods[offering.academic_period_id] <= now
            or offering.pk in protected
            or (existing and existing.yearly_assignment_id != yearly.pk)
        ):
            preserved += 1
        elif existing is None:
            created.append(
                TeachingAssignment(
                    module_offering=offering, lecturer=lecturer, yearly_assignment=yearly
                )
            )
        elif existing.lecturer_id != lecturer.pk:
            existing.lecturer = lecturer
            replaced.append(existing)
    TeachingAssignment.objects.bulk_create(created)
    TeachingAssignment.objects.bulk_update(replaced, ["lecturer"])
    return {
        "module_id": str(module.pk),
        "lecturer_id": str(lecturer.pk),
        "lecturer_label": lecturer_label(lecturer),
        "updated_offerings": len(created) + len(replaced),
        "preserved_offerings": preserved,
    }


@method_decorator(never_cache, name="dispatch")
class AcademicYearModuleLecturers(generics.GenericAPIView[Module]):
    permission_classes = [RoleScope]
    read_roles = write_roles = (User.Role.ADMIN,)
    pagination_class = CatalogPagination

    def get(self, request: Request, pk: str) -> Response:
        year = get_object_or_404(AcademicYear, pk=pk)
        query = YearLecturerSearch(data=request.query_params)
        query.is_valid(raise_exception=True)
        search = query.validated_data.get("search", "")
        modules = Module.objects.filter(
            Q(code__icontains=search) | Q(title__icontains=search)
        ).order_by("code", "pk")
        semester = query.validated_data.get("curriculum_semester_id")
        if semester is not None:
            modules = modules.filter(curriculum_mappings__curriculum_semester=semester)
        page = self.paginate_queryset(modules)
        if page is None:
            raise RuntimeError("Academic year module lecturers require pagination.")
        assigned = {
            row.module_id: row.lecturer
            for row in AcademicYearLecturer.objects.filter(
                academic_year=year, module_id__in=[module.pk for module in page]
            ).select_related("lecturer")
        }
        return self.get_paginated_response(
            [
                {
                    "module_id": str(module.pk),
                    "code": module.code,
                    "title": module.title,
                    "lecturer_id": str(assigned[module.pk].pk) if module.pk in assigned else None,
                    "lecturer_label": lecturer_label(assigned[module.pk])
                    if module.pk in assigned
                    else None,
                }
                for module in page
            ]
        )

    def post(self, request: Request, pk: str) -> Response:
        year = get_object_or_404(AcademicYear, pk=pk)
        data = YearLecturerInput(data=request.data)
        data.is_valid(raise_exception=True)
        return Response(assign_year_lecturer(year, **data.validated_data))
