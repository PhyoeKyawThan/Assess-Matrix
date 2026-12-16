from typing import Any

from django.db import transaction
from django.db.models import Prefetch, QuerySet
from django.db.models.deletion import ProtectedError
from django.urls import path
from rest_framework import generics, mixins
from rest_framework.parsers import JSONParser
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer

from accounts.models import User
from common.api import (
    CatalogPagination,
    CatalogPermission,
    RoleScope,
    StateConflict,
    catalog_views,
    save_catalog,
)

from .models import Curriculum, CurriculumSemester, CurriculumSemesterModule, Module, Program
from .serializers import (
    CurriculumEditorSerializer,
    CurriculumSemesterModuleSerializer,
    CurriculumSemesterSerializer,
    CurriculumSerializer,
    ModuleSerializer,
    ProgramSerializer,
    SemesterModuleSerializer,
)


class CurriculumEditorView(generics.RetrieveAPIView[Curriculum]):
    permission_classes = [CatalogPermission]
    serializer_class = CurriculumEditorSerializer
    queryset = Curriculum.objects.prefetch_related(
        Prefetch(
            "semesters",
            queryset=CurriculumSemester.objects.select_related("curriculum__program")
            .order_by("study_year", "term")
            .prefetch_related(
                Prefetch(
                    "module_mappings",
                    queryset=CurriculumSemesterModule.objects.select_related("module").order_by(
                        "module__code"
                    ),
                )
            ),
        )
    )


class SemesterModuleView(generics.ListCreateAPIView[Module]):
    permission_classes = [RoleScope]
    parser_classes = [JSONParser]
    read_roles = write_roles = (User.Role.ADMIN, User.Role.STUDENT_AFFAIRS)
    serializer_class = SemesterModuleSerializer
    pagination_class = CatalogPagination
    queryset = Module.objects.filter(semester__isnull=False).order_by("semester", "code")

    def perform_create(self, serializer: BaseSerializer[Module]) -> None:
        save_catalog(serializer)


class SemesterModuleDetailView(mixins.DestroyModelMixin, generics.UpdateAPIView[Module]):
    permission_classes = [RoleScope]
    parser_classes = [JSONParser]
    write_roles = SemesterModuleView.write_roles
    serializer_class = SemesterModuleSerializer
    http_method_names = ["patch", "delete", "options"]
    queryset = Module.objects.filter(semester__isnull=False)

    @transaction.atomic
    def patch(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().patch(request, *args, **kwargs)

    def get_queryset(self) -> QuerySet[Module]:
        return super().get_queryset().select_for_update()

    def perform_update(self, serializer: BaseSerializer[Module]) -> None:
        save_catalog(serializer)

    def perform_destroy(self, instance: Module) -> None:
        try:
            instance.delete()
        except ProtectedError as exc:
            raise StateConflict(
                "This module is in use by curriculum or teaching and cannot be deleted."
            ) from exc

    @transaction.atomic
    def delete(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return self.destroy(request, *args, **kwargs)


urlpatterns = [
    path("curricula/<uuid:pk>/editor/", CurriculumEditorView.as_view()),
    path("semester-modules/", SemesterModuleView.as_view()),
    path("semester-modules/<uuid:pk>/", SemesterModuleDetailView.as_view()),
]
for slug, model, serializer, ordering in [
    ("programs", Program, ProgramSerializer, ("code",)),
    ("curricula", Curriculum, CurriculumSerializer, ("program", "version")),
    (
        "curriculum-semesters",
        CurriculumSemester,
        CurriculumSemesterSerializer,
        ("study_year", "term"),
    ),
    ("modules", Module, ModuleSerializer, ("code",)),
    (
        "curriculum-semester-modules",
        CurriculumSemesterModule,
        CurriculumSemesterModuleSerializer,
        ("curriculum_semester", "module"),
    ),
]:
    list_view, detail_view = catalog_views(model, serializer, *ordering)
    urlpatterns += [
        path(f"{slug}/", list_view, name=slug),
        path(f"{slug}/<uuid:pk>/", detail_view, name=f"{slug}-detail"),
    ]
