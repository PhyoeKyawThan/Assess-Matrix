from uuid import UUID

from django.http import HttpResponse
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework import serializers
from rest_framework.exceptions import APIException
from rest_framework.parsers import JSONParser
from rest_framework.request import Request
from rest_framework.response import Response

from accounts.models import User
from assessments.serializers import EmptyActionSerializer
from common.api import StateConflict
from submissions.views import SubmissionScope

from .models import Announcement, PublishedResult
from .publication import prepare_announcement, publish_announcement
from .publication_serializers import AnnouncementInput, announcement_record, student_result
from .report_export import PDF_TYPE, XLSX_TYPE, excel_report, pdf_report


@method_decorator(never_cache, name="dispatch")
class AnnouncementScope(SubmissionScope[Announcement]):
    read_roles = write_roles = (User.Role.STUDENT_AFFAIRS,)
    parser_classes = [JSONParser]
    queryset = Announcement.objects.order_by("-created_at", "pk")


class AnnouncementList(AnnouncementScope):
    def get(self, request: Request) -> Response:
        page = self.paginate_queryset(self.get_queryset())
        if page is None:
            raise RuntimeError("Announcements require pagination.")
        return self.get_paginated_response([announcement_record(row) for row in page])

    def post(self, request: Request) -> Response:
        data = AnnouncementInput(data=request.data)
        data.is_valid(raise_exception=True)
        row, created = prepare_announcement(self.actor, **data.validated_data)
        return Response(announcement_record(row), status=201 if created else 200)


class AnnouncementDetail(AnnouncementScope):
    def get(self, request: Request, id: UUID) -> Response:
        return Response(announcement_record(self.get_object()))


class AnnouncementPublish(AnnouncementScope):
    def post(self, request: Request, id: UUID) -> Response:
        EmptyActionSerializer(data=request.data).is_valid(raise_exception=True)
        return Response(announcement_record(publish_announcement(self.get_object(), self.actor)))


class ReportUnavailable(APIException):
    status_code = 503
    default_detail = "The report renderer is unavailable. Contact an administrator."
    default_code = "report_unavailable"


class AnnouncementExport(AnnouncementScope):
    def get(self, request: Request, id: UUID) -> HttpResponse:
        row = self.get_object()
        file_format = serializers.ChoiceField(choices=["xlsx", "pdf"]).run_validation(
            request.query_params.get("file_format", "xlsx")
        )
        if not row.published_at:
            raise StateConflict("Publish the announcement before exporting its official report.")
        try:
            content = excel_report(row) if file_format == "xlsx" else pdf_report(row)
        except (ImportError, OSError) as exc:
            raise ReportUnavailable() from exc
        response = HttpResponse(
            content, content_type=XLSX_TYPE if file_format == "xlsx" else PDF_TYPE
        )
        response.headers["Content-Disposition"] = (
            f'attachment; filename="assessment-results-{row.pk}.{file_format}"'
        )
        response.headers["Cache-Control"] = "private, no-store"
        return response


@method_decorator(never_cache, name="dispatch")
class OwnOfficialResults(SubmissionScope[PublishedResult]):
    read_roles = (User.Role.STUDENT,)

    def get(self, request: Request) -> Response:
        page = self.paginate_queryset(
            PublishedResult.objects.filter(
                module_enrollment__semester_enrollment__student=self.actor,
                announcement__published_at__isnull=False,
            )
            .select_related("announcement")
            .order_by("-announcement__published_at", "pk")
        )
        if page is None:
            raise RuntimeError("Official results require pagination.")
        return self.get_paginated_response([student_result(row) for row in page])
