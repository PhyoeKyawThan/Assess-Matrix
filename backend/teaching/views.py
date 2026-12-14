from typing import Any

from django.db.models import Model, QuerySet
from rest_framework import generics, serializers
from rest_framework.request import Request
from rest_framework.response import Response

from accounts.models import User
from common.api import CatalogPagination, RoleScope, save_catalog

from .models import ModuleEnrollment, ModuleOffering, TeachingAssignment
from .serializers import (
    ModuleEnrollmentSerializer,
    ModuleOfferingSerializer,
    TeachingAssignmentSerializer,
)
from .services import ensure_roster_entry


class TeachingScope[M: Model](generics.GenericAPIView[M]):
    permission_classes = [RoleScope]
    read_roles = (User.Role.ADMIN, User.Role.LECTURER, User.Role.STUDENT_AFFAIRS)
    write_roles = (User.Role.ADMIN,)
    pagination_class = CatalogPagination

    def perform_create(self, serializer: serializers.BaseSerializer[Any]) -> None:
        save_catalog(serializer)

    def perform_update(self, serializer: serializers.BaseSerializer[Any]) -> None:
        save_catalog(serializer)


class OfferingScope(TeachingScope[ModuleOffering]):
    serializer_class = ModuleOfferingSerializer

    def get_queryset(self) -> QuerySet[ModuleOffering]:
        rows = ModuleOffering.objects.select_related("section", "module").order_by(
            "-academic_period__starts_at",
            "module__code",
            "section__name",
            "pk",
        )
        if isinstance(self.request.user, User) and self.request.user.role == User.Role.LECTURER:
            rows = rows.filter(teaching_assignment__lecturer=self.request.user)
        return rows


class AssignmentScope(TeachingScope[TeachingAssignment]):
    serializer_class = TeachingAssignmentSerializer

    def get_queryset(self) -> QuerySet[TeachingAssignment]:
        rows = TeachingAssignment.objects.order_by("module_offering_id", "pk")
        if isinstance(self.request.user, User) and self.request.user.role == User.Role.LECTURER:
            rows = rows.filter(lecturer=self.request.user)
        return rows


class RosterScope(TeachingScope[ModuleEnrollment]):
    serializer_class = ModuleEnrollmentSerializer

    def get_queryset(self) -> QuerySet[ModuleEnrollment]:
        rows = ModuleEnrollment.objects.select_related("semester_enrollment__student").order_by(
            "module_offering_id", "semester_enrollment__roll_number", "pk"
        )
        if isinstance(self.request.user, User) and self.request.user.role == User.Role.LECTURER:
            rows = rows.filter(module_offering__teaching_assignment__lecturer=self.request.user)
        return rows


class OfferingList(OfferingScope, generics.ListCreateAPIView[ModuleOffering]):
    pass


class OfferingDetail(OfferingScope, generics.RetrieveUpdateAPIView[ModuleOffering]):
    http_method_names = ["get", "patch", "head", "options"]


class AssignmentList(AssignmentScope, generics.ListCreateAPIView[TeachingAssignment]):
    pass


class AssignmentDetail(AssignmentScope, generics.RetrieveUpdateAPIView[TeachingAssignment]):
    http_method_names = ["get", "patch", "head", "options"]


class RosterList(RosterScope, generics.ListCreateAPIView[ModuleEnrollment]):
    def create(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        entry, created = ensure_roster_entry(
            serializer.validated_data["module_offering"],
            serializer.validated_data["semester_enrollment"],
        )
        return Response(self.get_serializer(entry).data, status=201 if created else 200)


class RosterDetail(RosterScope, generics.RetrieveAPIView[ModuleEnrollment]):
    pass
