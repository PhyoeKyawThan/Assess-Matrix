from typing import Any, cast

from django.db import IntegrityError, transaction
from django.db.models import Model, Q, QuerySet, Value
from django.db.models.functions import Concat
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework import generics, serializers
from rest_framework.exceptions import APIException, UnsupportedMediaType
from rest_framework.parsers import MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response

from academics.models import AcademicPeriod
from accounts.models import User
from common.api import CatalogPagination, RoleScope, StateConflict, save_catalog
from teaching.cohorts import filter_cohort

from .excel_import import MAX_IMPORT_BYTES, read_placement_rows
from .history import StaffSemesterHistorySerializer, history_placements
from .models import ProgressionDecision, SemesterEnrollment
from .serializers import (
    BulkEnrollmentSerializer,
    EnrollmentDirectorySerializer,
    ProgressionApplySerializer,
    ProgressionDecisionSerializer,
    SectionCorrection,
    SemesterEnrollmentSerializer,
    StudentOptionSearch,
    StudentOptionSerializer,
)
from .services import apply_progression, correct_section, place_student


class WorkbookTooLarge(APIException):
    status_code = 413
    default_detail = "Workbook must not exceed 5 MiB."
    default_code = "upload_too_large"


class StudentAffairsScope[M: Model](generics.GenericAPIView[M]):
    permission_classes = [RoleScope]
    read_roles: tuple[User.Role, ...] = (User.Role.STUDENT_AFFAIRS,)
    write_roles = read_roles
    pagination_class = CatalogPagination


class EnrollmentSearch(serializers.Serializer[Any]):
    search = serializers.CharField(max_length=301, allow_blank=True, required=False)


class EnrollmentDirectoryFilters(EnrollmentSearch):
    program_code = serializers.ChoiceField(choices=["CS", "CT", "CST"], required=False)
    semester = serializers.IntegerField(min_value=1, max_value=10, required=False)


def search_placements(
    rows: QuerySet[SemesterEnrollment], search: str
) -> QuerySet[SemesterEnrollment]:
    if not search:
        return rows
    return rows.alias(
        full_name=Concat("student__first_name", Value(" "), "student__last_name")
    ).filter(
        Q(full_name__icontains=search)
        | Q(student__username__icontains=search)
        | Q(roll_number__icontains=search)
    )


@method_decorator(never_cache, name="dispatch")
class EnrollmentList(
    StudentAffairsScope[SemesterEnrollment], generics.ListCreateAPIView[SemesterEnrollment]
):
    serializer_class = SemesterEnrollmentSerializer
    read_roles = (User.Role.ADMIN, User.Role.STUDENT_AFFAIRS)
    write_roles = read_roles

    def get_serializer_class(self) -> type[SemesterEnrollmentSerializer]:
        return (
            EnrollmentDirectorySerializer
            if self.request.method in ("GET", "HEAD")
            else (SemesterEnrollmentSerializer)
        )

    def get_queryset(self) -> QuerySet[SemesterEnrollment]:
        rows = SemesterEnrollment.objects.select_related(
            "student",
            "academic_period__academic_year",
        ).order_by("-academic_period__starts_at", "roll_number", "pk")
        for name in ("student_id", "academic_period_id"):
            if value := self.request.query_params.get(name):
                rows = rows.filter(**{name: serializers.UUIDField().run_validation(value)})
        query = EnrollmentDirectoryFilters(data=self.request.query_params)
        query.is_valid(raise_exception=True)
        filters = query.validated_data
        rows = filter_cohort(rows, self.request.query_params)
        if filters.get("semester"):
            rows = rows.filter(semester=filters["semester"])
        return search_placements(rows, filters.get("search", ""))

    def perform_create(self, serializer: serializers.BaseSerializer[Any]) -> None:
        save_catalog(serializer)


@method_decorator(never_cache, name="dispatch")
class StudentOptions(StudentAffairsScope[User], generics.ListAPIView[User]):
    serializer_class = StudentOptionSerializer
    active_only = True
    read_roles = (User.Role.ADMIN, User.Role.STUDENT_AFFAIRS)

    def get_queryset(self) -> QuerySet[User]:
        query = StudentOptionSearch(data=self.request.query_params)
        query.is_valid(raise_exception=True)
        search = query.validated_data["search"]
        students = User.objects.filter(role=User.Role.STUDENT)
        if self.active_only:
            students = students.filter(is_active=True)
        return (
            students.alias(full_name=Concat("first_name", Value(" "), "last_name"))
            .filter(Q(username__icontains=search) | Q(full_name__icontains=search))
            .order_by("username", "pk")
        )


class HistoryStudentOptions(StudentOptions):
    read_roles = (User.Role.ADMIN, User.Role.STUDENT_AFFAIRS)
    active_only = False


@method_decorator(never_cache, name="dispatch")
class StudentHistory(
    StudentAffairsScope[SemesterEnrollment], generics.ListAPIView[SemesterEnrollment]
):
    serializer_class = StaffSemesterHistorySerializer
    read_roles = (User.Role.ADMIN, User.Role.STUDENT_AFFAIRS)

    def get_queryset(self) -> QuerySet[SemesterEnrollment]:
        student = get_object_or_404(User, pk=self.kwargs["pk"], role=User.Role.STUDENT)
        return history_placements().filter(student=student)


class EnrollmentDetail(
    StudentAffairsScope[SemesterEnrollment], generics.RetrieveAPIView[SemesterEnrollment]
):
    serializer_class = SemesterEnrollmentSerializer
    queryset = SemesterEnrollment.objects.all()
    read_roles = (User.Role.ADMIN, User.Role.STUDENT_AFFAIRS)
    write_roles = read_roles

    def patch(self, request: Request, pk: str) -> Response:
        data = SectionCorrection(data=request.data)
        data.is_valid(raise_exception=True)
        placement = correct_section(self.get_object(), **data.validated_data)
        return Response(SemesterEnrollmentSerializer(placement).data)


class BulkEnrollment(StudentAffairsScope[SemesterEnrollment]):
    read_roles = (User.Role.ADMIN, User.Role.STUDENT_AFFAIRS)
    write_roles = read_roles

    def post(self, request: Request) -> Response:
        serializer = BulkEnrollmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        rows = serializer.validated_data["enrollments"]
        try:
            with transaction.atomic():
                # Serialize batches in the same period order as independent writes.
                list(
                    AcademicPeriod.objects.select_for_update()
                    .filter(pk__in={row["academic_period"].pk for row in rows})
                    .order_by("pk")
                )
                created = []
                for index, row in enumerate(rows):
                    try:
                        created.append(place_student(**row))
                    except serializers.ValidationError as exc:
                        raise serializers.ValidationError(
                            {"enrollments": {index: exc.detail}}
                        ) from exc
        except IntegrityError as exc:
            raise StateConflict(
                "A placement or roll number already exists. No rows were saved."
            ) from exc
        return Response(
            {
                "count": len(created),
                "next": None,
                "previous": None,
                "results": SemesterEnrollmentSerializer(created, many=True).data,
            },
            status=201,
        )


class ExcelEnrollmentImport(StudentAffairsScope[SemesterEnrollment]):
    parser_classes = [MultiPartParser]
    read_roles = (User.Role.ADMIN, User.Role.STUDENT_AFFAIRS)
    write_roles = read_roles

    def post(self, request: Request) -> Response:
        if not isinstance(request.data, dict):
            raise serializers.ValidationError("Provide multipart form fields.")
        allowed = {"academic_period_id", "file"}
        if extra := set(request.data.keys()) - allowed:
            raise serializers.ValidationError({name: "Field cannot be written." for name in extra})
        uploaded = request.FILES.get("file")
        if uploaded is None:
            raise serializers.ValidationError({"file": "Select an Excel workbook."})
        if uploaded.size is not None and uploaded.size > MAX_IMPORT_BYTES:
            raise WorkbookTooLarge()
        if not uploaded.name or not uploaded.name.lower().endswith((".xlsx", ".xls")):
            raise UnsupportedMediaType("Only .xlsx and .xls workbooks are supported.")

        # Resolve the academic period with the same UUID and permission behavior as placements.
        period_field = serializers.PrimaryKeyRelatedField(queryset=AcademicPeriod.objects.all())
        period = period_field.run_validation(request.data.get("academic_period_id"))

        rows = read_placement_rows(uploaded)
        accounts = User.objects.filter(
            role=User.Role.STUDENT, is_active=True, username__in=[row["username"] for row in rows]
        )
        accounts_by_username = {user.username.casefold(): user for user in accounts}
        unknown = {
            str(row["sheet_row"]): "No active student account matches this username."
            for row in rows
            if row["username"].casefold() not in accounts_by_username
        }
        if unknown:
            raise serializers.ValidationError({"rows": unknown})

        payload = {
            "enrollments": [
                {
                    "student_id": accounts_by_username[row["username"].casefold()].pk,
                    "academic_period_id": period.pk,
                    "program_code": row["program_code"],
                    "semester": row["semester"],
                    "roll_number": row["roll_number"],
                    "section": row["section"],
                }
                for row in rows
            ]
        }
        batch = BulkEnrollmentSerializer(data=payload)
        if not batch.is_valid():
            batch_errors = batch.errors
            row_errors = batch_errors.get("enrollments") if isinstance(batch_errors, dict) else None
            if isinstance(row_errors, list):
                mapped = {
                    str(row["sheet_row"]): error
                    for row, error in zip(rows, row_errors, strict=True)
                    if error
                }
                if mapped:
                    raise serializers.ValidationError({"rows": mapped})
            elif isinstance(row_errors, dict):
                mapped = {
                    str(rows[int(index)]["sheet_row"]): error
                    for index, error in row_errors.items()
                    if error and str(index).isdigit() and int(index) < len(rows)
                }
                if mapped:
                    raise serializers.ValidationError({"rows": mapped})
            raise serializers.ValidationError(batch_errors)

        placements = batch.validated_data["enrollments"]
        try:
            with transaction.atomic():
                locked_period = AcademicPeriod.objects.select_for_update().get(pk=period.pk)
                created = []
                for index, placement in enumerate(placements):
                    try:
                        created.append(
                            place_student(**{**placement, "academic_period": locked_period})
                        )
                    except serializers.ValidationError as exc:
                        sheet_row = rows[index]["sheet_row"]
                        raise serializers.ValidationError(
                            {"rows": {str(sheet_row): exc.detail}}
                        ) from exc
        except IntegrityError as exc:
            raise StateConflict(
                "A placement or roll number already exists. No rows were saved."
            ) from exc
        return Response(
            {
                "count": len(created),
                "next": None,
                "previous": None,
                "results": SemesterEnrollmentSerializer(created, many=True).data,
            },
            status=201,
        )


class DecisionList(
    StudentAffairsScope[ProgressionDecision], generics.ListCreateAPIView[ProgressionDecision]
):
    serializer_class = ProgressionDecisionSerializer
    queryset = ProgressionDecision.objects.order_by("-recorded_at", "pk")

    def perform_create(self, serializer: serializers.BaseSerializer[Any]) -> None:
        try:
            with transaction.atomic():
                serializer.save(recorded_by=self.request.user)
        except IntegrityError as exc:
            raise StateConflict("A decision already exists for this placement.") from exc


class DecisionDetail(
    StudentAffairsScope[ProgressionDecision], generics.RetrieveAPIView[ProgressionDecision]
):
    serializer_class = ProgressionDecisionSerializer
    queryset = ProgressionDecision.objects.all()


class ApplyDecision(StudentAffairsScope[ProgressionDecision]):
    def post(self, request: Request, pk: Any) -> Response:
        decision = get_object_or_404(ProgressionDecision, pk=pk)
        serializer = ProgressionApplySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            placement = apply_progression(
                decision, actor=cast(User, request.user), **serializer.validated_data
            )
        except IntegrityError as exc:
            raise StateConflict("The target placement or roll number already exists.") from exc
        return Response(SemesterEnrollmentSerializer(placement).data)
