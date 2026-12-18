from __future__ import annotations

from typing import Any, cast

from django.core.files.uploadedfile import UploadedFile
from django.http import FileResponse
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework import serializers
from rest_framework.exceptions import APIException
from rest_framework.parsers import MultiPartParser
from rest_framework.renderers import JSONRenderer
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from academics.models import AcademicImport
from accounts.models import User
from accounts.permissions import IsAdministrator
from common.api import StrictRequestSerializer

from .schema import MAX_BYTES, TEMPLATE
from .service import confirm, preview

MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class TooLarge(APIException):
    status_code = 413
    default_detail = "Workbook must not exceed 5 MiB."


class WorkbookInput(StrictRequestSerializer):
    file = serializers.FileField()
    term = serializers.ChoiceField(choices=[1, 2])

    def validate_file(self, value: UploadedFile[Any]) -> bytes:
        if not (value.name or "").lower().endswith(".xlsx"):
            raise serializers.ValidationError("Choose an .xlsx file.")
        if value.size and value.size > MAX_BYTES:
            raise TooLarge()
        return bytes(value.read())


class CommitInput(WorkbookInput):
    preview_token = serializers.CharField(max_length=2048)


class Receipt(serializers.ModelSerializer[AcademicImport]):
    actor = serializers.CharField(source="actor.username")
    academic_year = serializers.CharField(source="academic_year_name")
    term = serializers.IntegerField(source="academic_period.term")

    class Meta:
        model = AcademicImport
        fields = ["id", "actor", "academic_year", "term", "summary", "created_at"]


@method_decorator(never_cache, name="dispatch")
class AcademicImportView(APIView):
    permission_classes = [IsAdministrator]
    parser_classes = [MultiPartParser]


class WorkbookRenderer(JSONRenderer):
    # FileResponse streams successful downloads. Errors still use the JSON envelope.
    media_type = MIME
    format = "xlsx"


class TemplateView(AcademicImportView):
    renderer_classes = [JSONRenderer, WorkbookRenderer]

    def get(self, request: Request) -> FileResponse:
        return FileResponse(
            TEMPLATE.open("rb"), as_attachment=True, filename=TEMPLATE.name, content_type=MIME
        )


class PreviewView(AcademicImportView):
    def post(self, request: Request) -> Response:
        data = WorkbookInput(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        return Response(preview(cast(User, request.user), values["file"], values["term"]))


class CommitView(AcademicImportView):
    def post(self, request: Request) -> Response:
        data = CommitInput(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        result = confirm(
            cast(User, request.user), values["file"], values["term"], values["preview_token"]
        )
        return Response(Receipt(result).data)


class HistoryView(AcademicImportView):
    def get(self, request: Request) -> Response:
        imports = AcademicImport.objects.select_related("actor", "academic_period").order_by(
            "-created_at", "-pk"
        )[:20]
        return Response(Receipt(imports, many=True).data)
