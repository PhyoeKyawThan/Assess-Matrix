from uuid import UUID

from django.db.models import QuerySet
from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.request import Request
from rest_framework.response import Response

from accounts.models import User
from assessments.serializers import EmptyActionSerializer, ReasonSerializer
from marking.views import expected_revision
from submissions.views import SubmissionScope
from teaching.models import ModuleOffering

from .models import ResultSheet
from .serializers import ResultSheetSerializer, ResultSheetSummarySerializer
from .services import Action, open_draft, transition


class ResultSheetScope(SubmissionScope[ResultSheet]):
    read_roles: tuple[User.Role, ...] = (User.Role.LECTURER, User.Role.STUDENT_AFFAIRS)
    serializer_class: type[ResultSheetSummarySerializer] = ResultSheetSerializer

    def get_queryset(self) -> QuerySet[ResultSheet]:
        rows = ResultSheet.objects.select_related(
            "module_offering__module", "module_offering__section"
        )
        if self.actor.role == User.Role.LECTURER:
            return rows.filter(module_offering__teaching_assignment__lecturer=self.actor)
        return rows.exclude(status=ResultSheet.State.DRAFT)


class OfferingResultSheet(ResultSheetScope):
    write_roles = (User.Role.LECTURER,)

    def get(self, request: Request, id: UUID) -> Response:
        sheet = get_object_or_404(self.get_queryset(), module_offering_id=id)
        return Response(self.get_serializer(sheet).data)

    def post(self, request: Request, id: UUID) -> Response:
        offering = get_object_or_404(
            ModuleOffering, pk=id, teaching_assignment__lecturer=self.actor
        )
        EmptyActionSerializer(data=request.data).is_valid(raise_exception=True)
        sheet, created = open_draft(offering, self.actor)
        return Response(self.get_serializer(sheet).data, status=201 if created else 200)


class ResultSheetQueue(ResultSheetScope, generics.ListAPIView[ResultSheet]):
    read_roles = (User.Role.STUDENT_AFFAIRS,)
    serializer_class = ResultSheetSummarySerializer

    def get_queryset(self) -> QuerySet[ResultSheet]:
        return (
            super()
            .get_queryset()
            .order_by(
                "-module_offering__academic_period__starts_at",
                "module_offering__module__code",
                "pk",
            )
        )


class ResultSheetAction(ResultSheetScope):
    write_roles = (User.Role.STUDENT_AFFAIRS,)
    action: Action = "verify"

    def post(self, request: Request, id: UUID) -> Response:
        sheet = self.get_object()
        revision = expected_revision(request)
        reason = ""
        if self.action == "return":
            body = ReasonSerializer(data=request.data)
            body.is_valid(raise_exception=True)
            reason = body.validated_data["reason"]
        else:
            EmptyActionSerializer(data=request.data).is_valid(raise_exception=True)
        sheet = transition(sheet, self.actor, self.action, revision, reason)
        return Response(self.get_serializer(sheet).data)
