from typing import Any, cast

from django.db import IntegrityError, transaction
from django.db.models import Model, Q, QuerySet, Value
from django.db.models.functions import Concat
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework import generics, serializers
from rest_framework.request import Request
from rest_framework.response import Response

from academics.models import AcademicPeriod
from accounts.models import User
from common.api import CatalogPagination, RoleScope, StateConflict, save_catalog

from .history import StaffSemesterHistorySerializer, history_placements
from .models import ProgressionDecision, SemesterEnrollment
from .serializers import (
    BulkEnrollmentSerializer,
    ProgressionApplySerializer,
    ProgressionDecisionSerializer,
    SemesterEnrollmentSerializer,
    StudentOptionSearch,
    StudentOptionSerializer,
)
from .services import apply_progression, place_student


class StudentAffairsScope[M: Model](generics.GenericAPIView[M]):
    permission_classes = [RoleScope]
    read_roles: tuple[User.Role, ...] = (User.Role.STUDENT_AFFAIRS,)
    write_roles = read_roles
    pagination_class = CatalogPagination


class EnrollmentList(
    StudentAffairsScope[SemesterEnrollment], generics.ListCreateAPIView[SemesterEnrollment]
):
    serializer_class = SemesterEnrollmentSerializer

    def get_queryset(self) -> QuerySet[SemesterEnrollment]:
        rows = SemesterEnrollment.objects.order_by(
            "-academic_period__starts_at", "roll_number", "pk"
        )
        for name in ("student_id", "section_id"):
            if value := self.request.query_params.get(name):
                rows = rows.filter(**{name: serializers.UUIDField().run_validation(value)})
        return rows

    def perform_create(self, serializer: serializers.BaseSerializer[Any]) -> None:
        save_catalog(serializer)


@method_decorator(never_cache, name="dispatch")
class StudentOptions(StudentAffairsScope[User], generics.ListAPIView[User]):
    serializer_class = StudentOptionSerializer
    active_only = True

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


class BulkEnrollment(StudentAffairsScope[SemesterEnrollment]):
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
