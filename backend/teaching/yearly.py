from typing import Any

from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework import generics, serializers
from rest_framework.request import Request
from rest_framework.response import Response

from academics.models import AcademicPeriod
from accounts.models import User
from common.api import CatalogPagination, RoleScope, StrictRequestSerializer
from curriculum.models import Module

from .models import ModuleOffering, TeachingAssignment
from .services import create_delivery_offering


def lecturer_label(lecturer: User) -> str:
    name = lecturer.get_full_name()
    return f"{name} ({lecturer.username})" if name else lecturer.username


class ModuleAssignmentSearch(serializers.Serializer[Any]):
    search = serializers.CharField(max_length=150, allow_blank=True, required=False)
    semester = serializers.IntegerField(min_value=1, max_value=10, required=False)


class ModuleAssignmentInput(StrictRequestSerializer):
    module_id = serializers.PrimaryKeyRelatedField(source="module", queryset=Module.objects.all())
    lecturer_id = serializers.PrimaryKeyRelatedField(
        source="lecturer", queryset=User.objects.filter(role=User.Role.LECTURER, is_active=True)
    )


@transaction.atomic
def assign_module_lecturer(
    period: AcademicPeriod, module: Module, lecturer: User
) -> dict[str, Any]:
    period = AcademicPeriod.objects.select_for_update().get(pk=period.pk)
    module = Module.objects.select_for_update().get(pk=module.pk)
    lecturer = User.objects.select_for_update().get(pk=lecturer.pk)
    if not lecturer.is_active or lecturer.role != User.Role.LECTURER:
        raise serializers.ValidationError({"lecturer_id": "Select an active lecturer."})
    offering = (
        ModuleOffering.objects.select_for_update()
        .filter(academic_period=period, module=module)
        .first()
    )
    if offering is None:
        offering = create_delivery_offering(period, module.pk)
    assignment, created = TeachingAssignment.objects.update_or_create(
        module_offering=offering,
        defaults={"lecturer": lecturer},
    )
    return {
        "module_id": str(module.pk),
        "lecturer_id": str(lecturer.pk),
        "lecturer_label": lecturer_label(lecturer),
        "module_offering_id": str(offering.pk),
        "assignment_id": str(assignment.pk),
        "created": created,
    }


@method_decorator(never_cache, name="dispatch")
class PeriodModuleAssignments(generics.GenericAPIView[Module]):
    permission_classes = [RoleScope]
    read_roles = write_roles = (User.Role.ADMIN,)
    pagination_class = CatalogPagination

    def get(self, request: Request, pk: str) -> Response:
        period = get_object_or_404(AcademicPeriod, pk=pk)
        query = ModuleAssignmentSearch(data=request.query_params)
        query.is_valid(raise_exception=True)
        search = query.validated_data.get("search", "")
        modules = Module.objects.filter(
            Q(code__icontains=search) | Q(title__icontains=search)
        ).order_by("code", "pk")
        if semester := query.validated_data.get("semester"):
            modules = modules.filter(semester=semester)
        page = self.paginate_queryset(modules)
        if page is None:
            raise RuntimeError("Academic term module assignments require pagination.")
        offerings = {
            row.module_id: row
            for row in ModuleOffering.objects.filter(
                academic_period=period, module_id__in=[module.pk for module in page]
            ).select_related("teaching_assignment__lecturer")
        }
        return self.get_paginated_response(
            [
                {
                    "module_id": str(module.pk),
                    "code": module.code,
                    "title": module.title,
                    "semester": module.semester,
                    "module_offering_id": str(offerings[module.pk].pk)
                    if module.pk in offerings
                    else None,
                    "lecturer_id": str(offerings[module.pk].teaching_assignment.lecturer_id)
                    if module.pk in offerings
                    and hasattr(offerings[module.pk], "teaching_assignment")
                    else None,
                    "lecturer_label": lecturer_label(
                        offerings[module.pk].teaching_assignment.lecturer
                    )
                    if module.pk in offerings
                    and hasattr(offerings[module.pk], "teaching_assignment")
                    else None,
                }
                for module in page
            ]
        )

    def post(self, request: Request, pk: str) -> Response:
        period = get_object_or_404(AcademicPeriod, pk=pk)
        data = ModuleAssignmentInput(data=request.data)
        data.is_valid(raise_exception=True)
        return Response(assign_module_lecturer(period, **data.validated_data))
