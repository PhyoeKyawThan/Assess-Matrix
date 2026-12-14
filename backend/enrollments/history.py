from typing import Any

from django.db.models import OuterRef, Prefetch, QuerySet, Subquery
from rest_framework import serializers

from marking.models import Mark
from results.models import ResultSheet, ReviewSnapshot
from teaching.models import ModuleEnrollment

from .models import SemesterEnrollment


def history_placements() -> QuerySet[SemesterEnrollment]:
    snapshots = ReviewSnapshot.objects.filter(
        sheet__module_offering_id=OuterRef("module_offering_id"),
        sheet__status=ResultSheet.State.LOCKED,
    ).order_by("-sheet_revision")
    modules = (
        ModuleEnrollment.objects.select_related(
            "module_offering__module", "module_offering__resultsheet"
        )
        .annotate(locked_records=Subquery(snapshots.values("records")[:1]))
        .prefetch_related(
            Prefetch(
                "marks",
                queryset=Mark.objects.filter(released_at__isnull=False)
                .select_related("assessment_item")
                .order_by("assessment_item__starts_at", "pk"),
            )
        )
        .order_by("module_offering__module__code", "pk")
    )
    return (
        SemesterEnrollment.objects.select_related(
            "academic_period__academic_year", "curriculum_semester__curriculum__program", "section"
        )
        .prefetch_related(Prefetch("moduleenrollment_set", queryset=modules))
        .order_by("-academic_period__starts_at", "pk")
    )


class StaffSemesterHistorySerializer(serializers.ModelSerializer[SemesterEnrollment]):
    academic_year = serializers.CharField(source="academic_period.academic_year.name")
    term = serializers.IntegerField(source="academic_period.term")
    program = serializers.CharField(source="curriculum_semester.curriculum.program.code")
    semester = serializers.IntegerField(source="curriculum_semester.number")
    section = serializers.CharField(source="section.name")
    modules = serializers.SerializerMethodField()

    class Meta:
        model = SemesterEnrollment
        fields = (
            "id",
            "academic_year",
            "term",
            "program",
            "semester",
            "section",
            "roll_number",
            "modules",
        )

    def get_modules(self, placement: SemesterEnrollment) -> list[dict[str, Any]]:
        modules = []
        for entry in placement.moduleenrollment_set.all():
            offering = entry.module_offering
            sheet = getattr(offering, "resultsheet", None)
            records: list[dict[str, str]] = getattr(entry, "locked_records", None) or []
            result = next(
                (record for record in records if record["module_enrollment_id"] == str(entry.pk)),
                {},
            )
            modules.append(
                {
                    "code": offering.module.code,
                    "title": offering.module.title,
                    "result_status": sheet.status if sheet else None,
                    "total": result.get("total"),
                    "allocation": result.get("allocation"),
                    "marks": [
                        {
                            "title": mark.assessment_item.title,
                            "status": mark.released_status,
                            "raw_mark": (
                                str(mark.released_raw_mark)
                                if mark.released_raw_mark is not None
                                else None
                            ),
                            "maximum_mark": str(mark.assessment_item.raw_max_mark),
                            "feedback": mark.released_comment,
                        }
                        for mark in entry.marks.all()
                    ],
                }
            )
        return modules
