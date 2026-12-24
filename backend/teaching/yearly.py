from collections import defaultdict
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
from curriculum.models import Module, ModuleProgram
from enrollments.models import SemesterEnrollment

from .cohorts import CohortFilters, SectionField, normalize_section, offering_program
from .models import LEGACY, ModuleOffering, TeachingAssignment
from .services import assert_assignable, check_mode, create_delivery_offering


def lecturer_label(lecturer: User) -> str:
    name = lecturer.get_full_name()
    return f"{name} ({lecturer.username})" if name else lecturer.username


class ModuleAssignmentSearch(CohortFilters):
    search = serializers.CharField(max_length=150, allow_blank=True, required=False)
    semester = serializers.IntegerField(min_value=1, max_value=10, required=False)


class ModuleAssignmentInput(StrictRequestSerializer):
    lecturer_ids = serializers.ListField(
        child=serializers.UUIDField(), required=False, allow_empty=False
    )

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if ("lecturer" in attrs) == ("lecturer_ids" in attrs):
            raise serializers.ValidationError("Provide a lecturer or a team.")
        return attrs

    program_code = serializers.ChoiceField(choices=ModuleProgram.choices, required=False)
    section = SectionField(required=False)
    module_id = serializers.PrimaryKeyRelatedField(source="module", queryset=Module.objects.all())
    lecturer_id = serializers.PrimaryKeyRelatedField(
        source="lecturer",
        required=False,
        queryset=User.objects.filter(role=User.Role.LECTURER, is_active=True),
    )


@transaction.atomic
def assign_module_lecturer(
    period: AcademicPeriod,
    module: Module,
    lecturer: User | None = None,
    program_code: str | None = None,
    section: str = "",
    lecturer_ids: list[Any] | None = None,
) -> dict[str, Any]:
    period = AcademicPeriod.objects.select_for_update().get(pk=period.pk)
    module = Module.objects.select_for_update().get(pk=module.pk)
    ids = lecturer_ids or ([lecturer.pk] if lecturer else [])
    staff = {
        u.pk: u
        for u in User.objects.select_for_update()
        .filter(pk__in=ids, role=User.Role.LECTURER, is_active=True)
        .order_by("pk")
    }
    if not ids or len(staff) != len(ids):
        raise serializers.ValidationError({"lecturer_ids": "Select distinct active lecturers."})
    lecturer = staff[ids[0]]
    program = offering_program(module.semester, program_code)
    if program not in module.program_codes:
        raise serializers.ValidationError({"program_code": "This module is not mapped to this program."})
    section = normalize_section(section)
    check_mode(period, module.semester, program, section)
    offering = create_delivery_offering(
        period,
        module,
        program,
        section,
    )
    current = {a.lecturer_id: a for a in offering.teachers.all()}
    if lecturer_ids is None and len(current) > 1:
        raise serializers.ValidationError(
            {"lecturer_ids": "Specify the full teaching team for a shared offering."}
        )
    created = not current
    if current.keys() != staff.keys():
        assert_assignable(offering)
        if len(current) == len(ids) == 1:
            old = next(iter(current.values()))
            old.lecturer = lecturer
            old.save(update_fields=["lecturer"])
        else:
            offering.teachers.exclude(lecturer_id__in=ids).delete()
            TeachingAssignment.objects.bulk_create(
                [
                    TeachingAssignment(module_offering=offering, lecturer_id=k)
                    for k in ids
                    if k not in current
                ]
            )
    assignment = offering.teachers.get(lecturer=lecturer)
    return {
        "lecturer_ids": [str(k) for k in ids],
        "module_id": str(module.pk),
        "program_code": program,
        "section": section,
        "lecturer_id": str(lecturer.pk),
        "lecturer_label": ", ".join(lecturer_label(staff[k]) for k in ids),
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
        program = query.validated_data.get("program_code")
        section = query.validated_data.get("section")
        groups: dict[tuple[int, str], set[str]] = defaultdict(set)
        for stage, code, label in (
            SemesterEnrollment.objects.filter(academic_period=period)
            .values_list("semester", "program_code", "section")
            .distinct()
        ):
            groups[stage, code].add(label)
        offerings = {}
        empty: dict[tuple[int, str], set[str]] = defaultdict(set)
        for row in (
            ModuleOffering.objects.filter(academic_period=period)
            .select_related("module")
            .prefetch_related("teachers__lecturer")
        ):
            offerings[row.module_id, row.program_code, row.section] = row
            if row.teachers.all():
                groups[row.module.semester, row.program_code].add(row.section)
            else:
                empty[row.module.semester, row.program_code].add(row.section)
        # Include explicitly created offerings awaiting their first lecturer.
        # An empty remnant from a prior correction must not change the active mode.
        for key, labels in empty.items():
            active = groups[key]
            if not active:
                active.update(labels)
            else:
                split = "" not in active
                active.update(label for label in labels if bool(label) == split)

        # Paginate the offering rows, including missing assignments, not catalog modules.
        rows = []
        for module in modules:
            legacy = (module.pk, LEGACY, "") in offerings
            codes = [LEGACY] if legacy else sorted(module.program_codes)
            for code in codes:
                if program and program != code:
                    continue
                known = groups[module.semester, code]
                labels = known or {""}
                if section is not None:
                    if (legacy and section) or (
                        known and any(bool(section) != bool(x) for x in known)
                    ):
                        continue
                    labels = {section}
                for label in sorted(labels):
                    entry = offerings.get((module.pk, code, label))
                    team = list(entry.teachers.all()) if entry else []
                    assignment = team[0] if team else None
                    rows.append(
                        {
                            "module_id": str(module.pk),
                            "code": module.code,
                            "title": module.title,
                            "semester": module.semester,
                            "program_code": code,
                            "section": label,
                            "module_offering_id": str(entry.pk) if entry else None,
                            "lecturer_id": str(assignment.lecturer_id) if assignment else None,
                            "lecturer_ids": [str(a.lecturer_id) for a in team],
                            "lecturer_label": ", ".join(lecturer_label(a.lecturer) for a in team)
                            if assignment
                            else None,
                        }
                    )
        page = self.paginate_queryset(rows)
        if page is None:
            raise RuntimeError("Academic term module assignments require pagination.")
        return self.get_paginated_response(page)

    def post(self, request: Request, pk: str) -> Response:
        period = get_object_or_404(AcademicPeriod, pk=pk)
        data = ModuleAssignmentInput(data=request.data)
        data.is_valid(raise_exception=True)
        return Response(assign_module_lecturer(period, **data.validated_data))
