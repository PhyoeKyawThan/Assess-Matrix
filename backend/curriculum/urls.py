from typing import Any, cast

from django.db import transaction
from django.db.models import QuerySet
from django.db.models.deletion import ProtectedError
from django.urls import path
from rest_framework import generics, mixins
from rest_framework.parsers import JSONParser
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer

from accounts.models import User
from common.api import CatalogPagination, RoleScope, StateConflict, save_catalog
from teaching.services import sync_module_to_current_period

from .models import Module
from .serializers import ModuleSerializer


class ModuleView(generics.ListCreateAPIView[Module]):
    permission_classes = [RoleScope]
    parser_classes = [JSONParser]
    read_roles = write_roles = (User.Role.ADMIN, User.Role.STUDENT_AFFAIRS)
    serializer_class = ModuleSerializer
    pagination_class = CatalogPagination
    queryset = Module.objects.order_by("semester", "code")

    def perform_create(self, serializer: BaseSerializer[Module]) -> None:
        save_catalog(serializer)
        sync_module_to_current_period(cast(Module, serializer.instance))

    @transaction.atomic
    def post(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().post(request, *args, **kwargs)


class ModuleDetailView(mixins.DestroyModelMixin, generics.UpdateAPIView[Module]):
    permission_classes = [RoleScope]
    parser_classes = [JSONParser]
    write_roles = (User.Role.ADMIN, User.Role.STUDENT_AFFAIRS)
    serializer_class = ModuleSerializer
    http_method_names = ["patch", "delete", "options"]
    queryset = Module.objects.all()

    def get_queryset(self) -> QuerySet[Module]:
        return super().get_queryset().select_for_update()

    def perform_update(self, serializer: BaseSerializer[Module]) -> None:
        before = cast(Module, serializer.instance).semester
        prior_programs = list(cast(Module, serializer.instance).program_codes)
        save_catalog(serializer)
        current = cast(Module, serializer.instance)
        if before != current.semester or sorted(prior_programs) != sorted(current.program_codes):
            sync_module_to_current_period(current)

    @transaction.atomic
    def patch(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().patch(request, *args, **kwargs)

    def perform_destroy(self, instance: Module) -> None:
        try:
            instance.delete()
        except ProtectedError as exc:
            raise StateConflict(
                "A module with teaching, assessment, or result history cannot be deleted."
            ) from exc

    @transaction.atomic
    def delete(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return self.destroy(request, *args, **kwargs)


urlpatterns = [
    path("modules/", ModuleView.as_view()),
    path("modules/<uuid:pk>/", ModuleDetailView.as_view()),
]
