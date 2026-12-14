from typing import Any, cast

from django.db import IntegrityError, transaction
from django.db.models import Model, QuerySet
from django.shortcuts import get_object_or_404
from rest_framework import generics, serializers
from rest_framework.request import Request
from rest_framework.response import Response

from academics.models import AcademicPeriod
from accounts.models import User
from common.api import CatalogPagination, RoleScope, StateConflict, save_catalog

from .models import ProgressionDecision, SemesterEnrollment
from .serializers import (
    BulkEnrollmentSerializer,
    ProgressionApplySerializer,
    ProgressionDecisionSerializer,
    SemesterEnrollmentSerializer,
)
from .services import apply_progression, place_student


class StudentAffairsScope[M: Model](generics.GenericAPIView[M]):
    permission_classes = [RoleScope]
    read_roles = (User.Role.STUDENT_AFFAIRS,)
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
