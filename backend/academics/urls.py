from django.urls import path

from common.api import catalog_views

from .models import AcademicPeriod, AcademicYear, Section
from .serializers import AcademicPeriodSerializer, AcademicYearSerializer, SectionSerializer

urlpatterns = []
for slug, model, serializer, ordering in [
    ("academic-years", AcademicYear, AcademicYearSerializer, ("-starts_on", "name")),
    ("academic-periods", AcademicPeriod, AcademicPeriodSerializer, ("-starts_at", "term")),
    ("sections", Section, SectionSerializer, ("name",)),
]:
    list_view, detail_view = catalog_views(model, serializer, *ordering)
    urlpatterns += [
        path(f"{slug}/", list_view, name=slug),
        path(f"{slug}/<uuid:pk>/", detail_view, name=f"{slug}-detail"),
    ]
