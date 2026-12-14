from typing import Any, Literal, cast

from django.db.models import Model, QuerySet
from django.utils import timezone
from rest_framework import generics, serializers
from rest_framework.parsers import JSONParser
from rest_framework.request import Request
from rest_framework.response import Response

from accounts.models import User
from common.api import CatalogPagination, RoleScope, save_catalog

from .models import AssessmentCategory, AssessmentItem, AssessmentPlan
from .serializers import (
    CategorySerializer,
    EmptyActionSerializer,
    ItemSerializer,
    PlanSerializer,
    ReasonSerializer,
)
from .services import publish_plan, revise_plan, transition_item


class AssessmentScope[M: Model](generics.GenericAPIView[M]):
    permission_classes = [RoleScope]
    parser_classes = [JSONParser]
    read_roles = write_roles = (User.Role.LECTURER,)
    pagination_class = CatalogPagination
    lookup_url_kwarg = "id"

    @property
    def lecturer(self) -> User:
        return cast(User, self.request.user)

    def perform_create(self, serializer: serializers.BaseSerializer[Any]) -> None:
        save_catalog(serializer)

    def perform_update(self, serializer: serializers.BaseSerializer[Any]) -> None:
        save_catalog(serializer)


class PlanScope(AssessmentScope[AssessmentPlan]):
    serializer_class = PlanSerializer

    def get_queryset(self) -> QuerySet[AssessmentPlan]:
        return AssessmentPlan.objects.filter(
            module_offering__teaching_assignment__lecturer=self.lecturer
        ).order_by("module_offering_id", "-revision")


class CategoryScope(AssessmentScope[AssessmentCategory]):
    serializer_class = CategorySerializer

    def get_queryset(self) -> QuerySet[AssessmentCategory]:
        return (
            AssessmentCategory.objects.select_related("assessment_plan")
            .filter(assessment_plan__module_offering__teaching_assignment__lecturer=self.lecturer)
            .order_by("assessment_plan_id", "title", "pk")
        )


class ItemScope(AssessmentScope[AssessmentItem]):
    serializer_class = ItemSerializer

    def get_queryset(self) -> QuerySet[AssessmentItem]:
        return (
            AssessmentItem.objects.select_related("category__assessment_plan")
            .filter(
                category__assessment_plan__module_offering__teaching_assignment__lecturer=self.lecturer
            )
            .order_by("starts_at", "title", "pk")
        )


class PlanList(PlanScope, generics.ListCreateAPIView[AssessmentPlan]):
    pass


class PlanDetail(PlanScope, generics.RetrieveUpdateAPIView[AssessmentPlan]):
    http_method_names = ["get", "patch", "head", "options"]


class CategoryList(CategoryScope, generics.ListCreateAPIView[AssessmentCategory]):
    pass


class CategoryDetail(CategoryScope, generics.RetrieveUpdateAPIView[AssessmentCategory]):
    http_method_names = ["get", "patch", "head", "options"]


class ItemList(ItemScope, generics.ListCreateAPIView[AssessmentItem]):
    pass


class ItemDetail(ItemScope, generics.RetrieveUpdateAPIView[AssessmentItem]):
    http_method_names = ["get", "patch", "head", "options"]


class PlanAction(PlanScope):
    action: Literal["publish", "revise"] = "publish"

    def post(self, request: Request, id: str) -> Response:
        plan = self.get_object()
        actor = cast(User, request.user)
        if self.action == "revise":
            body = ReasonSerializer(data=request.data)
            body.is_valid(raise_exception=True)
            plan = revise_plan(plan, actor, body.validated_data["reason"])
        else:
            EmptyActionSerializer(data=request.data).is_valid(raise_exception=True)
            plan = publish_plan(plan, actor)
        return Response({"id": str(plan.pk), "status": plan.state, "revision": plan.revision})


class ItemAction(ItemScope):
    action: Literal["publish", "close"] = "publish"

    def post(self, request: Request, id: str) -> Response:
        item = self.get_object()
        EmptyActionSerializer(data=request.data).is_valid(raise_exception=True)
        item = transition_item(item, cast(User, request.user), self.action)
        return Response(
            {
                "id": str(item.pk),
                "status": item.state_at(timezone.now()),
                "revision": item.category.assessment_plan.revision,
            }
        )
