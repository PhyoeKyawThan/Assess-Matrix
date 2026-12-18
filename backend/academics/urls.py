from django.urls import path

from common.api import catalog_views

from .models import AcademicPeriod, AcademicYear
from .serializers import AcademicPeriodSerializer, AcademicYearSerializer
from .workbooks.views import CommitView, HistoryView, PreviewView, TemplateView

urlpatterns = [
    path("academic-imports/", HistoryView.as_view(), name="academic-imports"),
    path("academic-imports/template/", TemplateView.as_view(), name="academic-template"),
    path("academic-imports/preview/", PreviewView.as_view(), name="academic-preview"),
    path("academic-imports/commit/", CommitView.as_view(), name="academic-commit"),
]
for slug, model, serializer, ordering in [
    ("academic-years", AcademicYear, AcademicYearSerializer, ("-starts_on", "name")),
    ("academic-periods", AcademicPeriod, AcademicPeriodSerializer, ("-starts_at", "term")),
]:
    list_view, detail_view = catalog_views(model, serializer, *ordering)
    urlpatterns += [
        path(f"{slug}/", list_view, name=slug),
        path(f"{slug}/<uuid:pk>/", detail_view, name=f"{slug}-detail"),
    ]
