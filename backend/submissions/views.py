from typing import Any, cast
from uuid import UUID

from django.conf import settings
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import UploadedFile
from django.db.models import Model, OuterRef, Prefetch, Q, QuerySet, Subquery
from django.db.models.functions import Coalesce
from django.http import FileResponse, HttpResponse
from django.http.response import HttpResponseBase
from django.shortcuts import get_object_or_404
from django.utils.http import content_disposition_header
from rest_framework import generics, serializers
from rest_framework.exceptions import UnsupportedMediaType
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response

from accounts.models import User
from assessments.models import AssessmentItem
from common.api import CatalogPagination, RoleScope, save_catalog
from marking.models import Mark

from .media import MAX_FILE_SIZE, MediaUnavailable, UploadTooLarge, check_upload
from .models import Extension, PrivateFile, Submission, SubmissionVersion
from .serializers import (
    ExtensionSerializer,
    FileSerializer,
    StudentItemSerializer,
    SubmissionSerializer,
    VersionSerializer,
    submission_payload,
    validate_multipart,
)
from .services import attach, submit, visible_items, visible_submissions


class SubmissionScope[M: Model](generics.GenericAPIView[M]):
    permission_classes = [RoleScope]
    read_roles: tuple[User.Role, ...] = (User.Role.LECTURER, User.Role.STUDENT)
    write_roles: tuple[User.Role, ...] = ()
    pagination_class = CatalogPagination
    lookup_url_kwarg = "id"

    @property
    def actor(self) -> User:
        return cast(User, self.request.user)


class MultipartScope[M: Model](SubmissionScope[M]):
    parser_classes = [MultiPartParser]

    def check_upload_request(self, request: Request, file_count: int) -> None:
        content_type = request.content_type or ""
        if content_type.split(";", 1)[0].lower() != "multipart/form-data":
            raise UnsupportedMediaType(content_type)
        try:
            length = int(request.META.get("CONTENT_LENGTH") or "0")
        except ValueError as exc:
            raise serializers.ValidationError("Invalid request length.") from exc
        if length > file_count * MAX_FILE_SIZE + 128 * 1024:
            raise UploadTooLarge()

    def idempotency_key(self, request: Request) -> UUID:
        return cast(
            UUID, serializers.UUIDField().run_validation(request.headers.get("Idempotency-Key"))
        )


class ItemAttachments(MultipartScope[PrivateFile], generics.ListAPIView[PrivateFile]):
    write_roles = (User.Role.LECTURER,)
    serializer_class = FileSerializer

    def get_queryset(self) -> QuerySet[PrivateFile]:
        item = get_object_or_404(visible_items(self.actor), pk=self.kwargs["id"])
        return PrivateFile.objects.filter(attachments__assessment_item=item).order_by(
            "scanned_at", "pk"
        )

    def post(self, request: Request, id: UUID) -> Response:
        item = get_object_or_404(visible_items(self.actor), pk=id)
        self.check_upload_request(request, 1)
        validate_multipart(request, {"file"}, set())
        file = request.FILES.get("file")
        if not isinstance(file, UploadedFile):
            raise serializers.ValidationError({"file": "Choose a file to upload."})
        saved = attach(item, self.actor, check_upload(file))
        return Response(self.get_serializer(saved).data, status=201)


class ItemSubmissions(MultipartScope[Submission], generics.ListAPIView[Submission]):
    write_roles = (User.Role.STUDENT,)
    serializer_class = SubmissionSerializer

    def get_queryset(self) -> QuerySet[Submission]:
        item = get_object_or_404(visible_items(self.actor), pk=self.kwargs["id"])
        return (
            visible_submissions(self.actor)
            .filter(assessment_item=item)
            .order_by("submitted_at", "pk")
        )

    def post(self, request: Request, id: UUID) -> Response:
        item = get_object_or_404(visible_items(self.actor), pk=id)
        key = self.idempotency_key(request)
        self.check_upload_request(request, 3)
        version, created = submit(item, self.actor, submission_payload(request), key)
        receipt = dict(self.get_serializer(version.submission).data)
        receipt["submitted_at"] = serializers.DateTimeField().to_representation(
            version.submitted_at
        )
        return Response(receipt, status=201 if created else 200)


class SubmissionDetail(SubmissionScope[Submission], generics.RetrieveAPIView[Submission]):
    serializer_class = SubmissionSerializer

    def get_queryset(self) -> QuerySet[Submission]:
        return visible_submissions(self.actor)


class SubmissionVersions(
    MultipartScope[SubmissionVersion], generics.ListAPIView[SubmissionVersion]
):
    write_roles = (User.Role.STUDENT,)
    serializer_class = VersionSerializer

    def get_queryset(self) -> QuerySet[SubmissionVersion]:
        submission = get_object_or_404(visible_submissions(self.actor), pk=self.kwargs["id"])
        return submission.versions.prefetch_related("files").order_by("-sequence")

    def post(self, request: Request, id: UUID) -> Response:
        submission = get_object_or_404(visible_submissions(self.actor), pk=id)
        key = self.idempotency_key(request)
        self.check_upload_request(request, 3)
        version, created = submit(
            submission.assessment_item,
            self.actor,
            submission_payload(request),
            key,
            submission,
        )
        return Response(self.get_serializer(version).data, status=201 if created else 200)


class StudentItems(SubmissionScope[AssessmentItem], generics.ListAPIView[AssessmentItem]):
    read_roles = (User.Role.STUDENT,)
    serializer_class = StudentItemSerializer

    def get_queryset(self) -> QuerySet[AssessmentItem]:
        overrides = Extension.objects.filter(
            assessment_item_id=OuterRef("pk"),
            module_enrollment__semester_enrollment__student=self.actor,
        ).values("ends_at")[:1]
        released = Mark.objects.select_related("assessment_item").filter(
            module_enrollment__semester_enrollment__student=self.actor, released_at__isnull=False
        )
        return (
            visible_items(self.actor)
            .annotate(effective_ends_at=Coalesce(Subquery(overrides), "ends_at"))
            .prefetch_related(Prefetch("marks", queryset=released, to_attr="own_released_marks"))
            .order_by("-starts_at", "pk")
        )


class ExtensionScope(SubmissionScope[Extension]):
    read_roles = write_roles = (User.Role.LECTURER,)
    serializer_class = ExtensionSerializer
    parser_classes = [JSONParser]

    def get_queryset(self) -> QuerySet[Extension]:
        return Extension.objects.filter(assessment_item__in=visible_items(self.actor)).order_by(
            "ends_at", "pk"
        )

    def perform_create(self, serializer: serializers.BaseSerializer[Any]) -> None:
        save_catalog(serializer)

    def perform_update(self, serializer: serializers.BaseSerializer[Any]) -> None:
        save_catalog(serializer)


class ExtensionList(ExtensionScope, generics.ListCreateAPIView[Extension]):
    pass


class ExtensionDetail(ExtensionScope, generics.RetrieveUpdateAPIView[Extension]):
    http_method_names = ["get", "patch", "head", "options"]


class Download(SubmissionScope[PrivateFile]):
    def get_queryset(self) -> QuerySet[PrivateFile]:
        return PrivateFile.objects.filter(
            Q(attachments__assessment_item__in=visible_items(self.actor))
            | Q(submission_versions__submission__in=visible_submissions(self.actor))
        ).distinct()

    def get(self, request: Request, id: UUID) -> HttpResponseBase:
        file = self.get_object()
        response: HttpResponseBase
        if settings.MEDIA_ACCEL_REDIRECT:
            response = HttpResponse(content_type="application/octet-stream")
            response.headers["X-Accel-Redirect"] = f"/_protected_media/{file.storage_key}"
            response.headers["Content-Disposition"] = (
                content_disposition_header(True, file.name) or "attachment"
            )
        else:
            try:
                source = default_storage.open(file.storage_key, "rb")
            except OSError as exc:
                raise MediaUnavailable() from exc
            response = FileResponse(
                source,
                as_attachment=True,
                filename=file.name,
                content_type="application/octet-stream",
            )
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response
