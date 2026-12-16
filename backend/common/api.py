from typing import Any

from django.db import IntegrityError, transaction
from django.db.models import Model
from rest_framework import generics, serializers
from rest_framework.exceptions import APIException
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from accounts.models import User


class StateConflict(APIException):
    status_code = 409
    default_detail = "The change conflicts with an existing record."
    default_code = "state_conflict"


class CatalogPermission(BasePermission):
    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        return isinstance(user, User) and (
            user.role == User.Role.ADMIN
            or (user.role == User.Role.STUDENT_AFFAIRS and request.method in SAFE_METHODS)
        )


class CatalogPagination(PageNumberPagination):
    page_size_query_param = "page_size"
    max_page_size = 100

    def get_page_size(self, request: Request) -> int | None:
        if "page_size" not in request.query_params:
            return super().get_page_size(request)
        try:
            page_size = int(request.query_params["page_size"])
        except ValueError as exc:
            raise serializers.ValidationError(
                {"page_size": "Enter a number from 1 to 100."}
            ) from exc
        if not 1 <= page_size <= self.max_page_size:
            raise serializers.ValidationError({"page_size": "Enter a number from 1 to 100."})
        return page_size


class StrictCatalogSerializer[M: Model](serializers.ModelSerializer[M]):
    immutable: tuple[str, ...] = ()

    def get_validators(self) -> list[Any]:
        # Database uniqueness also handles simultaneous writes and maps to HTTP 409.
        return []

    def to_internal_value(self, data: Any) -> Any:
        if not isinstance(data, dict) or not data:
            raise serializers.ValidationError(
                {"non_field_errors": "Provide a nonempty JSON object."}
            )
        writable = {key for key, field in self.fields.items() if not field.read_only}
        if self.instance is not None:
            writable.difference_update(self.immutable)
        if extra := data.keys() - writable:
            raise serializers.ValidationError(
                {field: "Field cannot be written." for field in extra}
            )
        return super().to_internal_value(data)


class StrictRequestSerializer(serializers.Serializer[Any]):
    def to_internal_value(self, data: Any) -> Any:
        if not isinstance(data, dict):
            raise serializers.ValidationError("Provide a JSON object.")
        if extra := data.keys() - self.fields.keys():
            raise serializers.ValidationError({field: "Unknown field." for field in extra})
        return super().to_internal_value(data)


class RoleScope(BasePermission):
    def has_permission(self, request: Request, view: APIView) -> bool:
        roles = (
            getattr(view, "read_roles", ())
            if request.method in SAFE_METHODS
            else (getattr(view, "write_roles", ()))
        )
        return isinstance(request.user, User) and request.user.role in roles


def save_catalog(serializer: serializers.BaseSerializer[Any]) -> None:
    try:
        with transaction.atomic():
            serializer.save()
    except IntegrityError as exc:
        raise StateConflict() from exc


def catalog_views(model: type[Model], serializer: Any, *ordering: str) -> tuple[Any, Any]:
    class CatalogList(generics.ListCreateAPIView[Any]):
        queryset = model._default_manager.order_by(*ordering, "pk")
        serializer_class = serializer
        permission_classes = [CatalogPermission]
        pagination_class = CatalogPagination

        def perform_create(self, serializer: serializers.BaseSerializer[Any]) -> None:
            save_catalog(serializer)

        @transaction.atomic
        def post(self, request: Request, *args: Any, **kwargs: Any) -> Any:
            return super().post(request, *args, **kwargs)

    class CatalogDetail(generics.RetrieveUpdateAPIView[Any]):
        queryset = model._default_manager.all()
        serializer_class = serializer
        permission_classes = [CatalogPermission]
        http_method_names = ["get", "patch", "head", "options"]

        def get_queryset(self) -> Any:
            queryset = super().get_queryset()
            return queryset.select_for_update() if self.request.method == "PATCH" else queryset

        def perform_update(self, serializer: serializers.BaseSerializer[Any]) -> None:
            save_catalog(serializer)

        @transaction.atomic
        def patch(self, request: Request, *args: Any, **kwargs: Any) -> Any:
            return super().patch(request, *args, **kwargs)

    return CatalogList.as_view(), CatalogDetail.as_view()
